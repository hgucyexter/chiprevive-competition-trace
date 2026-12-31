"""M3 多 Agent 离线测试（DAG/路由/Critic/回滚/Trace/编排，零 LLM）。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'core'))

from board_ir import BoardIR, Documents
from multiagent import (
    Planner, DAG, Node, ModelRouter, DETERMINISTIC, COMPUTE, DIAGNOSE,
    FINAL_REVIEW, Critic, CriticVerdict, RollbackController,
    snapshot_ir, restore_ir, TraceLog, MultiAgentOrchestrator)
from experts import build_registry


class _FakeModel:
    def __init__(self, label):
        self.label = label

    def chat(self, messages):
        return '{"verdict":"approve","issues":[],"evidence":["结构化复核"]}'


def main():
    n = 0

    # ---- DAG 规划 ----
    experts = build_registry()
    dag = Planner().build_graph(experts)
    assert isinstance(dag, DAG)
    layers = dag.layers()
    # 每层内节点不依赖同层；后层依赖前层
    all_names = [x for layer in layers for x in layer]
    assert sorted(all_names) == sorted(dag.order)
    n += 1; print("PASS - A1 DAG 构建与拓扑分层")

    # 依赖方向：同阶段节点不互相依赖
    for layer in layers:
        for name in layer:
            assert not any(d in layer for d in dag.nodes[name].depends_on)
    n += 1; print("PASS - A2 同层节点独立可并行")

    # 环检测
    cyclic = DAG(nodes={'a': Node('a', 's', ['b']),
                        'b': Node('b', 's', ['a'])},
                 order=['a', 'b'])
    try:
        cyclic.layers(); raise AssertionError
    except RuntimeError:
        pass
    n += 1; print("PASS - A3 环检测抛错")

    # ---- 路由 ----
    r = ModelRouter()
    assert r.route(COMPUTE) == DETERMINISTIC
    assert r.is_deterministic(COMPUTE)
    assert r.route(DIAGNOSE) == 'strong'
    assert r.route(FINAL_REVIEW) == 'independent_critic'
    assert r.model_for(COMPUTE) is None
    n += 1; print("PASS - A4 步骤级模型路由")

    # 模型注入与工厂
    r2 = ModelRouter(models={'strong': _FakeModel('s')})
    assert r2.model_for(DIAGNOSE).label == 's'
    r3 = ModelRouter(model_factory=lambda role: _FakeModel(role))
    assert r3.model_for(FINAL_REVIEW).label == 'independent_critic'
    try:
        ModelRouter().model_for(DIAGNOSE); raise AssertionError
    except KeyError:
        pass
    n += 1; print("PASS - A5 模型注入/工厂/缺失报错")

    # ---- Critic 强制不同模型 ----
    gen = _FakeModel('gen'); rev = _FakeModel('rev')
    c = Critic(rev, gen, critic_role='critic', generator_role='gen')
    verdict = c.review('proposal', validator=lambda t: [])
    assert isinstance(verdict, CriticVerdict) and verdict.approved
    n += 1; print("PASS - A6 独立 Critic 复核通过")

    # 同实例/同角色被拒
    try:
        Critic(gen, gen); raise AssertionError
    except ValueError:
        pass
    try:
        Critic(rev, gen, critic_role='x', generator_role='x'); raise AssertionError
    except ValueError:
        pass
    n += 1; print("PASS - A7 Critic 同模型/同角色强制拒绝")

    # validator 发现问题 -> 不批准
    v = Critic(rev, gen, 'c', 'g').review(
        'p', validator=lambda t: ['越界'])
    assert not v.approved and v.issues == ['越界']
    n += 1; print("PASS - A8 Critic 校验问题否决方案")

    # ---- 回滚 ----
    ir = BoardIR(documents=Documents(readme=True))
    snap = snapshot_ir(ir)
    ir.documents.readme = False
    assert snap.documents.readme is True  # 快照不受后续修改影响
    restore_ir(ir, snap)
    assert ir.documents.readme is True
    n += 1; print("PASS - A9 快照隔离与真实恢复")

    rb = RollbackController()
    rb.capture(ir)
    assert rb.should_rollback(10, 9) and not rb.should_rollback(9, 10)
    ir.documents.readme = False
    assert rb.rollback(ir) and ir.documents.readme is True
    try:
        RollbackController().rollback(ir); raise AssertionError
    except RuntimeError:
        pass
    n += 1; print("PASS - A10 RollbackController 判定与恢复")

    # ---- Trace ----
    tl = TraceLog()
    tl.add('s1', COMPUTE, DETERMINISTIC, 10, 12, approved=True, note='x')
    d = tl.to_list()[0]
    assert set(d) == {'step', 'kind', 'model_role', 'before', 'after',
                      'approved', 'note'}
    assert d['after'] == 12
    n += 1; print("PASS - A11 步骤级 Trace 结构")

    # ---- 编排器端到端 ----
    o = MultiAgentOrchestrator()
    ir2 = BoardIR(documents=Documents())
    out = o.refine(ir2, max_rounds=2, target_ri=99)
    assert 'dag_layers' in out and 'trace' in out
    assert out['final_ri'] >= out['start_ri']
    assert any(s['before'] != 0 or s['after'] != 0 for s in out['trace'])
    n += 1; print("PASS - A12 编排器端到端产出 trace/DAG（D12/D31口径）")

    # 真实回滚在编排中可触发（构造降分场景）
    class _BadOrch(MultiAgentOrchestrator):
        def execute_layer(self, names, ir, context):
            ir.documents.readme = False  # 破坏已存在的 readme
            return 0
    ir3 = BoardIR(documents=Documents(readme=True))
    bo = _BadOrch()
    o3 = bo.refine(ir3, max_rounds=1)
    rb_notes = [s for s in bo.trace.to_list() if s['note'] == 'rolled_back']
    assert rb_notes  # 降分被真实回滚
    n += 1; print("PASS - A13 编排中降分触发真实回滚")

    print(f"\n========== {n}/{n} 通过 ==========")
    return n


if __name__ == '__main__':
    main()
