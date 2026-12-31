"""统一诊断收集器（确定性、零 LLM、零第三方依赖）。

替换此前散落在 reader/lcsc 中的静默 continue：坏记录、单器件查询失败等
不中断主流程，但必须显式记录为 DiagnosticEvent 并可计数、可追溯。
同输入同输出；不打印、不依赖时间。
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class DiagnosticEvent:
    code: str                 # 稳定的事件码，如 "EPRJ3_BAD_PAD_COORD"
    message: str              # 人类可读原因
    source: str = ""          # 来源文件/模块
    line_no: int = 0          # 行号（无行号为 0）
    context: str = ""         # 相关标识（器件号/记录 id 等）

    def to_dict(self) -> dict:
        return {
            'code': self.code, 'message': self.message,
            'source': self.source, 'line_no': self.line_no,
            'context': self.context,
        }


class Diagnostics:
    """进程内诊断收集器（不替代异常，只承载被容错跳过的事件）。"""

    def __init__(self):
        self.events: List[DiagnosticEvent] = []

    def record(self, code: str, message: str, source: str = "",
               line_no: int = 0, context: str = "") -> DiagnosticEvent:
        event = DiagnosticEvent(code=code, message=message, source=source,
                                line_no=line_no, context=str(context))
        self.events.append(event)
        return event

    def count(self, code: Optional[str] = None) -> int:
        if code is None:
            return len(self.events)
        return sum(1 for e in self.events if e.code == code)

    def codes(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for e in self.events:
            out[e.code] = out.get(e.code, 0) + 1
        return out

    def has(self, code: str) -> bool:
        return any(e.code == code for e in self.events)

    def to_list(self) -> List[dict]:
        return [e.to_dict() for e in self.events]
