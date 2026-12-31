"""真复刻（repro）：把旧工程按网表在嘉立创EDA 里重新造出来，并做等价性判定。

本模块只做确定性、无网络、无 LLM 的纯逻辑，便于离线测试：
  - netlist_of(ir)：从 BoardIR 取 {位号: {引脚号: 网络名}}；
  - netlist_diff(a, b)：逐引脚比对两份网表，返回差异清单（空 = 完全等价）；
  - normalize_generated_source(text)：对编辑器保存的 .esch2/.epcb2 源文本
    做 schema 补齐（v4.1.140 保存产物缺少官方校验器要求的少数必填字段，
    如 ATTR.bold/italic、PAD_NET.padLen、PAD.display、PRIMITIVE.display、
    PREFERENCE.preferenceConfig），返回 (新文本, 各类型补齐计数)。

真实驱动（新建工程、从系统库按立创编号选器件、画导线、导入 PCB、
自动布局/布线、DRC）在 scripts/repro_board.py，经 lceda-pro CLI 执行。
"""
import json
from typing import Dict, Tuple

# 源文件 schema 缺失字段的默认值（按官方 format 文档的字段语义）
_SCHEMA_DEFAULTS = {
    "ATTR": {"bold": False, "italic": False},
    "PAD_NET": {"padLen": None},
    "PAD": {"display": True, "padLen": None},
    "PRIMITIVE": {"display": True},
    "PREFERENCE": {"preferenceConfig": ""},
}


def netlist_of(ir) -> Dict[str, Dict[str, str]]:
    """从 BoardIR 取网表：{位号: {引脚号: 网络名}}（空网络的引脚不收录）。"""
    out: Dict[str, Dict[str, str]] = {}
    for comp in ir.components:
        pins: Dict[str, str] = {}
        for pad in comp.pads:
            net = (pad.net or "").strip()
            if net:
                pins[str(pad.num)] = net
        out[comp.ref] = pins
    return out


def _alias_free(netlist: Dict[str, Dict[str, str]]):
    """把 {ref:{pin:net}} 归一为 ({(ref,pin)}, 网络分区) 以便比较连通性。"""
    pin2net = {}
    for ref, pins in netlist.items():
        for pin, net in pins.items():
            pin2net[(ref, str(pin))] = net
    groups: Dict[str, set] = {}
    for (ref, pin), net in pin2net.items():
        groups.setdefault(net, set()).add(f"{ref}.{pin}")
    return pin2net, groups


def netlist_diff(expected, actual) -> Dict:
    """逐引脚比对两份网表。

    判定口径：
      - 器件集合一致（位号集合相同）；
      - 每个器件的引脚集合一致；
      - 每个引脚上的网络**同名**（不做重命名等价推断，宁严勿松）。
    返回 {'equal': bool, 'diffs': [str, ...], 'pins': int, 'nets': int}。
    """
    diffs = []
    exp_refs, act_refs = set(expected), set(actual)
    for r in sorted(exp_refs - act_refs):
        diffs.append(f"缺少器件 {r}")
    for r in sorted(act_refs - exp_refs):
        diffs.append(f"多出器件 {r}")
    pin_count = 0
    for r in sorted(exp_refs & act_refs):
        ep, ap = expected[r], actual[r]
        for p in sorted(set(ep) - set(ap)):
            diffs.append(f"{r}.{p} 缺失（期望网络 {ep[p]}）")
        for p in sorted(set(ap) - set(ep)):
            diffs.append(f"{r}.{p} 多出（实际网络 {ap[p]}）")
        for p in sorted(set(ep) & set(ap)):
            pin_count += 1
            if ep[p] != ap[p]:
                diffs.append(f"{r}.{p} 网络不一致：期望 {ep[p]} 实际 {ap[p]}")
    exp_nets = {n for pins in expected.values() for n in pins.values()}
    return {"equal": not diffs, "diffs": diffs, "pins": pin_count,
            "nets": len(exp_nets)}


def normalize_generated_source(text: str) -> Tuple[str, Dict[str, int]]:
    """对编辑器保存的源文本做 schema 补齐；返回 (新文本, 计数)。

    只补缺失键、不改已有值、不改记录顺序；无法解析的行原样保留。
    幂等：已补齐的文本再次调用返回计数全 0。
    """
    stats: Dict[str, int] = {}
    out = []
    for line in text.splitlines():
        stripped = line.rstrip()
        if "||" not in stripped:
            out.append(line)
            continue
        head, rest = stripped.split("||", 1)
        has_pipe = rest.endswith("|")
        payload_text = rest[:-1] if has_pipe else rest
        try:
            hd = json.loads(head)
            bd = json.loads(payload_text)
        except ValueError:
            out.append(line)
            continue
        if not isinstance(bd, dict):
            out.append(line)
            continue
        defaults = _SCHEMA_DEFAULTS.get(hd.get("type"), {})
        changed = False
        for k, v in defaults.items():
            if k not in bd:
                bd[k] = v
                stats[f"{hd.get('type')}.{k}"] = stats.get(
                    f"{hd.get('type')}.{k}", 0) + 1
                changed = True
        if changed:
            out.append(head + "||" + json.dumps(
                bd, ensure_ascii=False, separators=(",", ":")) + "|")
        elif not has_pipe:
            # v4.1.140 保存产物尾部记录可能缺终止符 '|'，读取端会整条丢弃（走线丢失）
            stats["trailing_pipe"] = stats.get("trailing_pipe", 0) + 1
            out.append(head + "||" + payload_text + "|")
        else:
            out.append(line)
    return "\n".join(out) + "\n", stats
