"""v1.4 004 回归：S 维非采购件口径、显式审批、能力快照只读基线、D30 矩阵（离线确定性）。

运行：PYTHONDONTWRITEBYTECODE=1 python3 tests/test_v14.py
须在清除 LLM_*/LCSC_MCP_TOKEN 的离线凭证隔离环境运行。
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'core'))

from board_ir import BoardIR, Component  # noqa: E402
from observability import Diagnostics  # noqa: E402
from scoring import (evaluate, is_procurement_component,
                     procurement_components, score_supply)  # noqa: E402
from partno import (approval_path, load_partno_approval,
                    load_verified_partno_map)  # noqa: E402
from process_capability.rules import (DEFAULT_PROFILE, available_profiles,
                                      default_profile, load_snapshot,
                                      select_profile, snapshot_info)  # noqa: E402
from experts.board_experts import LayoutExpert, StackupImpedanceExpert  # noqa: E402
import orchestrator  # noqa: E402
import solver  # noqa: E402

PIC = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.kicad_pcb')
SNAP = os.path.join(ROOT, 'core', 'process_capability',
                    'capabilities_snapshot.json')
REVIEW = os.path.join(ROOT, 'data', 'reports', 'pic_programmer_partno_review.json')
_RESULTS = []


def check(name, cond, detail=''):
    _RESULTS.append((name, bool(cond)))
    print(('PASS' if cond else 'FAIL'), '-', name, detail)


def _ir(components=None):
    return BoardIR(components=components or [Component('R1', '10K')])


def test_non_procurement_excluded():
    comps = [Component('R1', '10K'),
             Component('H1', 'CONN_1', 'MountingHole:MountingHole_4.3mm_M4'),
             Component('JP1', 'JUMPER',
                       'Jumper:SolderJumper-2_P1.3mm_Open_TrianglePad1.0x1.5mm'),
             Component('F1', '', 'Fiducial:0.5mm_Mask1mm')]
    ir = _ir(comps)
    check('V14-01 非采购件识别（安装孔/跳线/基准点）',
          [c.ref for c in procurement_components(ir)] == ['R1']
          and not is_procurement_component(comps[1])
          and not is_procurement_component(comps[2])
          and not is_procurement_component(comps[3]))
    s = score_supply(ir, {'R1': 'instock'})
    check('V14-02 非采购件不计入 S 分母且透明披露',
          s.score == 35.0
          and 'BOM 采购件 1' in s.details[0]
          and '排除非采购件 3' in ' '.join(s.details), str(s.details))
    only_non = _ir(comps[1:])
    s0 = score_supply(only_non, {})
    check('V14-03 仅含非采购件时不白拿满分',
          s0.score == 0.0 and '工程无 BOM 采购器件' in s0.details[0],
          str(s0.details))


def test_approval_contract():
    tmp = tempfile.mkdtemp(prefix='cr_v14_')
    try:
        proj = os.path.join(tmp, 'demo.kicad_pcb')
        ap = approval_path(proj)
        with open(ap, 'w', encoding='utf-8') as f:
            json.dump({'refs': {
                'R1': {'status': 'pending', 'approved_by': '指挥端',
                       'reason': '待批准', 'product_code': 'C25744',
                       'stock_status': '充足', 'stock_number': 100},
                'R2': {'status': 'approved', 'approved_by': '',
                       'reason': '无批准人', 'product_code': 'C25744',
                       'stock_status': '充足', 'stock_number': 100},
                'R3': {'status': 'approved', 'approved_by': '指挥端',
                       'reason': '无现货', 'product_code': 'C25744',
                       'stock_status': '无货', 'stock_number': 0},
                'R4': {'status': 'approved', 'approved_by': '指挥端',
                       'reason': '合法批准', 'product_code': 'C25744',
                       'stock_status': '充足', 'stock_number': 999},
            }}, f, ensure_ascii=False)
        diag = Diagnostics()
        got = load_partno_approval(proj, diag)
        codes = [e.code for e in diag.events]
        check('V14-04 审批单只采纳字段齐全且现货的显式批准',
              list(got) == ['R4']
              and codes.count('PARTNO_APPROVAL_REJECTED') == 3
              and codes.count('PARTNO_APPROVAL_APPLIED') == 1, str(codes))
        # 审批优先覆盖 sidecar
        sidecar = os.path.join(tmp, 'demo.lcsc_map.json')
        with open(sidecar, 'w', encoding='utf-8') as f:
            json.dump({'refs': {'R4': {'product_code': 'C11111',
                                      'stock_status': '充足',
                                      'stock_number': 10}}}, f)
        merged = load_verified_partno_map(proj)
        check('V14-05 同 ref 审批优先覆盖 sidecar',
              merged['R4']['product_code'] == 'C25744')
        # 非法 JSON 安全回退
        with open(ap, 'w', encoding='utf-8') as f:
            f.write('{bad json')
        check('V14-06 非法审批单安全回退空字典',
              load_partno_approval(proj) == {})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_sample_and_review():
    out = orchestrator.run_pipeline(PIC)
    s = out['final']['sub']['S']
    check('V14-07 指挥端显式批准后 S=35.0（56/56 采购件全现货）',
          s['score'] == 35.0 and '现货 56' in s['details'][0]
          and 'BOM 采购件 56' in s['details'][0]
          and '排除非采购件 7' in ' '.join(s['details']), str(s['details']))
    appr = load_partno_approval(PIC)
    check('V14-08 审批单 17 条均具备 approved_by + reason + 现货',
          os.path.exists(approval_path(PIC)) and len(appr) == 17
          and all(v.get('approved_by') and v.get('reason')
                  and v.get('stock_number', 0) > 0 for v in appr.values()))
    review = json.load(open(REVIEW, encoding='utf-8'))
    ready = [g for g in review['groups'] if g['status'] == 'ready']
    need = [g for g in review['groups'] if g['status'] == 'needs_input']
    check('V14-09 审批清单 8 组真 MCP 现货候选 + 2 组需指挥端给型号',
          len(ready) == 8 and len(need) == 2
          and [g['group_id'] for g in need] == ['C6', 'C7']
          and not review['uncovered'])
    check('V14-10 所有候选均为真实立创编号且库存>0',
          all(g['candidate']['product_code'].startswith('C')
              and g['candidate']['stock_number'] > 0
              and '真 MCP' in g['candidate']['basis'] for g in ready))
    check('V14-11 非采购件 7 个已从 S 分母排除并披露',
          len(review['non_procurement_excluded']) == 7
          and all(r.startswith('P10') or r == 'JP1'
                  for r in review['non_procurement_excluded']))
    # 无审批单场景：仅 sidecar 时仍保持 39/56、S=24.4，批准与未批准两态可复现
    from readers import read
    from partno import inject_partno, supply_from_verified_map
    tmp = tempfile.mkdtemp(prefix='cr_noappr_')
    try:
        shutil.copy(os.path.join(ROOT, 'data', 'samples',
                                 'pic_programmer.lcsc_map.json'),
                    os.path.join(tmp, 'pic_programmer.lcsc_map.json'))
        base = load_verified_partno_map(
            os.path.join(tmp, 'pic_programmer.kicad_pcb'))
        ir = read(PIC)
        inject_partno(ir, base)
        s_base = evaluate(ir, supply_from_verified_map(ir, base)).sub['S']
        check('V14-25 无审批单时仍为 sidecar 39 条、S=24.4（两态可复现）',
              len(base) == 39 and s_base.score == 24.4, str(s_base.details))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_capability_snapshot():
    snap = load_snapshot(SNAP)
    check('V14-12 板厂能力快照存在且 sha256 校验通过',
          bool(snap) and snap.get('source', '').startswith('https://')
          and snap.get('version') and snap.get('fetched_at')
          and snap.get('sha256'))
    info = snapshot_info(SNAP)
    check('V14-13 快照来源/原文/更新策略可追溯',
          info['source'] == snap['source']
          and '0.10 / 0.10 mm' in info['source_excerpt']
          and '运行时只读' in info['update_policy'])
    prof = default_profile(SNAP)
    check('V14-14 默认 profile 走只读快照且阈值与内置一致',
          prof.version == snap['version']
          and prof.min_trace_width_mm == DEFAULT_PROFILE.min_trace_width_mm
          and prof.min_trace_spacing_mm == DEFAULT_PROFILE.min_trace_spacing_mm
          and prof.min_drill_diameter_mm == DEFAULT_PROFILE.min_drill_diameter_mm
          and prof.min_annular_ring_mm == DEFAULT_PROFILE.min_annular_ring_mm)
    check('V14-15 select_profile 按层数/2oz 选档且带版本',
          select_profile(2, '1oz', available_profiles(SNAP)).name
          == 'JLCPCB_FR4_1oz_1-2L'
          and select_profile(4, '2oz', available_profiles(SNAP)).version
          == snap['version'])
    # 篡改 sha256 必须拒绝
    tmp = tempfile.mkdtemp(prefix='cr_snap_')
    try:
        bad = os.path.join(tmp, 'capabilities_snapshot.json')
        data = dict(snap, sha256='0' * 64)
        with open(bad, 'w', encoding='utf-8') as f:
            json.dump(data, f)
        check('V14-16 篡改 sha256 的快照被拒绝',
              load_snapshot(bad) == {}
              and default_profile(bad) == DEFAULT_PROFILE)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_d30_matrix_and_stackup():
    m1 = solver.ipc2152_capacity_matrix(1.0, layers=2)
    m4 = solver.ipc2152_capacity_matrix(1.0, layers=4)
    check('V14-17 IPC-2152 矩阵含 1oz/2oz × 外层/内层',
          set(m1) == {'1oz_outer', '1oz_inner', '2oz_outer', '2oz_inner'}
          and all(v['current_a'] > 0 for v in m1.values()))
    check('V14-18 2oz 载流高于 1oz、内层低于外层',
          m1['2oz_outer']['current_a'] > m1['1oz_outer']['current_a']
          and m1['1oz_inner']['current_a'] < m1['1oz_outer']['current_a'])
    check('V14-19 4+ 层内层散热修正比 2 层更保守',
          m4['1oz_inner']['current_a'] < m1['1oz_inner']['current_a']
          and m4['1oz_outer']['current_a'] == m1['1oz_outer']['current_a'])
    need = solver.required_width_ipc2152(2.0, layers=4, outer=False)
    check('V14-20 反解线宽与矩阵正向载流互校一致',
          solver.ipc2152_capacity_matrix(need, layers=4)['1oz_inner']['current_a']
          >= 1.99)
    z2 = solver.stackup_impedance(0.25, 0.25, 2, 0.2, mode='auto')
    z4 = solver.stackup_impedance(0.25, 0.25, 4, 0.2, mode='auto')
    check('V14-21 叠层联动：2 层微带 / 4+ 层带状线，均标 assumed',
          z2['mode'] == 'microstrip' and z4['mode'] == 'stripline'
          and z2['assumed'] and z4['assumed']
          and z2['z0_ohm'] > 0 and z4['zdiff_ohm'] > 0)
    zg = solver.stackup_impedance(0.25, 0.50, 2, 0.2, mode='microstrip')
    check('V14-22 差分阻抗随线距增大而增大',
          zg['zdiff_ohm'] > z2['zdiff_ohm'])
    ir = _ir()
    la = LayoutExpert().analyze(ir, {})
    check('V14-23 LayoutExpert 输出 IPC-2152 互校与层叠矩阵',
          'ipc2152_capacity_range' in la.metrics
          and 'ipc2152_matrix' in la.metrics
          and la.metrics['ipc2152_capacity_range']['delta_pct'] >= 0)
    sa = StackupImpedanceExpert().analyze(ir, {})
    check('V14-24 StackupImpedanceExpert 输出矩阵/叠层阻抗/可制造性联动',
          'ipc2152_capacity_matrix' in sa.metrics
          and sa.metrics['stackup_impedance']['mode'] == 'microstrip'
          and 'manufacturable' in sa.metrics['stackup_manufacturability']
          and sa.metrics['stackup_manufacturability']['profile'].startswith('JLCPCB_'))


def main():
    for fn in (test_non_procurement_excluded, test_approval_contract,
               test_sample_and_review, test_capability_snapshot,
               test_d30_matrix_and_stackup):
        fn()
    bad = [n for n, ok in _RESULTS if not ok]
    print(f'\nv1.4 004 套件：{len(_RESULTS) - len(bad)}/{len(_RESULTS)} 通过')
    if bad:
        print('失败:', bad)
        sys.exit(1)


if __name__ == '__main__':
    main()
