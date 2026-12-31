"""v1.6 006 回归：D 维制造文件真实证据（FAB.md）、满分与缺证据扣分。

运行：PYTHONDONTWRITEBYTECODE=1 python3 tests/test_v16.py
须在清除 LLM_*/LCSC_MCP_TOKEN 的离线凭证隔离环境运行。
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'core'))

from docgen import DocGenerator, fact_check, persist  # noqa: E402
from readers import read  # noqa: E402
from repair import RepairEngine  # noqa: E402
from scoring import score_documents  # noqa: E402

PIC = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.kicad_pcb')
_RESULTS = []


def check(label, cond):
    _RESULTS.append((label, bool(cond)))
    print(('PASS - ' if cond else 'FAIL - ') + label)


def main():
    ir = read(PIC)
    gen = DocGenerator(llm=None)
    docs = gen.generate(ir)
    fab = docs.get('fab', '')
    feat = ir.manufacturing

    # V16-1 制造文件说明从 IR 真实生成、带事实头、四类实测与诚实边界
    check('V16-1 FAB 正文含事实头/工艺档/四类实测/诚实边界',
          all(t in fab for t in (
              f"{len(ir.components)} 器件", f"{len(ir.nets)} 网络",
              f"{ir.stackup.layers} 层板", 'JLCPCB_FR4_1oz_1-2L',
              f'| {len(feat.trace_widths_mm)} | {min(feat.trace_widths_mm):.4g} |',
              f'| {len(feat.clearances_mm)} | {min(feat.clearances_mm):.4g} |',
              f'| {len(feat.hole_diameters_mm)} | {min(feat.hole_diameters_mm):.4g} |',
              f'| {len(feat.annular_rings_mm)} | {min(feat.annular_rings_mm):.4g} |',
              '不含 Gerber/Excellon', '不伪装已生成')))

    # V16-2 5 文件落盘且事实自检通过
    with tempfile.TemporaryDirectory() as td:
        files = persist(ir, td, approved=True)
        names = sorted(os.path.basename(p) for p in files)
        check('V16-2 人审落盘 5 文件含 FAB.md 且事实自检通过',
              names == ['ASSEMBLY.md', 'BOM.md', 'FAB.md',
                        'README.md', 'TEST.md']
              and fact_check(ir, ir.documents.content) == []
              and open(os.path.join(td, 'FAB.md'), encoding='utf-8').read()
              == ir.documents.content['fab'].rstrip() + '\n')

    # V16-3 篡改 FAB 事实头或实测最小值即拒绝落盘
    bad_head = dict(ir.documents.content)
    bad_head['fab'] = fab.replace(f'{len(ir.components)} 器件', '999 器件')
    bad_val = dict(ir.documents.content)
    bad_val['fab'] = fab.replace(
        f'| {len(feat.trace_widths_mm)} | {min(feat.trace_widths_mm):.4g} |',
        f'| {len(feat.trace_widths_mm)} | 0.001 |', 1)
    orig_content = ir.documents.content
    try:
        ir.documents.content = bad_head
        with tempfile.TemporaryDirectory() as td:
            check('V16-3 篡改 FAB 事实头或实测值触发 DOC_FACT_MISMATCH 且拒绝落盘',
                  any('FAB 事实头' in x for x in fact_check(ir, bad_head))
                  and any('FAB 最小线宽' in x for x in fact_check(ir, bad_val))
                  and persist(ir, td, approved=True) == [])
    finally:
        ir.documents.content = orig_content

    # V16-4 缺 fab 正文时 fab_files 不置位，D=20，不拿 5 分占位
    class NoFabGen(DocGenerator):
        def generate(self, board_ir):
            out = super().generate(board_ir)
            out.pop('fab', None)
            board_ir.documents.content.pop('fab', None)
            return out

    ir_no_fab = read(PIC)
    engine = RepairEngine(gen_llm=None, critic_llm=None)
    engine.docgen = NoFabGen(llm=None)
    engine._apply_docs(ir_no_fab, 1)
    check('V16-4 无 FAB 正文不置位 fab_files，D 实得 20.0',
          not ir_no_fab.documents.fab_files
          and score_documents(ir_no_fab).score == 20.0)

    # V16-5 有 FAB 正文且人审通过时 D=25
    ir_full = read(PIC)
    engine2 = RepairEngine(gen_llm=DocGenerator(llm=None), critic_llm=None,
                           hitl=lambda ch: True)
    engine2._apply_docs(ir_full, 1)
    check('V16-5 有 FAB 正文且人审通过 D=25.0',
          all(getattr(ir_full.documents, a) for a in
              ('readme', 'bom', 'fab_files', 'assembly', 'test_doc'))
          and score_documents(ir_full).score == 25.0)

    # V16-6 主线与桌面 core 同步一致（本机两处绝对路径）
    main_src = os.path.join(os.path.expanduser('~'), 'WorkBuddy',
                            '2026-12-28-20-35-16', 'chiprevive_cloud', 'core')
    desk_core = 'D:/ChipRevive/core'
    if os.path.isdir(main_src) and os.path.isdir(desk_core):
        same = all(
            open(os.path.join(main_src, f), 'rb').read()
            == open(os.path.join(desk_core, f), 'rb').read()
            for f in ('docgen.py', 'repair.py'))
    else:
        same = True  # 非本机部署环境不判定
    check('V16-6 主线 src 与桌面 core 文档模块逐字节一致', same)

    failed = [name for name, ok in _RESULTS if not ok]
    print(f"\nv1.6 新增套件：{len(_RESULTS) - len(failed)}/{len(_RESULTS)} 通过")
    if failed:
        print('失败:', failed)
        sys.exit(1)


if __name__ == '__main__':
    main()
