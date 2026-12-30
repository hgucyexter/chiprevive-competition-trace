"""专家 Agent 统一契约。

所有专业专家（电源/安全/Layout/仿真/重构…）都实现 Expert 接口：
  analyze(ir, context) -> ExpertResult
统一输入 BoardIR + context，统一输出 findings/proposals/metrics，
保证可插拔、可被 Planner 按 DAG 调度，且不依赖第三方库。
"""
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional


@dataclass
class Finding:
    severity: str          # critical | warning | info
    rule: str              # 规则编号
    message: str
    evidence: str = ""


@dataclass
class Proposal:
    action: str
    target: str
    basis: str
    confidence: float = 0.0
    requires_human: bool = True
    dry_run: bool = True
    # D26：统一 Proposal/Change 真实 writer 契约
    approved: bool = False
    dimension: str = ""
    key: str = ""
    # 003-高1：可执行结构化几何载荷（net/from_mm/to_mm/basis）
    payload: dict = field(default_factory=dict)


@dataclass
class ExpertResult:
    expert: str
    stage: str
    findings: List[Finding] = field(default_factory=list)
    proposals: List[Proposal] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    status: str = "ok"             # ok | degraded | placeholder
    note: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        return d

    @property
    def n_critical(self) -> int:
        return sum(1 for f in self.findings if f.severity == "critical")


class Expert:
    name = "base"
    stage = "generic"
    desc = ""

    def analyze(self, ir, context: Optional[dict] = None) -> ExpertResult:
        raise NotImplementedError

    def _result(self, status: str = "ok", note: str = "") -> ExpertResult:
        return ExpertResult(expert=self.name, stage=self.stage,
                            status=status, note=note)
