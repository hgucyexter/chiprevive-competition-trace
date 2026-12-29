"""eprj3 格式层（确定性、零 LLM、仅标准库）。

公共入口：
  - discover: 文件夹发现 -> Eprj3Project
  - parse_file / parse_text: 记录流解析 -> ParsedSource
  - 异常: Eprj3Error / Eprj3FormatError / Eprj3ProjectError
"""
import os
from typing import List

from . import codec, geometry, model
from .codec import (DOCHEAD, DELETE_DOC, DocumentSegment, Record,
                    parse_line, parse_stream, resolve_records,
                    split_documents)
from .errors import (Eprj3Error, Eprj3FormatError, Eprj3ProjectError)
from .geometry import bbox_mm, mil_to_mm, polygon_points, sch_unit_to_mm
from .model import ParsedSource, attr_map, footprint_hole_flags, parse_keyed_id
from .project import Eprj3Project, ProjectFile, discover

__all__ = [
    "codec", "geometry", "model",
    "DOCHEAD", "DELETE_DOC", "DocumentSegment", "Record",
    "parse_line", "parse_stream", "resolve_records", "split_documents",
    "Eprj3Error", "Eprj3FormatError", "Eprj3ProjectError",
    "bbox_mm", "mil_to_mm", "polygon_points", "sch_unit_to_mm",
    "ParsedSource", "attr_map", "footprint_hole_flags", "parse_keyed_id",
    "Eprj3Project", "ProjectFile", "discover",
    "parse_text", "parse_file",
]


def parse_text(text: str) -> ParsedSource:
    """解析记录流文本 -> ParsedSource。"""
    records = parse_stream(text)
    return ParsedSource(path="", segments=split_documents(records))


def parse_file(path: str) -> ParsedSource:
    """读取并解析一个 .esch2/.epcb2/.epan2 文件。"""
    with open(path, encoding="utf-8", errors="strict") as f:
        text = f.read()
    src = parse_text(text)
    src.path = path
    return src
