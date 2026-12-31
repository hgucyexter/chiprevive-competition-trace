"""可制造性 M 维真实评分（纯函数、确定性、零 LLM）。

用工艺能力 profile 对 reader 提取的逐特征几何做违规计数，按四类规则
（线宽/间距/孔径/环宽）分配 25 分；无任何几何特征时显式判 0 并注明
无法评估，杜绝满分占位。每个扣分点都返回可追溯明细。
"""
from typing import List, Optional

from board_ir import BoardIR
from scoring import SubScore

from .rules import ProcessProfile, default_profile

# 四类规则的分值（合计 25）
POINTS = {
    'trace_width': 7.0,
    'clearance': 7.0,
    'drill': 6.0,
    'annular_ring': 5.0,
}


def _earned(points: float, values: List[float], threshold: float,
            label: str, details: List[str]) -> float:
    """对一类特征按违规比例计分，返回该类实得分（0..points）。"""
    if not values:
        return -1.0  # 该类无图元：不参与计分
    violations = [round(v, 4) for v in values if v < threshold]
    if violations:
        ratio = len(violations) / len(values)
        details.append(
            f'{label}：{len(violations)}/{len(values)} 处低于门槛 '
            f'{threshold:g}mm（如 {violations[0]:g}mm，'
            f'-{round(points * ratio, 1)}）')
        return round(points * (1 - ratio), 1)
    details.append(
        f'{label}：{len(values)} 处全部满足门槛 {threshold:g}mm')
    return points


def score_manufacturing(ir: BoardIR,
                        profile: Optional[ProcessProfile] = None) -> SubScore:
    """真实 M 分（0–25）。profile 缺省用 DEFAULT_PROFILE。"""
    profile = profile or default_profile()
    feat = ir.manufacturing

    if not feat.available:
        return SubScore('M', 0.0, 25, [
            '未提取到可制造性几何特征，M 维无法评估：'
            '需 reader 输出线宽/孔径/环宽/间距几何（不得给满分占位）'])

    details: List[str] = []
    categories = [
        ('trace_width', POINTS['trace_width'],
         feat.trace_widths_mm, profile.min_trace_width_mm, '最小线宽'),
        ('clearance', POINTS['clearance'],
         feat.clearances_mm, profile.min_trace_spacing_mm, '最小间距'),
        ('drill', POINTS['drill'],
         feat.hole_diameters_mm, profile.min_drill_diameter_mm, '钻孔孔径'),
        ('annular_ring', POINTS['annular_ring'],
         feat.annular_rings_mm, profile.min_annular_ring_mm, 'PTH 环宽'),
    ]

    earned_total = 0.0
    points_total = 0.0
    for _key, pts, values, threshold, label in categories:
        earned = _earned(pts, values, threshold, label, details)
        if earned < 0:
            details.append(f'{label}：未评估（无该类图元），记 0 分')
            continue
        earned_total += earned
        points_total += pts

    # D13：固定分母 25，缺失类别记 0 并披露覆盖率，杜绝"缺类归一化"白拿满分
    score = round(earned_total, 1)
    coverage = round(points_total / 25.0, 2)
    details.insert(0, f'工艺 profile：{profile.name}（{profile.version}）')
    details.insert(1, f'coverage={coverage}（已评类别分值和 {points_total:g}/25）')
    return SubScore('M', score, 25, details)
