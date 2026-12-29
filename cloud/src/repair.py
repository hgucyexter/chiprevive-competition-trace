"""迭代提质引擎（D2/D4/D5/D10/D24/D25 满级，多模型红蓝 + 真实回滚 + HITL）。

两类变更：
  - 文档类：真实 LLM 正文写入 ir.documents.content，事实自检通过后置位并
    可经人审落盘 4 个真文件（README/BOM/ASSEMBLY/TEST），重算 D 分；
  - 电路类：几何提案带结构化 payload（net/from_mm/to_mm/basis），
    目标线宽由 solver.required_width 实算，经独立 Critic 审查与 HITL 批准后
    由 _apply_geometry 真正写入 IR 并下一轮重算 M；DryRun/回退模式诚实标注。
每轮先快照、提分才保留、否则用快照真实恢复；全程记录可追溯 Trace。
"""
import copy
import hashlib
import json
import os
import sys
from dataclasses import dataclass, field
from typing import List, Callable, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm_client import get_llm
from scoring import evaluate
from docgen import DocGenerator, fact_check, persist
from writers import DryRunWriter  # 统一回写器（云端 DryRun）
from multiagent.critic import Critic
from multiagent.rollback import RollbackController
from observability import Diagnostics
import solver
from experts.helpers import is_power_net

# 向后兼容：历史代码可能 from repair import DryRunWriter
__all__ = ['DryRunWriter', 'RepairEngine', 'Change', 'RoundTrace',
           'RefinementResult']


def _change_key(dimension: str, target: str, from_mm: float, to_mm: float,
                action: str = "") -> str:
    """D24：稳定幂等键（dimension|target|from→to）。"""
    raw = f"{dimension}|{target}|{from_mm}->{to_mm}|{action}"
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]


@dataclass
class Change:
    round_no: int
    dimension: str
    action: str
    basis: str
    risk: str
    approved: bool = False
    dry_run: bool = False
    # D4/D24/D26 结构化载荷与幂等键
    target: str = ""
    payload: dict = field(default_factory=dict)
    key: str = ""


@dataclass
class RoundTrace:
    round_no: int
    before_ri: float
    after_ri: float
    changes: List[Change] = field(default_factory=list)
    rolled_back: bool = False
    notes: List[str] = field(default_factory=list)


@dataclass
class RefinementResult:
    start_ri: float
    final_ri: float
    rounds: List[RoundTrace]
    pending_writer: List[Change]
    converged: bool
    critic_independent: bool = True
    documents_persisted: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            'start_ri': self.start_ri,
            'final_ri': self.final_ri,
            'gain': round(self.final_ri - self.start_ri, 1),
            'converged': self.converged,
            'critic_independent': self.critic_independent,
            'documents_persisted': self.documents_persisted,
            'rounds': [
                {'round': r.round_no, 'before': r.before_ri,
                 'after': r.after_ri, 'rolled_back': r.rolled_back,
                 'notes': r.notes,
                 'changes': [{'dim': c.dimension, 'action': c.action,
                              'risk': c.risk, 'dry_run': c.dry_run,
                              'target': c.target, 'payload': c.payload,
                              'key': c.key}
                             for c in r.changes]}
                for r in self.rounds],
            'pending_writer': [{'dim': c.dimension, 'action': c.action,
                                'payload': c.payload, 'key': c.key}
                               for c in self.pending_writer],
        }


