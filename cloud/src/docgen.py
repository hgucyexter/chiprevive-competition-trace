"""文档逆向补全引擎（D2：真实正文落盘 + 事实自检）。

从 Board IR 的结构化数据（器件/网络/层叠）反推生成工程文档草稿：
README、BOM 说明、装配步骤、测试说明。真实 LLM 正文写入
ir.documents.content，经事实自检后方可置位与落盘；落盘必经人审（D25）。
即使在无 LLM 的回退模式，也用规则从 IR 提取真实事实，产出可用内容。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm_client import get_llm


def _facts(ir) -> dict:
    comps = ir.components
    ics = [c for c in comps if c.ref.startswith(('U', 'IC'))]
    caps = [c for c in comps if c.ref.startswith('C')]
    return {
        'name': ir.project.name,
        'format': ir.project.format,
        'version': ir.project.version,
        'total': len(comps),
        'layers': ir.stackup.layers,
        'n_smt': sum(1 for c in comps if c.mount == 'smt'),
        'n_tht': sum(1 for c in comps if c.mount == 'tht'),
        'ics': [f'{c.ref}({c.value})' for c in ics],
        'caps': [f'{c.ref}({c.value})' for c in caps],
        'nets': len(ir.nets),
    }


def _bom_table(ir) -> str:
    lines = ['| 位号 | 器件值 | 封装 | 贴装 | 立创编号 |',
             '|---|---|---|---|---|']
    for c in ir.components:
        lines.append(f'| {c.ref} | {c.value} | {c.footprint} | '
                     f'{c.mount} | {c.lcsc} |')
    return '\n'.join(lines)


def _fact_header(f) -> str:
    """确定性事实头：保证正文中的器件/网络/层数与 IR 严格一致。"""
    return (f"> 工程事实核对：{f['name']} · {f['total']} 器件 · "
            f"{f['nets']} 网络 · {f['layers']} 层板 · "
            f"格式 {f['format'] or '未声明'}\n\n")


def fact_check(ir, content: dict) -> list:
    """文档事实自检：返回问题清单，空列表表示通过。"""
    issues = []
    expected = {'readme': _facts(ir)}
    for key, text in content.items():
        if not isinstance(text, str) or not text.strip():
            issues.append(f'{key} 正文为空')
    readme = content.get('readme', '')
    f = expected['readme']
    for token in (f"{f['total']} 器件", f"{f['nets']} 网络",
                  f"{f['layers']} 层板"):
        if token not in readme:
            issues.append(f'README 事实头缺少「{token}」')
    bom = content.get('bom', '')
    rows = [ln for ln in bom.splitlines()
            if ln.startswith('| ') and not ln.startswith('| 位号')
            and not ln.startswith('|---')]
    if len(rows) != len(ir.components):
        issues.append(f'BOM 行数 {len(rows)} != 器件数 {len(ir.components)}')
    return issues


def persist(ir, out_dir: str, approved: bool = False) -> list:
    """把 ir.documents.content 落盘为 4 个文件；未获人审批准不落盘。"""
    if not approved:
        return []
    content = getattr(ir.documents, 'content', {}) or {}
    issues = fact_check(ir, content)
    if issues:
        return []
    os.makedirs(out_dir, exist_ok=True)
    files = {'readme': 'README.md', 'bom': 'BOM.md',
             'assembly': 'ASSEMBLY.md', 'test_note': 'TEST.md'}
    written = []
    for key, fname in files.items():
        if key in content:
            p = os.path.join(out_dir, fname)
            with open(p, 'w', encoding='utf-8') as fp:
                fp.write(content[key].rstrip() + '\n')
            written.append(p)
    return written


class DocGenerator:
    def __init__(self, llm=None):
        self.llm = llm or get_llm()
        # 能力标记替代类名字符串耦合（C4）
        self.is_fallback = getattr(self.llm, 'is_fallback', False)

    def _ask(self, system: str, user: str) -> str:
        return self.llm.chat([
            {'role': 'system', 'content': system},
            {'role': 'user', 'content': user},
        ], temperature=0.3)

    def generate(self, ir) -> dict:
        f = _facts(ir)
        fact_text = (
            f"工程名:{f['name']} 格式:{f['format']} 版本:{f['version']}\n"
            f"器件总数:{f['total']}（贴片{f['n_smt']}/通孔{f['n_tht']}）"
            f"铜层:{f['layers']} 网络数:{f['nets']}\n"
            f"IC:{', '.join(f['ics']) or '无'}\n"
            f"电容:{', '.join(f['caps']) or '无'}\n"
        )

        if self.is_fallback:
            readme = self._fallback_readme(f)
            assembly = self._fallback_assembly(f)
            test = self._fallback_test(f)
        else:
            readme = self._ask(
                '你是硬件工程文档专家，依据给定结构化事实写中文 README，'
                '不臆造事实，分项目简介/组成/使用说明。',
                fact_text)
            assembly = self._ask(
                '依据事实写中文装配步骤草稿，按步骤编号，外行可执行。',
                fact_text)
            test = self._ask(
                '依据事实写中文测试与验收说明草稿，列检查项。', fact_text)

        content = {
            'readme': _fact_header(f) + readme,
            'bom': _fact_header(f) + _bom_table(ir),
            'assembly': _fact_header(f) + assembly,
            'test_note': _fact_header(f) + test,
        }
        # D2：真实正文写入 IR，供事实自检、评分与落盘共用
        ir.documents.content = content
        return {
            'status': '草稿，待人审',
            'readme': content['readme'],
            'bom_note': content['bom'],
            'assembly': content['assembly'],
            'test_note': content['test_note'],
        }

    @staticmethod
    def _fallback_readme(f):
        return (
            '# ' + f['name'] + '（草稿·规则回退）\n\n'
            f"本工程共 {f['total']} 个器件（贴片 {f['n_smt']} / "
            f"通孔 {f['n_tht']}），{f['layers']} 层板，{f['nets']} 个网络。\n\n"
            f"主要 IC：{', '.join(f['ics']) or '无'}\n\n"
            '配置 LLM 后将生成完整自然语言说明。'
        )

    @staticmethod
    def _fallback_assembly(f):
        return (
            '## 装配步骤（草稿）\n'
            '1. 核对 BOM 与来料\n'
            '2. 先焊接低矮/贴片器件，再焊接通孔器件\n'
            f"3. 共 {f['total']} 个器件，按位号逐位核对\n"
            '4. 焊接后目检连锡、虚焊'
        )

    @staticmethod
    def _fallback_test(f):
        return (
            '## 测试说明（草稿）\n'
            '1. 上电前测电源对地电阻，确认无短路\n'
            '2. 限流上电，测各电源电压\n'
            '3. 按功能逐项验收'
        )
