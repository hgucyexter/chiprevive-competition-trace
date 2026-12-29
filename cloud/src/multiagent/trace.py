"""步骤级 Trace：每步模型/依据/分数变化/审批结果可溯（确定性）。"""
from dataclasses import dataclass, field
from typing import Any, List, Optional


@dataclass
class StepTrace:
    step: str
    kind: str
    model_role: str
    before: float
    after: float
    approved: Optional[bool] = None
    note: str = ""

    def to_dict(self) -> dict:
        return {
            'step': self.step, 'kind': self.kind, 'model_role': self.model_role,
            'before': self.before, 'after': self.after,
            'approved': self.approved, 'note': self.note,
        }


class TraceLog:
    def __init__(self):
        self.steps: List[StepTrace] = []

    def add(self, step: str, kind: str, model_role: str, before: float,
            after: float, approved: Optional[bool] = None,
            note: str = "") -> StepTrace:
        st = StepTrace(step, kind, model_role, before, after, approved, note)
        self.steps.append(st)
        return st

    def to_list(self) -> List[dict]:
        return [s.to_dict() for s in self.steps]
