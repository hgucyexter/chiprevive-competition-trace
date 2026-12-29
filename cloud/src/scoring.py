"""可复刻性评估引擎（RI）。

纯计算、不接 LLM，保证结果可复现；每个扣分点都返回可追溯明细。
供应链 S 需注入实时数据（来自立创 MCP），未注入时该维度标记为待补。
"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional

from board_ir import BoardIR


@dataclass
class SubScore:
    name: str
    score: float
    weight: float
    details: List[str] = field(default_factory=list)


@dataclass
class RIResult:
    ri: float
    grade: str
    sub: Dict[str, SubScore]

    def to_dict(self) -> dict:
        return {
            'ri': self.ri,
            'grade': self.grade,
            'sub': {k: {'score': v.score, 'weight': v.weight,
                        'details': v.details}
                    for k, v in self.sub.items()},
        }


# ---------- D 文档完整度（0–25）----------
DOC_ITEMS = [
    ('readme', 'README/工程说明', 5),
    ('bom', 'BOM 清单', 6),
    ('fab_files', '制造文件', 5),
    ('assembly', '装配说明', 4),
    ('test_doc', '测试/验收说明', 3),
]


def score_documents(ir: BoardIR) -> SubScore:
    s, details = 0, []
    for key, label, pts in DOC_ITEMS:
        if getattr(ir.documents, key):
            s += pts
        else:
            details.append(f'缺 {label}（-{pts}）')
    return SubScore('D', s, 25, details)


# ---------- S 供应链可获得率（0–35）----------
def score_supply(ir: BoardIR,
                 supply: Optional[Dict[str, str]] = None) -> SubScore:
    """supply: {器件标识(lcsc 或 ref): 'instock' | 'alt' | 'eol'}"""
    if supply is None:
        return SubScore('S', 0, 35, ['供应链数据待接入立创 MCP'])

    total = len(ir.components)
    if total == 0:
        return SubScore('S', 0, 35, ['工程无器件'])

    n_instock = sum(1 for c in ir.components
                    if supply.get(c.lcsc or c.ref) == 'instock')
    n_alt = sum(1 for c in ir.components
                if supply.get(c.lcsc or c.ref) == 'alt')
    n_eol = sum(1 for c in ir.components
                if supply.get(c.lcsc or c.ref) == 'eol')

    s = 35 * (n_instock + 0.6 * n_alt) / total
    details = [f'现货 {n_instock} | 可替代 {n_alt} | 停产无替代 {n_eol}']
    if n_eol:
        details.append(f'{n_eol} 个器件停产无替代，构成硬阻断')
    return SubScore('S', round(s, 1), 35, details)


# ---------- C 复杂度门槛（0–15，越低越简单）----------
def score_complexity(ir: BoardIR) -> SubScore:
    n = len(ir.components)
    penalty, details = 0, []

    # 器件数量门槛
    if n > 200:
        penalty += 5; details.append('器件数 >200（+5 门槛）')
    elif n > 80:
        penalty += 3; details.append('器件数 >80（+3 门槛）')

    # 层叠门槛
    if ir.stackup.layers >= 4:
        penalty += 4; details.append(f'{ir.stackup.layers} 层板（+4 门槛）')
    elif ir.stackup.layers == 3:
        penalty += 2; details.append('3 层板（+2 门槛）')

    # 贴装门槛（贴片对新手门槛高于通孔）
    n_smt = sum(1 for c in ir.components if c.mount == 'smt')
    if n_smt and n_smt / max(n, 1) > 0.7:
        penalty += 3; details.append('以贴片为主（+3 门槛）')

    return SubScore('C', round(max(15 - penalty, 0), 1), 15,
                    details or ['复杂度门槛低'])


# ---------- M 可制造性（0–25，真实工艺规则，M5 已实化）----------
def score_manufacturing(ir: BoardIR, profile=None) -> SubScore:
    """真实 M 分：延迟接入工艺能力库，按几何特征对照板厂规则扣分。

    无任何几何特征时由工艺库显式判 0 并注明无法评估，杜绝满分占位。
    profile 可注入本机实际板厂能力，缺省用工艺库 DEFAULT_PROFILE。
    """
    from process_capability import score_manufacturing as _score_m
    return _score_m(ir, profile)


def _grade(ri: float) -> str:
    if ri >= 80:
        return '可直接复刻'
    if ri >= 50:
        return '需补全/替代'
    return '暂不可复刻'


def evaluate(ir: BoardIR,
             supply: Optional[Dict[str, str]] = None) -> RIResult:
    sub = {
        'D': score_documents(ir),
        'S': score_supply(ir, supply),
        'M': score_manufacturing(ir),
        'C': score_complexity(ir),
    }
    ri = round(sum(v.score for v in sub.values()), 1)
    return RIResult(ri=ri, grade=_grade(ri), sub=sub)
