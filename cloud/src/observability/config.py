"""集中工程默认假设（M6 参数化）。

把此前散落在 solver/experts/board_experts 中的隐式默认（1 oz/35µm 铜厚、
2 A 电流、0.5 mm 走线、外壳 gap/wall/inset 等）集中为不可变配置，
经 context 注入；默认值与历史行为完全一致，保证同输入同输出。
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class EngineeringDefaults:
    # 铜厚 / 电气
    copper_um: float = 35.0            # 1 oz ≈ 35 µm
    default_current_a: float = 2.0
    default_trace_width_mm: float = 0.5
    temp_rise_c: float = 10.0
    # 叠层 / 介质
    dielectric: float = 4.4
    dielectric_height_mm: float = 0.2
    # 板壳机械
    enclosure_gap_mm: float = 1.5      # 板与壳单边间隙
    enclosure_wall_mm: float = 1.5     # 建议壁厚
    enclosure_inset_mm: float = 3.5    # 安装孔内缩
    enclosure_hole_threshold_mm: float = 120.0  # 长边超此用 6 孔，否则 4 孔


DEFAULTS = EngineeringDefaults()


def resolve(context: dict = None, key: str = None, default=None):
    """从 context 取值，缺失回退 default（不改变默认行为）。"""
    context = context or {}
    if key in context and context[key] is not None:
        return context[key]
    return default
