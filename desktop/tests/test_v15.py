"""v1.5 005 回归：能力快照全文件 SHA256 与篡改回退、D30 完整 8 组矩阵与载流/阻抗联立。

运行：PYTHONDONTWRITEBYTECODE=1 python3 tests/test_v15.py
须在清除 LLM_*/LCSC_MCP_TOKEN 的离线凭证隔离环境运行。
"""
import copy
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'core'))

from board_ir import BoardIR, Component, Stackup  # noqa: E402
from process_capability.m_score import score_manufacturing  # noqa: E402
from experts.board_experts import StackupImpedanceExpert  # noqa: E402
from process_capability.rules import (DEFAULT_PROFILE, available_profiles,
                                      canonical_sha256, default_profile,
                                      load_snapshot, select_profile,
                                      snapshot_info)  # noqa: E402
import orchestrator  # noqa: E402
import solver  # noqa: E402

PIC = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.kicad_pcb')
SNAP = os.path.join(ROOT, 'core', 'process_capability',
                    'capabilities_snapshot.json')
_RESULTS = []


def check(name, cond, detail=''):
    _RESULTS.append((name, bool(cond)))
    print(('PASS' if cond else 'FAIL'), '-', name, detail)


def _write(tmp, data, name='capabilities_snapshot.json'):
    p = os.path.join(tmp, name)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    return p


def test_snapshot_integrity():
    snap = load_snapshot(SNAP)
    info = snapshot_info(SNAP)
    check('V15-01 快照全文件 sha256 自洽且标记为已验证',
          bool(snap) and info['sha256'] == canonical_sha256(snap)
          and info['integrity'] == 'sha256_verified')
    check('V15-02 4 档 profile 全部来自能力页原文且可追溯',
          len(snap['profiles']) == 4
          and all(p.get('derivation') == 'page_exact'
                  and p.get('source_excerpt') for p in snap['profiles'])
          and set(info['source_exact']) == {
              '1oz_1-2L', '1oz_4L+', '2oz_1-2L', '2oz_4L+'})
    expected = {
        'JLCPCB_FR4_1oz_1-2L': (0.10, 0.10),
        'JLCPCB_FR4_1oz_4L+': (0.09, 0.09),
        'JLCPCB_FR4_2oz_1-2L': (0.16, 0.16),
        'JLCPCB_FR4_2oz_4L+': (0.15, 0.15),
    }
    got = {p['name']: (p['min_trace_width_mm'], p['min_trace_spacing_mm'])
           for p in snap['profiles']}
    check('V15-03 1oz/2oz × 1-2L/4L+ 阈值与能力页原文逐项一致',
          got == expected, str(got))
    params = [(2, '1oz', 'JLCPCB_FR4_1oz_1-2L'),
              (2, '2oz', 'JLCPCB_FR4_2oz_1-2L'),
              (4, '1oz', 'JLCPCB_FR4_1oz_4L+'),
              (4, '2oz', 'JLCPCB_FR4_2oz_4L+')]
    check('V15-04 select_profile 双维度精确匹配（修复 4L+2oz 错选）',
          all(select_profile(l, oz, available_profiles(SNAP)).name == name
              for l, oz, name in params),
          str([select_profile(l, oz, available_profiles(SNAP)).name
               for l, oz, _ in params]))
    check('V15-05 内置常量与只读快照阈值完全一致',
          all(select_profile(l, oz, available_profiles(SNAP)).min_trace_width_mm
              == select_profile(l, oz).min_trace_width_mm
              for l, oz, _ in params))

    tmp = tempfile.mkdtemp(prefix='cr_snap15_')
    try:
        mutated = {}
        m1 = copy.deepcopy(snap)
        m1['profiles'][0]['min_trace_width_mm'] = 0.01
        mutated['篡改阈值'] = m1
        m2 = copy.deepcopy(snap)
        m2['source_excerpt'] = '伪造原文'
        mutated['篡改原文'] = m2
        m3 = copy.deepcopy(snap)
        m3['update_policy'] = '自动更新'
        mutated['篡改更新策略'] = m3
        m4 = copy.deepcopy(snap)
        m4['sha256'] = '0' * 64
        mutated['篡改 sha256'] = m4
        for label, data in mutated.items():
            p = _write(tmp, data)
            check(f'V15-06 {label} 被拒绝并回退内置',
                  load_snapshot(p) == {}
                  and default_profile(p) == DEFAULT_PROFILE
                  and snapshot_info(p)['integrity'] == 'fallback_builtin')
        bad = os.path.join(tmp, 'capabilities_snapshot.json')
        with open(bad, 'w', encoding='utf-8') as f:
            f.write('{broken json')
        check('V15-07 坏 JSON 被拒绝并回退内置',
              load_snapshot(bad) == {} and default_profile(bad) == DEFAULT_PROFILE)
        stripped = copy.deepcopy(snap)
        stripped['profiles'] = []
        stripped['sha256'] = canonical_sha256(stripped)
        p = _write(tmp, stripped)
        check('V15-08 空 profiles 快照被拒绝并回退内置',
              load_snapshot(p) == {} and default_profile(p) == DEFAULT_PROFILE)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_report_discloses_snapshot():
    out = orchestrator.run_pipeline(PIC, use_sidecar=False)
    cap = out.get('capability_snapshot') or {}
    check('V15-09 流水线报告披露生效快照 source/version/sha256',
          cap.get('source', '').startswith('https://jlcpcb.com/')
          and cap.get('sha256') == snapshot_info(SNAP)['sha256']
          and cap.get('integrity') == 'sha256_verified')
    from readers import read
    ir = read(PIC)
    check('V15-10 快照启用前后 M 维评分逐字段一致（评分数值不变）',
          vars(score_manufacturing(ir, default_profile()))
          == vars(score_manufacturing(ir, DEFAULT_PROFILE))
          and out['final']['sub']['S']['score'] == 0.0)


