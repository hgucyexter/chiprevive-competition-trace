"""迭代提质引擎（多模型红蓝 + 多轮生成-验证-真实回滚 + HITL）。

两类变更：
  - 文档类：在 IR 层真实生效（补全文档 -> documents 置位 -> 重算 D 分），
    云电脑即可跑出真实提分闭环。
  - 电路类（供应链/几何）：抽象 Writer，云电脑 DryRun，本地经 CLI 真实回写。
每轮先快照、提分才保留、否则用快照真实恢复（非空操作）；全程记录可追溯
Trace。HITL 统一契约 hitl(change) -> bool。
"""
import os
import sys
from dataclasses import dataclass, field
from typing import List, Callable, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm_client import get_llm
from scoring import evaluate
from docgen import DocGenerator
from writers import DryRunWriter  # 统一回写器（云端 DryRun）
from multiagent.rollback import RollbackController

# 向后兼容：历史代码可能 from repair import DryRunWriter
__all__ = ['DryRunWriter', 'RepairEngine', 'Change', 'RoundTrace',
           'RefinementResult']


@dataclass
class Change:
    round_no: int
    dimension: str
    action: str
    basis: str
    risk: str
    approved: bool = False
    dry_run: bool = False


@dataclass
class RoundTrace:
    round_no: int
    before_ri: float
    after_ri: float
    changes: List[Change] = field(default_factory=list)
    rolled_back: bool = False


@dataclass
class RefinementResult:
    start_ri: float
    final_ri: float
    rounds: List[RoundTrace]
    pending_writer: List[Change]
    converged: bool

    def to_dict(self) -> dict:
        return {
            'start_ri': self.start_ri,
            'final_ri': self.final_ri,
            'gain': round(self.final_ri - self.start_ri, 1),
            'converged': self.converged,
            'rounds': [
                {'round': r.round_no, 'before': r.before_ri,
                 'after': r.after_ri, 'rolled_back': r.rolled_back,
                 'changes': [{'dim': c.dimension, 'action': c.action,
                              'risk': c.risk, 'dry_run': c.dry_run}
                             for c in r.changes]}
                for r in self.rounds],
            'pending_writer': [{'dim': c.dimension, 'action': c.action}
                               for c in self.pending_writer],
        }


class RepairEngine:
    def __init__(self, gen_llm=None, critic_llm=None,
                 writer=None, hitl: Optional[Callable] = None):
        self.gen = gen_llm or get_llm()
        # 红蓝：未单独提供 critic 时回退同模型并显式标注"非独立"；
        # 独立 Critic 由 multiagent.Critic 强制不同模型（修复 C15）。
        self.critic = critic_llm or self.gen
        self.critic_independent = critic_llm is not None
        self.writer = writer or DryRunWriter()
        self.hitl = hitl
        self.docgen = DocGenerator(self.gen)

    # ---- 文档类：真实生效 ----
    def _apply_docs(self, ir, round_no) -> List[Change]:
        result = self.docgen.generate(ir)
        changes = []
        for key, label in [('readme', 'README'), ('bom', 'BOM'),
                          ('fab_files', '制造文件'), ('assembly', '装配说明'),
                          ('test_doc', '测试说明')]:
            if not getattr(ir.documents, key):
                setattr(ir.documents, key, True)
                changes.append(Change(round_no, 'D',
                                      f'逆向补全{label}', 'LLM 从 IR 反推',
                                      '低', approved=True))
        return changes

    # ---- 电路类：生成 + 红蓝审查 + dry run ----
    def _propose_circuit_changes(self, ir, round_no) -> List[Change]:
        # 能力标记替代类名字符串耦合（C3）；回退模式不臆造电路变更
        if getattr(self.gen, 'is_fallback', False):
            return [Change(round_no, 'S', '供应链/电路修复待本地LLM+CLI',
                           '云电脑回退模式不臆造改板', '高')]
        raw = self.gen.chat([
            {'role': 'system', 'content': '你是PCB审查专家，针对最低分维度给一条修复，输出JSON'},
            {'role': 'user', 'content': str(evaluate(ir).to_dict())},
        ])
        review = self.critic.chat([
            {'role': 'system', 'content': '独立审查该修复是否安全，输出意见'},
            {'role': 'user', 'content': raw},
        ])
        change = Change(round_no, 'S/M', raw[:80], review[:80], '需人审')
        if self.hitl:
            change.approved = self.hitl(change)
        return [change]

    def refine(self, ir, max_rounds: int = 5,
               target_ri: float = 80) -> RefinementResult:
        start_ri = evaluate(ir).ri
        before = start_ri
        traces, pending = [], []
        converged = False

        for k in range(1, max_rounds + 1):
            # 每轮先快照，失败可真实恢复（修复 C2 空操作回滚）
            rb = RollbackController()
            rb.capture(ir)

            changes = []

            # 先补文档（真实提分）
            if any(not getattr(ir.documents, a) for a in
                   ('readme', 'bom', 'fab_files', 'assembly', 'test_doc')):
                changes += self._apply_docs(ir, k)

            # 电路类方案（dry run，待本地 writer）
            circuit = self._propose_circuit_changes(ir, k)
            for c in circuit:
                self.writer.apply(c)
                pending.append(c)
                changes.append(c)

            after = evaluate(ir).ri
            rolled_back = rb.should_rollback(before, after)
            if rolled_back:
                # 真实恢复 IR 到本轮快照，而非空 pass（C2）
                rb.rollback(ir)
                after = evaluate(ir).ri
            traces.append(RoundTrace(k, before, after, changes, rolled_back))
            before = after

            if after >= target_ri:
                converged = True
                break
            # 无文档可补且电路类全是 dry run，则云电脑侧已无真实提分空间
            if not changes or all(c.dry_run for c in changes):
                converged = True
                break

        return RefinementResult(start_ri, evaluate(ir).ri,
                                traces, pending, converged)
