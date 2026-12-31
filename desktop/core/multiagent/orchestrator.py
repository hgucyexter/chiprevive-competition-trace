"""多 Agent 编排器（D5/D10/D11/D12/D31 + 003-高1）：DAG 执行 + 步骤路由 + 真 Critic + HITL + 真实回滚。

按 DAG 分层执行：层内节点独立；专家分析为确定性代码（路由到
deterministic_code）；写操作节点先经独立 Critic 复核，再经 HITL 审批，
通过且非 dry_run 才由 Writer 落地；结构化几何提案在批准后真实写入内存
BoardIR（不物化 .eprj3），供下一轮 M 维重算；dry_run 只登记不审批；
每轮快照，降分真实回滚；步骤 Trace 记录真实前后 RI。
"""
import json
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
from observability import Diagnostics
from llm_client import get_llm
from geometry import apply_geometry_payload, geometry_validator


class MultiAgentOrchestrator:
    def __init__(self, router: Optional[ModelRouter] = None,
                 critic: Optional[Critic] = None,
                 hitl: Any = None, writer=None,
                 planner: Optional[Planner] = None,
                 diagnostics: Optional[Diagnostics] = None):
        self.planner = planner or Planner()
        self.router = router or ModelRouter()
        # D10：缺省构造独立角色 Critic（不同角色键/系统提示/温度）
        self.critic_independent = True
        self.critic = critic or Critic(
            get_llm(role='independent_critic'),
            get_llm(role='strong'),
            critic_role='independent_critic',
            generator_role='strong')
        self.hitl = as_hitl(hitl)
        self.writer = writer or DryRunWriter()
        self.trace = TraceLog()
        self.diagnostics = diagnostics or Diagnostics()
        self._current_supply = None
        self._current_before = 0.0
        self._submitted = set()

    def plan(self, ir):
        experts = build_registry()
        return self.planner.build_graph(experts)

    def execute_layer(self, names, ir, context) -> int:
        """执行一层（层内节点独立）。返回本层真实触发的写操作计数。"""
        registry = {e.name: e for e in build_registry()}
        writes = 0
        before_ri = self._current_before
        for name in names:
            expert = registry[name]
            # 专家规则分析是确定性代码：路由必须指向 deterministic
            role = self.router.route(COMPUTE)
            before_step = evaluate(ir, supply=self._current_supply).ri
            result = expert.analyze(ir, context)
            for proposal in result.proposals:
                # 003-高1：可执行结构化几何提案走载荷审查 + 确定性越界校验
                is_geometry = (bool(proposal.payload)
                               and proposal.dimension == 'M'
                               and not proposal.dry_run)
                if is_geometry:
                    review_text = json.dumps(proposal.payload,
                                             ensure_ascii=False)
                    validator = lambda t: geometry_validator(t, ir)
                else:
                    review_text = (f"{proposal.action} | "
                                   f"{proposal.target} | {proposal.basis}")
                    validator = None
                # D10：写操作前调用独立 Critic，未通过不得 apply
                verdict = self.critic.review(review_text, validator=validator)
                if not verdict.approved:
                    self.diagnostics.record(
                        'CRITIC_REJECTED_PROPOSAL',
                        '; '.join(verdict.issues) or '独立复核否决',
                        context=name)
                    continue
                # D24：结构化几何提案幂等去重
                if is_geometry and proposal.key:
                    if proposal.key in self._submitted:
                        self.trace.add(name, COMPUTE, role, before_step,
                                       before_step, approved=None,
                                       note='duplicate-skipped:' + proposal.action)
                        continue
                    self._submitted.add(proposal.key)
                # D11：dry_run 只登记不审批；真实提案走审批 → 通过才写
                if proposal.dry_run:
                    self.trace.add(name, COMPUTE, role, before_step,
                                   before_step, approved=None,
                                   note='dry_run:' + proposal.action)
                    continue
                approved = self.hitl.approve(proposal)
                if not approved:
                    self.diagnostics.record(
                        'WRITE_DENIED_BY_HITL',
                        f'真实提案被 HITL 拒批，未写入: {proposal.action}',
                        context=name)
                    self.trace.add(name, COMPUTE, role, before_step,
                                   before_step, approved=False,
                                   note='denied:' + proposal.action)
                    continue
                proposal.approved = True
                if is_geometry:
                    if not apply_geometry_payload(ir, proposal.payload):
                        self.diagnostics.record(
                            'GEOMETRY_APPLY_FAILED',
                            f'结构化几何提案未能命中 IR 网络: {proposal.target}',
                            context=name)
                        self.trace.add(name, COMPUTE, role, before_step,
                                       before_step, approved=False,
                                       note='geometry-apply-failed:' + proposal.action)
                        continue
                    self.writer.apply(proposal)
                    # Writer 登记不改"已在内存 IR 生效"的真实语义；物化仍需显式开关
                    proposal.dry_run = False
                    self.diagnostics.record(
                        'GEOMETRY_APPLIED_IN_IR',
                        f'{proposal.action}（仅内存 IR，未物化 .eprj3）',
                        context=name)
                else:
                    self.writer.apply(proposal)
                writes += 1
                after_step = evaluate(ir, supply=self._current_supply).ri
                # D31：记录真实前后 RI，不再恒 0
                note = ('IR_GEOMETRY_APPLIED:' if is_geometry else '') + proposal.action
                self.trace.add(name, COMPUTE, role, before_step, after_step,
                               approved=True, note=note)
                before_step = after_step
        return writes

    def refine(self, ir, max_rounds: int = 5,
               target_ri: float = 80, context: Optional[dict] = None,
               supply: Optional[dict] = None) -> dict:
        context = context or {}
        self._current_supply = supply
        self._submitted = set()
        dag = self.plan(ir)
        layers = dag.layers()
        start_ri = evaluate(ir, supply=supply).ri
        before = start_ri
        converged = False
        round_summaries = []

        for k in range(1, max_rounds + 1):
            rb = RollbackController()
            rb.capture(ir)
            self._current_before = before
            writes = 0
            for layer in layers:
                writes += self.execute_layer(layer, ir, context)

            after = evaluate(ir, supply=supply).ri
            rolled_back = rb.should_rollback(before, after)
            if rolled_back:
                rb.rollback(ir)          # 真实恢复，非空操作
                after = evaluate(ir, supply=supply).ri
            self.trace.add(f"round_{k}", "round", DETERMINISTIC, before,
                           after, approved=not rolled_back,
                           note="rolled_back" if rolled_back else "kept")
            round_summaries.append(
                {'round': k, 'before': before, 'after': after,
                 'rolled_back': rolled_back, 'writes': writes})
            before = after
            if after >= target_ri:
                converged = True
                break
            # D12：无有效变更即收敛，不再用 after<=before 一刀切
            if writes == 0 and not rolled_back:
                converged = True
                break

        return {
            'start_ri': start_ri,
            'final_ri': evaluate(ir, supply=supply).ri,
            'converged': converged,
            'rounds': round_summaries,
            'trace': self.trace.to_list(),
            'dag_layers': layers,
            'critic_independent': self.critic_independent,
            'diagnostics': self.diagnostics.to_list(),
        }