def test_d30_full_matrix_and_co_design():
    m = solver.ipc2152_full_matrix(1.0, rise_c=10.0)
    check('V15-11 完整 8 组：1oz/2oz × 外层/内层 × 1-2L/4L+',
          len(m) == 8
          and set(m) == {
              f'{g}_{oz}oz_{pos}'
              for g in ('1-2L', '4L+')
              for oz in (1, 2)
              for pos in ('outer', 'inner')}
          and all(v['assumed'] for v in m.values()))
    check('V15-12 8 组矩阵单调性：2oz>1oz、外层>内层、1-2L>4L+ 内层',
          m['1-2L_2oz_outer']['current_a'] > m['1-2L_1oz_outer']['current_a']
          and m['1-2L_1oz_inner']['current_a'] < m['1-2L_1oz_outer']['current_a']
          and m['4L+_1oz_inner']['current_a'] < m['1-2L_1oz_inner']['current_a']
          and m['4L+_2oz_inner']['current_a'] < m['4L+_2oz_outer']['current_a'])
    # 载流 2A / 4L+ / 内层 / 1oz 反解线宽与正向矩阵互校
    w = solver.required_width_ipc2152(2.0, layers=4, copper_um=35.0,
                                      outer=False)
    check('V15-13 反解线宽与 8 组矩阵正向载流一致',
          solver.ipc2152_full_matrix(w)['4L+_1oz_inner']['current_a'] >= 1.99)
    # 载流与阻抗联立：以 2 层 1oz、0.2mm 介质、2A 为例，载流线宽远大于 50Ω 线宽
    co = solver.solve_stackup_constraints(
        2.0, 2, 35.0, 10.0, 0.2, 4.4, 0.2,
        target_z0=50.0, target_zdiff=100.0)
    check('V15-14 载流-阻抗联立给出可行域/冲突诊断且标 assumed',
          co['assumed'] and co['min_width_current_mm'] > 0
          and co['width_for_impedance_mm']['z0_ohm'] > 0
          and co['suggested_width_mm'] >= co['min_width_current_mm']
          and isinstance(co['feasible'], bool)
          and (co['feasible'] or co['conflict']))
    co_ok = solver.solve_stackup_constraints(
        0.3, 2, 35.0, 10.0, 0.2, 4.4, 0.2, target_z0=50.0)
    check('V15-15 单目标约束下联立可行；双目标冲突时如实报诊断',
          co_ok['feasible'] and not co_ok['conflict']
          and (not co['feasible']) and bool(co['conflict']))

    ir = BoardIR(components=[Component('R1', '10K')])
    sa = StackupImpedanceExpert().analyze(ir, {'copper_um': 70.0, 'current_a': 2.0})
    mf = sa.metrics['stackup_manufacturability']
    check('V15-16 专家层输出 8 组矩阵/联立校核/原文极限/快照哈希',
          len(sa.metrics['ipc2152_full_matrix']) == 8
          and 'stackup_co_design' in sa.metrics
          and mf['profile'] == 'JLCPCB_FR4_2oz_1-2L'
          and mf['page_exact_key'] == '2oz_1-2L'
          and mf['page_exact_limit']['min_trace_width_mm'] == 0.16
          and mf['snapshot_sha256'] == snapshot_info(SNAP)['sha256'])
    ir4 = BoardIR(components=[Component('R1', '10K')],
                  stackup=Stackup(layers=4, copper_weight='2oz'))
    sa4 = StackupImpedanceExpert().analyze(ir4, {'copper_um': 70.0})
    check('V15-17 4 层 2oz 校核选 2oz_4L+ 原文极限 0.15/0.15',
          sa4.metrics['stackup_manufacturability']['profile']
          == 'JLCPCB_FR4_2oz_4L+'
          and sa4.metrics['stackup_manufacturability']['page_exact_limit'][
              'min_trace_width_mm'] == 0.15)


def main():
    for fn in (test_snapshot_integrity, test_report_discloses_snapshot,
               test_d30_full_matrix_and_co_design):
        fn()
    bad = [n for n, ok in _RESULTS if not ok]
    print(f'\nv1.5 005 套件：{len(_RESULTS) - len(bad)}/{len(_RESULTS)} 通过')
    if bad:
        print('失败:', bad)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
