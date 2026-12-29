"""文档逆向补全引擎。

从 Board IR 的结构化数据（器件/网络/层叠）反推生成工程文档草稿：
README、BOM 说明、装配步骤、测试说明。所有输出标注"草稿，待人审"。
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

        return {
            'status': '草稿，待人审',
            'readme': readme,
            'bom_note': _bom_table(ir),
            'assembly': assembly,
            'test_note': test,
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
