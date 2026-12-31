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


# ---------- D 文档完整度（0–25，D3 补足 2 分使上限回到 25）----------
DOC_ITEMS = [
    ('readme', 'README/工程说明', 6),
    ('bom', 'BOM 清单', 6),
    ('fab_files', '制造文件', 5),
    ('assembly', '装配说明', 5),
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


# ---------- S 供应链可获得率（0–35，D1 统一键契约）----------
def supply_by_ref(ir: BoardIR, supply: Optional[Dict[str, str]],
                  diagnostics=None) -> Dict[str, str]:
    """统一供应链访问器：生产者可写 ref 或 lcsc 键，消费者一律经本函数取状态。

    优先级：器件显式料号（lcsc / mpn）> ref；无料号且无匹配键记 unknown。
    重复的 lcsc 键与缺失 ref 显式记诊断，不静默覆盖。
    """
    if not supply:
        return {c.ref: 'unknown' for c in ir.components}
    seen_lcsc = {}
    for c in ir.components:
        code = getattr(c, 'lcsc', '')
        if code and diagnostics is not None:
            if code in seen_lcsc and seen_lcsc[code] != c.ref:
                diagnostics.record('LCSC_DUPLICATE_KEY',
                                   f'同一立创编号被多个器件引用: {code}',
                                   context=f'{seen_lcsc[code]}/{c.ref}')
            seen_lcsc[code] = c.ref
    out = {}
    for c in ir.components:
        if not c.ref and diagnostics is not None:
            diagnostics.record('SUPPLY_MISSING_REF',
                               '器件缺少位号，无法建立供应链映射',
                               context=c.lcsc or c.value)
        status = 'unknown'
        for key in (c.lcsc, c.mpn, c.ref):
            if key and key in supply:
                status = supply[key]
                break
        out[c.ref] = status
    return out


# 非采购件 footprint 前缀：安装孔、阻焊跳线、基准点、丝印标志由 PCB 工艺
# 直接形成，不属于 BOM 采购器件，不计入 S 维现货率分母（004-1 口径修正）。
NON_PROCUREMENT_FOOTPRINTS = (
    'MountingHole:', 'Jumper:SolderJumper', 'Fiducial:', 'Logo:',
)


def is_procurement_component(c) -> bool:
    """判断器件是否属于 BOM 采购件（非安装孔/焊盘跳线/基准点/丝印）。"""
    fp = str(getattr(c, 'footprint', '') or '')
    return not fp.startswith(NON_PROCUREMENT_FOOTPRINTS)


def procurement_components(ir: BoardIR) -> list:
    """返回参与 S 维评估的采购器件列表。"""
    return [c for c in ir.components if is_procurement_component(c)]


def supply_stats(ir: BoardIR, supply: Optional[Dict[str, str]],
                 diagnostics=None) -> dict:
    """按统一访问器统计 S 维三档 + unknown + 无料号数量。

    仅统计采购器件；map 仍保留全部位号以保持下游兼容，
    excluded 记录非采购件数量（透明披露，不静默丢弃）。
    """
    mapped = supply_by_ref(ir, supply, diagnostics)
    procs = procurement_components(ir)
    stats = {'instock': 0, 'alt': 0, 'eol': 0, 'unknown': 0,
             'no_partno': 0, 'total': len(procs),
             'excluded': len(ir.components) - len(procs), 'map': mapped}
    for c in procs:
        if not (c.lcsc or c.mpn):
            stats['no_partno'] += 1
        st = mapped.get(c.ref, 'unknown')
        stats[st if st in ('instock', 'alt', 'eol') else 'unknown'] += 1
    return stats


def score_supply(ir: BoardIR,
                 supply: Optional[Dict[str, str]] = None) -> SubScore:
    """supply: {器件标识(lcsc 或 ref): 'instock' | 'alt' | 'eol'}"""
    if supply is None:
        return SubScore('S', 0, 35, ['供应链数据待接入立创 MCP'])

    st = supply_stats(ir, supply)
    total = st['total']
    if total == 0:
        return SubScore('S', 0, 35, ['工程无 BOM 采购器件'])

    n_instock, n_alt, n_eol, n_unknown = (
        st['instock'], st['alt'], st['eol'], st['unknown'])
    s = 35 * (n_instock + 0.6 * n_alt) / total
    details = [f'现货 {n_instock} | 可替代 {n_alt} | 停产无替代 {n_eol} | '
               f'unknown {n_unknown} | BOM 采购件 {total}']
    if st['excluded']:
        details.append(f'排除非采购件 {st["excluded"]}（安装孔/焊盘跳线/基准点/丝印）')
    if st['no_partno']:
        details.append(f"无立创料号 {st['no_partno']}（仅作 ref 映射，不可凭器件值查料）")
        if st['no_partno'] == total and not (n_instock or n_alt or n_eol):
            details.append(f'{total} 采购器件无料号，S 不可评')
    if n_eol:
        details.append(f'{n_eol} 个器件停产无替代，构成硬阻断')
    return SubScore('S', round(s, 1), 35, details)


# ---------- C 复杂度门槛（0–15，越低越简单；D28 阈值可注入）----------
@dataclass
class ComplexityProfile:
    """复杂度门槛参数（默认档与历史结果逐字节一致）。"""
    name: str = 'default'
    n_high: int = 200
    n_mid: int = 80
    layers_high: int = 4
    layers_mid: int = 3
    smt_ratio: float = 0.7
    enable_density: bool = False
    density_vias_per_component: float = 2.0


DEFAULT_COMPLEXITY_PROFILE = ComplexityProfile()


def score_complexity(ir: BoardIR, profile: Optional[ComplexityProfile] = None) -> SubScore:
    profile = profile or DEFAULT_COMPLEXITY_PROFILE
    n = len(ir.components)
    penalty, details = 0, []

    # 器件数量门槛
    if n > profile.n_high:
        penalty += 5; details.append(f'器件数 >{profile.n_high}（+5 门槛）')
    elif n > profile.n_mid:
        penalty += 3; details.append(f'器件数 >{profile.n_mid}（+3 门槛）')

    # 层叠门槛
    if ir.stackup.layers >= profile.layers_high:
        penalty += 4; details.append(f'{ir.stackup.layers} 层板（+4 门槛）')
    elif ir.stackup.layers == profile.layers_mid:
        penalty += 2; details.append('3 层板（+2 门槛）')

    # 贴装门槛（贴片对新手门槛高于通孔）
    n_smt = sum(1 for c in ir.components if c.mount == 'smt')
    if n_smt and n_smt / max(n, 1) > profile.smt_ratio:
        penalty += 3; details.append('以贴片为主（+3 门槛）')

    # 可注入密度项（默认档关闭以保持旧结果逐字节一致）
    if profile.enable_density and n:
        vias = len(ir.manufacturing.hole_diameters_mm)
        density = vias / n
        if density > profile.density_vias_per_component:
            penalty += 2
            details.append(f'过孔密度 {density:.2f}/器件 >{profile.density_vias_per_component:g}（+2 门槛）')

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
             supply: Optional[Dict[str, str]] = None,
             complexity_profile: Optional[ComplexityProfile] = None) -> RIResult:
    sub = {
        'D': score_documents(ir),
        'S': score_supply(ir, supply),
        'M': score_manufacturing(ir),
        'C': score_complexity(ir, complexity_profile),
    }
    ri = round(sum(v.score for v in sub.values()), 1)
    return RIResult(ri=ri, grade=_grade(ri), sub=sub)
