"""芯活 ChipRevive 自检（标准库，无需 pytest）。

覆盖赛事要求的 ≥3 个可运行测试案例：
  T1 真实工程解析正确性
  T2 文档缺失 -> 逆向补全 -> 真实提分
  T3 供应链分档（全现货 / 含停产）
  T4 电气求解器数值
  T5 .eprj3 真实解析与不支持格式降级
运行：python3 run_tests.py
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'core'))

from readers import read                          # noqa: E402
from readers import eprj3_reader                  # noqa: E402
from scoring import evaluate                      # noqa: E402
from repair import RepairEngine                   # noqa: E402
from experts import build_registry, run_wishful, get   # noqa: E402
import solver                                     # noqa: E402
from board_ir import (BoardIR, ProjectInfo, Component,        # noqa: E402
                      Stackup, Documents)

SAMPLE = os.path.join(ROOT, 'data', 'samples',
                      'pic_programmer.kicad_pcb')

_results = []


def check(name, cond, detail=''):
    _results.append((name, bool(cond), detail))
    print(('PASS' if cond else 'FAIL'), '-', name, detail)


def _synthetic_ir(n=10):
    ir = BoardIR(project=ProjectInfo(name='syn', format='kicad'),
                 stackup=Stackup(layers=2), documents=Documents())
    for i in range(n):
        ir.components.append(Component(ref=f'U{i}', value='X',
                                       lcsc=f'C{i}', mount='smt'))
    return ir


def t1_parse():
    ir = read(SAMPLE)
    check('T1 真实工程解析（63器件/111网络）',
          len(ir.components) == 63 and len(ir.nets) == 111)


def t2_doc_refinement():
    ir = read(SAMPLE)
    start = evaluate(ir).ri
    res = RepairEngine().refine(ir)
    gain = res.final_ri - res.start_ri
    check('T2 文档补全提分（>0 且 D 满分25，D3口径）',
          gain > 0 and ir.documents.readme and res.final_ri == 63,
          f'{start}->{res.final_ri}')


def t3_supply_grade():
    ir = _synthetic_ir(10)
    full = {f'C{i}': 'instock' for i in range(10)}
    r_full = evaluate(ir, supply=full)
    check('T3a 全现货 S=35', abs(r_full.sub['S'].score - 35) < 0.1)

    ir2 = _synthetic_ir(10)
    half = {f'C{i}': ('eol' if i < 5 else 'instock') for i in range(10)}
    r_half = evaluate(ir2, supply=half)
    check('T3b 半数停产拉低 S 分', r_half.sub['S'].score < 20,
          f"S={r_half.sub['S'].score}")


def t4_solver():
    cap = solver.current_capacity(1.0, 35, 10)
    w = solver.required_width(2.0, 35, 10)
    z = solver.microstrip_impedance(0.25, 0.1, 4.4)
    check('T4 求解器数值合理',
          2 < cap < 3 and 0.5 < w < 1.0 and 20 < z < 60,
          f'载流{cap:.2f}A 需线宽{w:.2f}mm 阻抗{z:.1f}Ω')


def t5_eprj3_parse():
    # .eprj3 已为真实解析器：用官方校验器验证过的夹具，核对关键计数
    fixture = os.path.join(ROOT, 'tests', 'fixtures',
                           'demo_sensor.eprj3')
    ir = eprj3_reader.read(fixture)
    check('T5a .eprj3 真实解析（3器件/3网络/6焊盘/2铜层）',
          len(ir.components) == 3 and len(ir.nets) == 3 and
          sum(len(c.pads) for c in ir.components) == 6 and
          ir.stackup.layers == 2 and
          abs(ir.board.width_mm - 10.16) < 1e-6)

    # 真正不支持的格式仍明确报错，不静默成功
    try:
        read(os.path.join(tempfile.gettempdir(), 'whatever.xyz'))
        ok = False
    except ValueError:
        ok = True
    check('T5b 不支持格式明确报错', ok)


def t6_expert_registry():
    from experts import names
    build_registry()
    check('T6a 13 个专家全部注册', len(names()) == 13, str(names()))
    ir = read(SAMPLE)
    s = run_wishful(ir)
    check('T6b 许愿整链运行',
          s['expert_count'] == 13 and len(s['results']) == 13)


def t7_expert_logic():
    ir = read(SAMPLE)

    safety = get('safety').analyze(ir)
    check('T7a 安全专家去耦配比', safety.metrics['cap_per_ic'] > 1,
          f"cap/ic={safety.metrics['cap_per_ic']}")

    enc = get('enclosure').analyze(ir)
    check('T7b 板壳专家给外壳与安装孔',
          enc.metrics['mounting_holes'] >= 4 and
          enc.metrics['board_size_mm'][0] > 0)

    supply = {c.lcsc or c.ref: 'eol'
              for c in ir.components[:5]}
    rec = get('reconfigure').analyze(ir, {'supply': supply})
    check('T7c 重构专家生成工程提案',
          len(rec.metrics['risky_components']) == 5 and
          len(rec.proposals) >= 5)

    ng = get('narrowgen').analyze(
        ir, {'narrow_type': 'foc_drive', 'specs': {}})
    check('T7d 窄域 FOC 模板',
          ng.metrics['narrow_type'] == 'foc_drive' and
          len(ng.metrics['block_list']) == 6)

    ds = get('datasheet').analyze(ir)
    check('T7e 建库无输入时明确占位', ds.status == 'placeholder')


if __name__ == '__main__':
    for t in (t1_parse, t2_doc_refinement, t3_supply_grade,
              t4_solver, t5_eprj3_parse, t6_expert_registry,
              t7_expert_logic):
        t()
    passed = sum(1 for _, ok, _ in _results if ok)
    print('\n========== %d/%d 通过 ==========' % (passed, len(_results)))
    sys.exit(0 if passed == len(_results) else 1)
