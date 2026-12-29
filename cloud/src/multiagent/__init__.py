"""多 Agent 编排包（M3）：DAG 规划 / 步骤路由 / Critic / 回滚 / Trace。

公共 API：
  Planner / DAG / Node
  ModelRouter / DETERMINISTIC / 步骤性质常量
  Critic / CriticVerdict
  RollbackController / snapshot_ir / restore_ir
  StepTrace / TraceLog
  MultiAgentOrchestrator
"""
from .planner import Planner, DAG, Node
from .router import (ModelRouter, DETERMINISTIC, PARSE, COMPUTE, DIAGNOSE,
                    ATTRIBUTE, REPAIR, FINAL_REVIEW)
from .critic import Critic, CriticVerdict
from .rollback import (RollbackController, snapshot_ir, restore_ir)
from .trace import StepTrace, TraceLog
from .orchestrator import MultiAgentOrchestrator

__all__ = [
    "Planner", "DAG", "Node",
    "ModelRouter", "DETERMINISTIC", "PARSE", "COMPUTE", "DIAGNOSE",
    "ATTRIBUTE", "REPAIR", "FINAL_REVIEW",
    "Critic", "CriticVerdict",
    "RollbackController", "snapshot_ir", "restore_ir",
    "StepTrace", "TraceLog",
    "MultiAgentOrchestrator",
]
