"""结构化几何变更公共契约（003-高1：专家层与修复引擎共用）。

几何提案必须是可追溯的结构化 payload（net/from_mm/to_mm/basis），
目标线宽由 solver 实算；写入仅作用于内存 BoardIR，不物化 .eprj3。
真实写盘仍受 CHIPREVIVE_ALLOW_REAL_WRITE + approved=True 门控。
"""
import hashlib
import json
from typing import List, Optional

MIN_WIDTH_MM = 0.05
MAX_WIDTH_MM = 20.0


def geometry_key(dimension: str, target: str, from_mm: float,
                 to_mm: float, action: str = "") -> str:
    """D24：稳定幂等键（dimension|target|from→to）。"""
    raw = f"{dimension}|{target}|{from_mm}->{to_mm}|{action}"
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]


def geometry_validator(proposal_text: str, ir=None) -> List[str]:
    """确定性结构与越界校验，供独立 Critic 作为 validator 使用。

    即使 Critic 处于回退模型，也必须通过本校验，杜绝臆造几何写入。
    """
    try:
        payload = json.loads(proposal_text)
    except (TypeError, ValueError):
        return ['GEOMETRY_INVALID_JSON：几何提案必须是结构化 JSON']
    if not isinstance(payload, dict):
        return ['GEOMETRY_INVALID_PAYLOAD：几何提案必须是 JSON 对象']
    issues = []
    net = payload.get('net')
    from_mm, to_mm = payload.get('from_mm'), payload.get('to_mm')
    if not net or not isinstance(net, str):
        issues.append('GEOMETRY_NO_NET：缺少目标网络名')
    try:
        f, t = float(from_mm), float(to_mm)
    except (TypeError, ValueError):
        return issues + ['GEOMETRY_INVALID_WIDTH：线宽必须为数值']
    if not (MIN_WIDTH_MM <= t <= MAX_WIDTH_MM):
        issues.append(f'GEOMETRY_WIDTH_OUT_OF_RANGE：目标线宽 {t}mm 超出合理范围')
    if t <= f:
        issues.append('GEOMETRY_NO_IMPROVEMENT：目标线宽未大于原线宽')
    if not payload.get('basis'):
        issues.append('GEOMETRY_NO_BASIS：缺少可追溯计算依据')
    if ir is not None and net and not any(n.name == net for n in ir.nets):
        issues.append(f'GEOMETRY_NET_UNKNOWN：IR 中不存在网络 {net}')
    return issues


def apply_geometry_payload(ir, payload: Optional[dict]) -> bool:
    """把结构化几何变更真正写入内存 IR，并同步 M 维线宽样本。"""
    if not isinstance(payload, dict):
        return False
    net_name, to_mm = payload.get('net'), payload.get('to_mm')
    if not net_name or to_mm is None:
        return False
    try:
        to_mm = round(float(to_mm), 4)
    except (TypeError, ValueError):
        return False
    for net in ir.nets:
        if net.name == net_name:
            net.min_width_mm = to_mm
            widths = list(ir.manufacturing.trace_widths_mm)
            old = float(payload.get('from_mm') or 0.0)
            if old and old in widths:
                widths.remove(old)
            widths.append(to_mm)
            ir.manufacturing.trace_widths_mm = sorted(widths)
            return True
    return False
