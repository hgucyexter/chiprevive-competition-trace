"""eprj3 线格式编解码（确定性、零 LLM、仅标准库）。

格式依据（官方，见 reference/format_skill/）：
  行形式  ``{"type":..,"ticket":N,"id":..}||{内层}|``
  - ``||`` 为外壳/载荷分界；行尾以 ``|`` + LF 结束（最后一条记录可无尾 ``|``）。
  - 存储只追加：同一 id 可出现多行，按最终一致性裁决。
      * ticket 大者胜；
      * ticket 相同则文档头 client 字典序大者胜；
      * type 不参与比较。
  - 删除：再写一行且内层为空字符串（``...||``）；
      删整个文档写 ``DELETE_DOC`` + ``{"isDelete": true}``。

本模块只做"忠实解析 + 裁决"，不做任何业务语义推断。
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .errors import Eprj3FormatError

# 格式常量
OUTER_SEP = "||"          # 外壳 / 载荷分隔符
LINE_TERM = "|"           # 行尾终止符
DELETE_DOC = "DELETE_DOC"  # 文档删除标记类型
DOCHEAD = "DOCHEAD"


@dataclass
class Record:
    """一条已解析记录。

    :ivar type: 图元类型名（COMPONENT / ATTR / NET / ...）。
    :ivar id: 外壳 id；DOCHEAD 无 id，为空串。
    :ivar ticket: 逻辑时钟；缺失时按 0 处理。
    :ivar payload: 内层字典；为 ``None`` 表示空载荷（删除语义）。
    :ivar line_no: 源文件行号（从 1 起）。
    :ivar client: 记录所属文档头 client（分段时回填，裁决用）。
    """

    type: str
    id: str = ""
    ticket: int = 0
    payload: Optional[dict] = None
    line_no: int = 0
    client: str = ""

    @property
    def is_deleted_atom(self) -> bool:
        """该记录是否为"删除某条原子"的空载荷行。"""
        return self.payload is None and self.type != DOCHEAD


@dataclass
class DocumentSegment:
    """以 DOCHEAD 开头的一段文档。"""

    head: Optional[dict]
    client: str
    records: List[Record] = field(default_factory=list)
    deleted: bool = False

    @property
    def doc_type(self) -> str:
        return self.head.get("docType", "") if self.head else ""

    @property
    def uuid(self) -> str:
        return self.head.get("uuid", "") if self.head else ""

    def resolve(self) -> Dict[str, Record]:
        """段内最终一致性裁决，返回归一化 id -> 胜出记录（已剔除删除项）。"""
        return resolve_records(self.records, self.client)


# ---------------------------------------------------------------- line
def parse_line(line: str, line_no: int) -> Optional[Record]:
    """解析单行；空行返回 ``None``。

    容忍：CRLF、最后一条无尾 ``|``、缺 ticket/id。
    不容忍：缺 ``||``、外壳非 JSON、内层非 JSON（抛 Eprj3FormatError）。
    """
    raw = line.rstrip("\r\n")
    if not raw.strip():
        return None

    body = raw
    # 去掉且仅去掉一个行尾终止符（真实数据里可能缺失）
    if body.endswith(LINE_TERM):
        body = body[:-1]

    if OUTER_SEP not in body:
        raise Eprj3FormatError("缺少外壳/载荷分隔符 '||'", line_no)

    outer_str, inner_str = body.split(OUTER_SEP, 1)
    outer_str = outer_str.strip()
    if not outer_str:
        raise Eprj3FormatError("外壳为空", line_no)

    try:
        outer = _json_loads(outer_str)
    except Eprj3FormatError:
        raise
    except ValueError as exc:
        raise Eprj3FormatError(f"外壳 JSON 无法解析: {exc}", line_no)

    if not isinstance(outer, dict) or "type" not in outer:
        raise Eprj3FormatError("外壳缺少 type 字段", line_no)

    payload: Optional[dict]
    inner_str = inner_str.strip()
    if inner_str == "":
        payload = None  # 空载荷 = 删除
    else:
        try:
            payload = _json_loads(inner_str)
        except ValueError as exc:
            raise Eprj3FormatError(f"内层 JSON 无法解析: {exc}", line_no)
        if not isinstance(payload, dict):
            raise Eprj3FormatError("内层必须是 JSON 对象", line_no)

    return Record(
        type=str(outer["type"]),
        id=str(outer.get("id", "")),
        ticket=int(outer.get("ticket", 0) or 0),
        payload=payload,
        line_no=line_no,
    )


def _json_loads(text: str):
    """集中 json 调用，便于在测试中确认仅使用标准库。"""
    import json

    return json.loads(text)


def parse_stream(text: str) -> List[Record]:
    """解析完整记录流，跳过空行，保持原始顺序。"""
    records: List[Record] = []
    for no, line in enumerate(text.split("\n"), start=1):
        rec = parse_line(line, no)
        if rec is not None:
            records.append(rec)
    return records


# ---------------------------------------------------------------- consistency
def _winner(incoming: Record, current: Record, default_client: str) -> Record:
    """两条同 id 记录按最终一致性规则择一。"""
    c_in = incoming.client or default_client
    c_cur = current.client or default_client
    if incoming.ticket != current.ticket:
        return incoming if incoming.ticket > current.ticket else current
    # ticket 相同：client 字典序大者胜
    return incoming if c_in >= c_cur else current


def resolve_records(records: List[Record],
                    default_client: str = "") -> Dict[str, Record]:
    """最终一致性裁决。

    返回 id -> 胜出记录；胜出记录为空载荷（删除）的 id 不出现。
    DOCHEAD 无 id，不参与。
    """
    winners: Dict[str, Record] = {}
    for rec in records:
        if rec.type == DOCHEAD or not rec.id:
            continue
        if rec.id in winners:
            winners[rec.id] = _winner(rec, winners[rec.id], default_client)
        else:
            winners[rec.id] = rec
    # 剔除被删除的 id
    return {k: v for k, v in winners.items() if v.payload is not None}


# ---------------------------------------------------------------- segmentation
def split_documents(records: List[Record]) -> List[DocumentSegment]:
    """按 DOCHEAD 把记录流切成文档段。

    首条 DOCHEAD 之前若有记录，归入 head=None 的段（异常存量，不丢弃）。
    """
    segments: List[DocumentSegment] = []
    current: Optional[DocumentSegment] = None

    for rec in records:
        if rec.type == DOCHEAD:
            current = DocumentSegment(
                head=rec.payload or {},
                client=(rec.payload or {}).get("client", ""),
                records=[rec],
            )
            segments.append(current)
        else:
            if current is None:
                current = DocumentSegment(head=None, client="", records=[])
                segments.append(current)
            current.records.append(rec)

    # 标记 DELETE_DOC 文档删除
    for seg in segments:
        for rec in seg.records:
            if rec.type == DELETE_DOC and rec.payload \
                    and rec.payload.get("isDelete") is True:
                seg.deleted = True
                break

    # 回填每条记录的 client，供跨 client 裁决
    for seg in segments:
        for rec in seg.records:
            if not rec.client:
                rec.client = seg.client

    return segments
