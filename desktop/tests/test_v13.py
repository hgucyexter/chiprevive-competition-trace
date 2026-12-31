"""v1.3 003-高1 回归：专家层可执行结构化几何提案（零第三方依赖、离线确定性）。

运行：PYTHONDONTWRITEBYTECODE=1 python3 tests/test_v13.py
须在清除 LLM_*/LCSC_MCP_TOKEN 的离线凭证隔离环境运行。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'core'))

from board_ir import BoardIR, ManufacturingFeatures, Net  # noqa: E402
from scoring import evaluate  # noqa: E402
from experts.board_experts import LayoutExpert  # noqa: E402
from geometry import (apply_geometry_payload, geometry_key,
                      geometry_validator)  # noqa: E402
from mcp_gov.hitl import AutoApproveHITL, AutoDenyHITL  # noqa: E402
from multiagent.orchestrator import MultiAgentOrchestrator  # noqa: E402
from writers import DryRunWriter  # noqa: E402
import orchestrator  # noqa: E402
import solver  # noqa: E402

PIC = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.kicad_pcb')
_RESULTS = []


def check(name, cond, detail=''):
    _RESULTS.append((name, bool(cond)))
    print(('PASS' if cond else 'FAIL'), '-', name, detail)


def _ir_with_thin_power(width=0.05):
    """一条 0.05mm 实测电源线：低于 0.10mm DfM 门槛，且低于 IPC-2221 需求。"""
    return BoardIR(
        nets=[Net('VCC', members=['U1.1'], min_width_mm=width)],
        manufacturing=ManufacturingFeatures(
            trace_widths_mm=[width],
            hole_diameters_mm=[0.6],
            annular_rings_mm=[0.5],
            clearances_mm=[0.2]))


def test_geometry_validator():
    need = round(solver.required_width(2.0, 35.0, 10.0), 3)
    good = {'net': 'VCC', 'from_mm': 0.05, 'to_mm': need,
            'basis': 'IPC-2221: 2A / 35um / ΔT10℃'}
    import json
    check('V13-1 合法结构化几何载荷通过校验',
          geometry_validator(json.dumps(good), _ir_with_thin_power()) == [])
    for label, payload in (
            ('非法 JSON', 'not-json'),
            ('越界线宽', dict(good, to_mm=99.0)),
            ('无改进', dict(good, to_mm=0.05)),
            ('无依据', {k: v for k, v in good.items() if k != 'basis'}),
            ('未知网络', dict(good, net='NO_SUCH_NET'))):
        issues = geometry_validator(
            json.dumps(payload) if not isinstance(payload, str) else payload,
            _ir_with_thin_power())
        check(f'V13-2 校验拒绝 {label}', bool(issues), ';'.join(issues))


def test_layout_expert_executable_proposal():
    ir = _ir_with_thin_power()
    need = round(solver.required_width(2.0, 35.0, 10.0), 3)
    r = LayoutExpert().analyze(ir, {'current_a': 2.0, 'copper_um': 35.0})
    prop = next((p for p in r.proposals if p.payload), None)
    check('V13-3 实测细电源线产出可执行几何提案',
          prop is not None and prop.dry_run is False
          and prop.dimension == 'M' and prop.key
          and prop.payload['net'] == 'VCC'
          and abs(prop.payload['to_mm'] - need) < 1e-6,
          str(prop.payload if prop else None))
    check('V13-4 幂等键与修复引擎同口径',
          prop is not None and prop.key == geometry_key('M', 'VCC', 0.05, need))

    clean = _ir_with_thin_power(width=1.2)
    r2 = LayoutExpert().analyze(clean, {'current_a': 2.0, 'copper_um': 35.0})
    check('V13-5 无低于阈值实测线宽时不产可执行几何提案',
          not any(p.payload for p in r2.proposals)
          and any(p.dry_run for p in r2.proposals))


def test_apply_geometry_payload():
    ir = _ir_with_thin_power()
    need = round(solver.required_width(2.0, 35.0, 10.0), 3)
    ok = apply_geometry_payload(ir, {
        'net': 'VCC', 'from_mm': 0.05, 'to_mm': need})
    check('V13-6 几何载荷写内存 IR 并同步 M 线宽样本',
          ok and ir.nets[0].min_width_mm == need
          and need in ir.manufacturing.trace_widths_mm
          and 0.05 not in ir.manufacturing.trace_widths_mm)
    check('V13-7 几何写入真实提 M 分',
          evaluate(_ir_with_thin_power()).sub['M'].score == 18.0
          and evaluate(ir).sub['M'].score == 25.0)


def test_multiagent_safety_default():
    ir = _ir_with_thin_power()
    orch = MultiAgentOrchestrator()
    res = orch.refine(ir, max_rounds=3)
    codes = [d['code'] for d in res['diagnostics']]
    check('V13-8 默认 AutoDeny 不写 IR 且记 WRITE_DENIED_BY_HITL',
          ir.nets[0].min_width_mm == 0.05
          and 'WRITE_DENIED_BY_HITL' in codes
          and 'GEOMETRY_APPLIED_IN_IR' not in codes)
    check('V13-9 默认路径 RI 不虚增',
          res['final_ri'] == res['start_ri'])


def test_multiagent_approved_geometry():
    ir = _ir_with_thin_power()
    orch = MultiAgentOrchestrator(hitl=AutoApproveHITL(),
                                  writer=DryRunWriter())
    res = orch.refine(ir, max_rounds=3)
    codes = [d['code'] for d in res['diagnostics']]
    notes = [s.get('note', '') for s in res['trace']]
    need = round(solver.required_width(2.0, 35.0, 10.0), 3)
    check('V13-10 显式批准后几何提案真写内存 IR',
          abs(ir.nets[0].min_width_mm - need) < 1e-6
          and 'GEOMETRY_APPLIED_IN_IR' in codes
          and any(n.startswith('IR_GEOMETRY_APPLIED:') for n in notes))
    check('V13-11 M 维与 RI 真实提分（+7.0）',
          abs(res['final_ri'] - res['start_ri'] - 7.0) < 1e-6,
          f"{res['start_ri']} -> {res['final_ri']}")
    check('V13-12 幂等去重：多轮不重复提交同一几何键',
          sum(1 for n in notes if n.startswith('IR_GEOMETRY_APPLIED:')) == 1
          and sum(1 for d in res['diagnostics']
                  if d['code'] == 'GEOMETRY_APPLIED_IN_IR') == 1)
    check('V13-13 内存 IR 写入不等于物化 .eprj3',
          isinstance(orch.writer, DryRunWriter)
          and orch.writer.write_project(ir).dry_run is True)


def test_pipeline_entry():
    out_deny = orchestrator.run_multiagent_pipeline(PIC)
    out_ok = orchestrator.run_multiagent_pipeline(PIC,
                                                  approve_geometry=True)
    check('V13-14 入口显式记录几何审批口径',
          out_deny['geometry_approval'] == 'safety_default:auto_deny'
          and out_ok['geometry_approval'] == 'explicit:auto_approve_in_memory_ir')
    check('V13-15 真实样例不臆造几何提分',
          out_ok['final']['ri'] == out_ok['initial']['ri']
          or 'GEOMETRY_APPLIED_IN_IR' in
          [d['code'] for d in out_ok['diagnostics']])


def test_partno_sidecar():
    import orchestrator
    from partno import (inject_partno, load_partno_map,
                        supply_from_verified_map)
    from board_ir import Component
    mapping = load_partno_map(PIC)
    # v1.4 口径变更（004-1）：J1 DB9 母座精确匹配 + 非采购件排除出 S 分母
    check('V13-16 真核对 sidecar 加载且编号格式合法',
          len(mapping) == 39
          and all(v['product_code'].startswith('C') for v in mapping.values()),
          f'共 {len(mapping)} 条')
    from observability import Diagnostics
    diag = Diagnostics()
    ir = _ir_with_thin_power()
    ir.components = [Component(ref, 'val') for ref in ('R1', 'R2', 'U9')]
    n = inject_partno(ir, mapping, diag)
    check('V13-17 仅注入映射内器件的真实立创编号',
          n == 2 and ir.components[0].lcsc == mapping['R1']['product_code']
          and ir.components[2].lcsc == '')
    supply = supply_from_verified_map(ir, mapping)
    check('V13-18 快照 supply 只采纳现货条目（按真实料号去重）',
          supply == {mapping['R1']['product_code']: 'instock'}
          and all(c.lcsc in supply for c in ir.components[:2]))
    check('V13-19 非法 product_code 不注入',
          inject_partno(ir, {'R2': {'product_code': 'BOGUS'}}) == 0
          and ir.components[1].lcsc == mapping['R2']['product_code'])
    out = orchestrator.run_pipeline(PIC)
    s = out['final']['sub']['S']
    # v1.4 口径变更（004-1 + 指挥端显式审批）：分母固定为 56 个 BOM 采购件，
    # S 恒等于 35×现货数/56；未批准 39/56=24.4，全部批准 56/56=35.0。
    n_instock = int(s['details'][0].split('现货 ')[1].split(' |')[0])
    check('V13-20 端到端 S 维按真实现货率（BOM 采购件分母）计分，不虚增',
          out['partno']['injected'] == out['partno']['mapped_total']
          and out['partno']['component_total'] == 63
          and abs(s['score'] - round(35.0 * n_instock / 56, 1)) < 1e-9
          and 'BOM 采购件 56' in s['details'][0]
          and '排除非采购件 7' in ' '.join(s['details']),
          str(s['details']))
    out_empty = orchestrator.run_pipeline(PIC, use_sidecar=False)
    codes = [d['code'] for d in out_empty['diagnostics']]
    check('V13-21 无映射时 S 归零并披露无立创料号（边界 7）',
          out_empty['final']['sub']['S']['score'] == 0.0
          and any('供应链数据待接入立创 MCP' in d
                  for d in out_empty['final']['sub']['S']['details']))


def main():
    for fn in (test_geometry_validator,
               test_layout_expert_executable_proposal,
               test_apply_geometry_payload,
               test_multiagent_safety_default,
               test_multiagent_approved_geometry,
               test_pipeline_entry,
               test_partno_sidecar):
        fn()
    n = len(_RESULTS)
    bad = [name for name, ok in _RESULTS if not ok]
    print(f'\nv1.3 003-高1 套件：{n - len(bad)}/{n} 通过')
    if bad:
        print('失败:', bad)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
