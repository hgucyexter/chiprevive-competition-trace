"""本机 lceda-pro 器件级真实回写 runner（工程外适配层，不改 ChipRevive 业务代码）。

把 CLITransport 的 submit 映射到真实器件属性修改：
  - write_project 的 {ref, value, lcsc} -> SCH_SourcePrimitiveComponent.update
  - apply 的 {dimension, action, basis} -> 更新 R1 的 ReviewNote 业务属性
两个等待屏障与 lceda_runner.py 相同，均调用官方 Source API。
"""
import json
import subprocess

DEFAULT_CLI = r"C:\Program Files\lceda-pro\lceda-pro.exe"
RESERVED_PROPS = {
    "Symbol", "SymbolName", "Device", "DeviceName", "Devices",
    "Footprint", "FootprintName", "Footprints", "Unique ID",
}


class LcedaComponentRunnerError(RuntimeError):
    pass


class LcedaComponentRunner:
    def __init__(self, session_id, project_id, schematic_name="Schematic1",
                 page_name="P1", cli_path=DEFAULT_CLI, note_ref="R1"):
        self.session_id = session_id
        self.project_id = project_id
        self.schematic_name = schematic_name
        self.page_name = page_name
        self.cli_path = cli_path
        self.note_ref = note_ref
        self.calls = []
        self.receipts = []

    def _invoke(self, code):
        proc = subprocess.run(
            [self.cli_path, "invoke", "--session", self.session_id,
             "--code", code],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=120)
        for line in reversed(proc.stdout.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if "ok" in obj:
                    return obj
        raise LcedaComponentRunnerError(
            "lceda-pro invoke 无有效 JSON 回执: "
            + (proc.stdout[-600:] or proc.stderr[-600:]))

    def _identity(self, extra=None):
        d = {"projectId": self.project_id,
             "schematicName": self.schematic_name,
             "pageName": self.page_name}
        if extra:
            d.update(extra)
        return d

    def get_component(self, designator):
        code = ("return await eda.sch_SourcePrimitiveComponent.get("
                + json.dumps(self._identity({"designator": designator}),
                             ensure_ascii=False) + ");")
        r = self._invoke(code)
        inner = (r.get("value") or {}) if r.get("ok") else {}
        if not inner.get("ok"):
            raise LcedaComponentRunnerError(
                f"器件 {designator} 查询失败: {inner.get('error')}")
        return inner["value"]

    def update_component(self, designator, updates):
        cur = self.get_component(designator)
        props = {k: v for k, v in (cur.get("properties") or {}).items()
                 if k not in RESERVED_PROPS}
        props.update(updates)
        opts = self._identity({"primitiveId": cur["primitiveId"],
                               "properties": props})
        code = ("return await eda.sch_SourcePrimitiveComponent.update("
                + json.dumps(opts, ensure_ascii=False) + ");")
        r = self._invoke(code)
        inner = (r.get("value") or {}) if r.get("ok") else {}
        ok = bool(r.get("ok")) and bool(inner.get("ok"))
        receipt = {"ok": ok, "designator": designator,
                   "updates": updates, "error": inner.get("error")}
        if not ok:
            raise LcedaComponentRunnerError(
                "器件属性修改失败: " + json.dumps(receipt, ensure_ascii=False))
        return receipt

    def submit(self, operation):
        if "ref" in operation:
            ref = str(operation["ref"])
            updates = {}
            if operation.get("value"):
                updates["Value"] = str(operation["value"])
            if operation.get("lcsc"):
                updates["LCSC"] = str(operation["lcsc"])
            if not updates:
                updates = {"ChipReviveChecked": "yes"}
            receipt = self.update_component(ref, updates)
        else:
            note = "ChipRevive: " + str(operation.get("action", "")) \
                   + " | " + str(operation.get("basis", ""))
            receipt = self.update_component(
                self.note_ref, {"ReviewNote": note})
        self.receipts.append(receipt)
        return receipt

    def wait_persist(self, timeout):
        opts = self._identity({"timeoutMs": max(1, int(timeout * 1000))})
        code = ("return await eda.sch_SourceDocument.waitForPersistReady("
                + json.dumps(opts) + ");")
        r = self._invoke(code)
        inner = (r.get("value") or {}) if r.get("ok") else {}
        return {"ready": bool(r.get("ok")) and bool(inner.get("ok")),
                "detail": inner}

    def wait_consistent(self, timeout):
        opts = {"timeoutMs": max(1, int(timeout * 1000))}
        code = ("return await eda.sch_Document.waitForAllDocsConsistent("
                + json.dumps(opts) + ");")
        r = self._invoke(code)
        inner = (r.get("value") or {}) if r.get("ok") else {}
        return {"consistent": bool(r.get("ok")) and bool(inner.get("ok")),
                "detail": inner}

    def __call__(self, command):
        method = command.get("method")
        self.calls.append(method)
        if method == "submit":
            return self.submit(command.get("operation", {}))
        if method == "waitForPersistReady":
            return self.wait_persist(float(command.get("timeout", 30.0)))
        if method == "waitForAllDocsConsistent":
            return self.wait_consistent(float(command.get("timeout", 60.0)))
        raise LcedaComponentRunnerError("未知方法: " + str(method))
