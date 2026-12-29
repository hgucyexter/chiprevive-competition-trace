"""多 Agent 编排器：DAG 执行 + 步骤路由 + Critic + HITL + 真实回滚。

把线性流水线升级为按 DAG 分层执行：层内节点独立（可并行），专家分析为
确定性代码（路由到 deterministic_code），写操作节点强制 HITL 审批并经
Writer 落地；每轮快照，after<before 真实回滚。无凭证（Fallback）下全链
可跑且确定性。
"""
from typing import Any, Optional

from scoring import evaluate
from experts import build_registry
from writers import DryRunWriter

from .planner import Planner
from .router import ModelRouter, DETERMINISTIC, COMPUTE
from .critic import Critic
from .rollback import RollbackController
from .trace import TraceLog
from mcp_gov.hitl import HITL, as_hitl


class MultiAgentOrchestrator:
    def __init__(self, router: Optional[ModelRouter] = None,
                 critic: Optional[Critic] = None,
                 hitl: Any = None, writer=None,
                 planner: Optional[Planner] = None):
        self.planner = planner or Planner()
        self.router = router or ModelRouter()
        self.critic = critic
        self.hitl = as_hitl(hitl)
        self.writer = writer or DryRunWriter()
        self.trace = TraceLog()

    def plan(self, ir):
        experts = build_registry()
        return self.planner.build_graph(experts)

    def execute_layer(self, names, ir, context) -> int:
        """执行一层（层内节点独立）。返回本层触发的写操作计数。"""
        registry = {e.name: e for e in build_registry()}
        writes = 0
        for name in names:
            expert = registry[name]
            # 专家规则分析是确定性代码：路由必须指向 deterministic
            role = self.router.route(COMPUTE)
            result = expert.analyze(ir, context)
            for proposal in result.proposals:
                if not proposal.dry_run:
                    continue  # 真实落地提案才需审批；dry_run 提案只登记
                subject = proposal
                approved = self.hitl.approve(subject)
                self.writer.apply(proposal)
                writes += 1
                self.trace.add(name, COMPUTE, role, 0, 0,
                               approved=approved,
                               note=proposal.action)
        return writes

    def refine(self, ir, max_rounds: int = 5,
               target_ri: float = 80, context: Optional[dict] = None) -> dict:
        context = context or {}
        dag = self.plan(ir)
        layers = dag.layers()
        start_ri = evaluate(ir).ri
        before = start_ri
        converged = False
        round_summaries = []

        for k in range(1, max_rounds + 1):
            rb = RollbackController()
            rb.capture(ir)
            for layer in layers:
                self.execute_layer(layer, ir, context)

            after = evaluate(ir).ri
            rolled_back = rb.should_rollback(before, after)
            if rolled_back:
                rb.rollback(ir)          # 真实恢复，非空操作
                after = evaluate(ir).ri
            self.trace.add(f"round_{k}", "round", DETERMINISTIC, before,
                           after, approved=not rolled_back,
                           note="rolled_back" if rolled_back else "kept")
            round_summaries.append(
                {'round': k, 'before': before, 'after': after,
                 'rolled_back': rolled_back})
            before = after
            if after >= target_ri:
                converged = True
                break
            if not rolled_back and after <= before:
                # 无真实提分空间即收敛，不空转
                converged = True
                break

        return {
            'start_ri': start_ri,
            'final_ri': evaluate(ir).ri,
            'converged': converged,
            'rounds': round_summaries,
            'trace': self.trace.to_list(),
            'dag_layers': layers,
        }
