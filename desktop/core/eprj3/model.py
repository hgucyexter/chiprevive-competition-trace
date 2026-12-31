"""eprj3 格式级语义模型（确定性、仅标准库）。

在 codec（原始记录）与 BoardIR（统一中间表示）之间，提供"按文档域取图元"
的便捷视图，避免 reader 直接操作裸 dict。这里仍不做工程规则判断，
只做结构化访问。
"""
import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .codec import DocumentSegment, Record
from .errors import Eprj3FormatError

# 元件属性键（官方开放集合中的常用键，非白名单）
K_DESIGNATOR = "Designator"
K_DEVICE = "Device"
K_FOOTPRINT = "Footprint"
K_SYMBOL = "Symbol"
K_COMMENT = "Comment"
K_VALUE = "Value"
K_NAME = "Name"


def parse_keyed_id(rec_id: str) -> List:
    """解析键式 id（JSON 数组串），如 ``["PAD_NET", cid, "1", "e7"]``。

    非数组串/非 JSON 抛 Eprj3FormatError。
    """
    try:
        val = json.loads(rec_id)
    except ValueError as exc:
        raise Eprj3FormatError(f"键式 id 无法解析: {exc}")
    if not isinstance(val, list):
        raise Eprj3FormatError(f"键式 id 必须是数组: {rec_id!r}")
    return val


@dataclass
class ParsedSource:
    """一个 .esch2/.epcb2/.epan2 文件解析后的视图。"""

    path: str
    segments: List[DocumentSegment] = field(default_factory=list)

    def by_type(self, doc_type: str) -> List[DocumentSegment]:
        return [s for s in self.segments if s.doc_type == doc_type
                and not s.deleted]

    def first_of_type(self, doc_type: str) -> Optional[DocumentSegment]:
        segs = self.by_type(doc_type)
        return segs[0] if segs else None

    def all_resolved(self) -> Dict[str, Record]:
        """合并所有未删除段的裁决结果（id 跨段一般不重叠）。"""
        merged: Dict[str, Record] = {}
        for seg in self.segments:
            if seg.deleted:
                continue
            merged.update(seg.resolve())
        return merged


def attr_map(segment: DocumentSegment, component_id: str) -> Dict[str, str]:
    """收集某元件下全部 ATTR 的 key -> value。

    仅收 parentId 命中该元件、key 非空的属性；同一 key 多条时裁决结果已唯一。
    """
    out: Dict[str, str] = {}
    for rec in segment.resolve().values():
        if rec.type != "ATTR" or not rec.payload:
            continue
        if rec.payload.get("parentId") != component_id:
            continue
        key = rec.payload.get("key")
        if key:
            out[str(key)] = str(rec.payload.get("value", ""))
    return out


def footprint_hole_flags(segment: DocumentSegment) -> Optional[bool]:
    """判断一个 FOOTPRINT 段是否含通孔焊盘。

    返回 True（有通孔）/ False（全贴片）/ None（无焊盘，无法判断）。
    通孔判据：PAD 层为多层(12) 或 hole 非空。
    """
    resolved = segment.resolve()
    pads = [r for r in resolved.values() if r.type == "PAD" and r.payload]
    if not pads:
        return None
    for rec in pads:
        p = rec.payload
        if p.get("layerId") == 12 or p.get("hole"):
            return True
    return False