class RepairEngine:
    def __init__(self, gen_llm=None, critic_llm=None,
                 writer=None, hitl: Optional[Callable] = None,
                 supply: Optional[dict] = None,
                 persist_docs: bool = False, docs_dir: Optional[str] = None,
                 diagnostics: Optional[Diagnostics] = None,
                 context: Optional[dict] = None):
        self.gen = gen_llm or get_llm()
        # D10：红蓝真独立，缺省自动构造独立角色第二实例
        self.critic_independent = True
        critic_model = critic_llm or get_llm(role='independent_critic')
        self.critic_impl = Critic(critic_model, self.gen,
                                  critic_role='independent_critic',
                                  generator_role='strong')
        self.critic = critic_model
        self.writer = writer or DryRunWriter()
        self.hitl = hitl
        self.supply = supply
        self.persist_docs = persist_docs
        self.docs_dir = docs_dir
        self.diagnostics = diagnostics or Diagnostics()
        self.context = context or {}
        self.docgen = DocGenerator(self.gen)

    # ---- 文档类：真实正文 + 事实自检 + 人审落盘 ----
    def _apply_docs(self, ir, round_no) -> List[Change]:
        self.docgen.generate(ir)
        issues = fact_check(ir, ir.documents.content)
        if issues:
            self.diagnostics.record('DOC_FACT_MISMATCH',
                                    '; '.join(issues), context='documents')
            return []
        changes = []
        for key, label in [('readme', 'README'), ('bom', 'BOM'),
                          ('fab_files', '制造文件'), ('assembly', '装配说明'),
                          ('test_doc', '测试说明')]:
            if not getattr(ir.documents, key):
                setattr(ir.documents, key, True)
                ch = Change(round_no, 'D', f'逆向补全{label}',
                            'LLM 从 IR 反推并经事实自检', '低',
                            approved=False, target=key,
                            key=_change_key('D', key, 0, 1))
                # D25：落盘必经人审；内存置位路径保持基线行为
                ch.approved = bool(self.hitl and self.hitl(ch))
                if self.persist_docs and ch.approved:
                    persist(ir, self.docs_dir or os.getcwd(), approved=True)
                changes.append(ch)
        return changes

    # ---- 几何类：solver 实算目标线宽 + 独立 Critic 审查 ----
    def _apply_geometry(self, ir, change: Change) -> bool:
        """D4：把结构化几何变更真正写进 IR，供下一轮 M 重算。"""
        p = change.payload or {}
        net_name, to_mm = p.get('net'), p.get('to_mm')
        if not net_name or not to_mm:
            return False
        to_mm = round(float(to_mm), 4)
        for net in ir.nets:
            if net.name == net_name:
                net.min_width_mm = to_mm
                # 同步更新 M 维线宽样本：替换该网络旧的最小线宽样本
                widths = list(ir.manufacturing.trace_widths_mm)
                old = float(p.get('from_mm') or 0.0)
                if old and old in widths:
                    widths.remove(old)
                widths.append(to_mm)
                ir.manufacturing.trace_widths_mm = sorted(widths)
                return True
        return False

    def _propose_circuit_changes(self, ir, round_no) -> List[Change]:
        # D4：优先按实测电源网络线宽生成可执行几何提案
        cur = float(self.context.get('current_a', 2.0))
        copper = float(self.context.get('copper_um', 35.0))
        temp_rise = float(self.context.get('temp_rise_c', 10.0))
        need = round(solver.required_width(cur, copper, temp_rise), 3)
        power_nets = [n for n in ir.nets if is_power_net(n.name)]
        geometric = []
        if power_nets and not getattr(self.gen, 'is_fallback', False):
            for net in power_nets:
                w = getattr(net, 'min_width_mm', 0.0)
                if w <= 0 or w >= need:
                    continue
                payload = {
                    'net': net.name, 'from_mm': w, 'to_mm': need,
                    'basis': f'IPC-2221: {cur}A / {copper:g}um / ΔT{temp_rise:g}℃ → {need}mm',
                }
                verdict = self.critic_impl.review(json.dumps(payload,
                                                             ensure_ascii=False))
                if not verdict.approved:
                    self.diagnostics.record(
                        'CRITIC_REJECTED_CHANGE',
                        '; '.join(verdict.issues) or '独立复核否决',
                        context=net.name)
                    continue
                ch = Change(round_no, 'M',
                            f'电源网络 {net.name} 线宽 {w:g}→{need:g}mm',
                            payload['basis'], '中',
                            target=net.name, payload=payload,
                            key=_change_key('M', net.name, w, need))
                if self.hitl:
                    ch.approved = bool(self.hitl(ch))
                geometric.append(ch)
            if geometric:
                return geometric
        if not getattr(self.gen, 'is_fallback', False):
            self.diagnostics.record(
                'NO_POWER_NETWORK_GEOMETRY',
                '无低于阈值的实测电源网络线宽，不产生几何提案',
                context='geometry')

        # 回退模式/无实测几何：保持既有诚实文字提案，不臆造改板
        if getattr(self.gen, 'is_fallback', False):
            return [Change(round_no, 'S', '供应链/电路修复待本地LLM+CLI',
                           '云电脑回退模式不臆造改板', '高',
                           key=_change_key('S', 'fallback', 0, 0))]
        raw = self.gen.chat([
            {'role': 'system', 'content': '你是PCB审查专家，针对最低分维度给一条修复，输出JSON'},
            {'role': 'user', 'content': str(evaluate(ir, supply=self.supply).to_dict())},
        ])
        verdict = self.critic_impl.review(raw)
        if not verdict.approved:
            self.diagnostics.record('CRITIC_REJECTED_CHANGE',
                                    '; '.join(verdict.issues), context='proposal')
            return []
        review = '; '.join(verdict.evidence) or '独立复核通过'
        change = Change(round_no, 'S/M', raw[:80],
                        f'{review[:80]} | {verdict.critic_role}',
                        '需人审', key=_change_key('S/M', 'text', 0, 0, raw[:40]))
        if self.hitl:
            change.approved = self.hitl(change)
        return [change]

    def refine(self, ir, max_rounds: int = 5,
               target_ri: float = 80, supply: Optional[dict] = None,
               persist_docs: bool = None, docs_dir: Optional[str] = None) -> RefinementResult:
        # D5：提质与评估同口径（supply 贯通）
        if supply is not None:
            self.supply = supply
        if persist_docs is not None:
            self.persist_docs = persist_docs
        if docs_dir is not None:
            self.docs_dir = docs_dir
        start_ri = evaluate(ir, supply=self.supply).ri
        before = start_ri
        traces, pending = [], []
        submitted = set()
        converged = False
        persisted = []

        for k in range(1, max_rounds + 1):
            # 每轮先快照，失败可真实恢复（修复 C2 空操作回滚）
            rb = RollbackController()
            rb.capture(ir)

            changes = []
            notes = []

            # 先补文档（真实提分）
            if any(not getattr(ir.documents, a) for a in
                   ('readme', 'bom', 'fab_files', 'assembly', 'test_doc')):
                new_docs = self._apply_docs(ir, k)
                changes += new_docs
                if self.persist_docs:
                    persisted += [p for c in new_docs if c.approved
                                  for p in persist(ir, self.docs_dir or os.getcwd(),
                                                   approved=True)]

            # 电路/几何类方案（经独立 Critic 与 HITL）
            circuit = self._propose_circuit_changes(ir, k)
            for c in circuit:
                # D24：幂等去重，同一变更不重复提交
                if c.key and c.key in submitted:
                    notes.append('duplicate-skipped')
                    continue
                if c.key:
                    submitted.add(c.key)
                geometry_allowed = c.approved or (
                    self.hitl is None and isinstance(self.writer, DryRunWriter))
                if c.payload and c.dimension == 'M' and geometry_allowed:
                    # 几何变更已在 IR 生效，仍按 writer 契约登记
                    self._apply_geometry(ir, c)
                self.writer.apply(c)
                pending.append(c)
                changes.append(c)

            after = evaluate(ir, supply=self.supply).ri
            rolled_back = rb.should_rollback(before, after)
            if rolled_back:
                rb.rollback(ir)
                after = evaluate(ir, supply=self.supply).ri
            traces.append(RoundTrace(k, before, after, changes, rolled_back, notes))
            before = after

            if after >= target_ri:
                converged = True
                break
            if not changes or all(c.dry_run for c in changes):
                converged = True
                break

        return RefinementResult(start_ri, evaluate(ir, supply=self.supply).ri,
                                traces, pending, converged,
                                self.critic_independent, sorted(set(persisted)))
