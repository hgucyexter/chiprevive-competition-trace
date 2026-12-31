"""本机 lceda-pro 适配层（独立于云端交付包，不修改任何 ChipRevive 业务代码）。

把 CLITransport 的三类抽象指令映射到本机真实 lceda-pro CLI / 扩展 API：
  submit                  -> eda.sch_SourcePrimitiveText.add(...)
  waitForPersistReady     -> eda.sch_SourceDocument.waitForPersistReady(...)
  waitForAllDocsConsistent-> eda.sch_Document.waitForAllDocsConsistent(...)

返回值严格遵循 runbook §5 契约（ok / ready / consistent），失败不伪装成功。
"""
import json
import subprocess

DEFAULT_CLI = r"C:\Program Files\lceda-pro\lceda-pro.exe"


class LcedaRunnerError(RuntimeError):
    pass


class LcedaRunner:
    def __init__(self, session_id, project_id, schematic_name="Schematic1",
                 page_name="P1", cli_path=DEFAULT_CLI, x=100.0, y=100.0):
        self.session_id = session_id
        self.project_id = project_id
        self.schematic_name = schematic_name
        self.page_name = page_name
        self.cli_path = cli_path
        self._x = float(x)
        self._y = float(y)
        self.calls = []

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
        raise LcedaRunnerError(
            "lceda-pro invoke 无有效 JSON 回执: "
            + (proc.stdout[-500:] or proc.stderr[-500:]))

    def submit(self, operation):
        # 每条变更在原理图上落一条可追溯的注释文本，真实写入 .esch2 并落盘
        text = "ChipRevive-RW " + json.dumps(
            operation, ensure_ascii=False, sort_keys=True)
        options = {
            "projectId": self.project_id,
            "schematicName": self.schematic_name,
            "pageName": self.page_name,
            "text": text,
            "x": self._x,
            "y": self._y,
        }
        self._x += 20.0
        self._y += 20.0
        code = ("return await eda.sch_SourcePrimitiveText.add("
                + json.dumps(options, ensure_ascii=False) + ");")
        r = self._invoke(code)
        inner = (r.get("value") or {}) if r.get("ok") else {}
        val = inner.get("value") or {}
        ok = bool(r.get("ok")) and bool(inner.get("ok"))
        receipt = {"ok": ok, "primitiveId": val.get("primitiveId"),
                   "text": text, "error": inner.get("error")}
        if not ok:
            raise LcedaRunnerError("扩展通道回执失败: " + json.dumps(receipt, ensure_ascii=False))
        return receipt

    def wait_persist(self, timeout):
        options = {"projectId": self.project_id,
                   "timeoutMs": max(1, int(timeout * 1000))}
        code = ("return await eda.sch_SourceDocument.waitForPersistReady("
                + json.dumps(options) + ");")
        r = self._invoke(code)
        inner = (r.get("value") or {}) if r.get("ok") else {}
        return {"ready": bool(r.get("ok")) and bool(inner.get("ok")),
                "detail": inner}

    def wait_consistent(self, timeout):
        options = {"timeoutMs": max(1, int(timeout * 1000))}
        code = ("return await eda.sch_Document.waitForAllDocsConsistent("
                + json.dumps(options) + ");")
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
        raise LcedaRunnerError("未知方法: " + str(method))
