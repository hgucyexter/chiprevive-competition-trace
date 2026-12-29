"""一阶电气求解器（纯 Python，闭式估算，非场求解）。

包含：
  - IPC-2221 走线载流与温升（外层/内层）
  - 微带线特征阻抗
所有结果为工程一阶估算，用于给修复方案提供可计算依据，不替代精确仿真。
"""
import math

OZ_UM = 35.0          # 1 oz 铜厚约 35 µm
UM_PER_MIL = 25.4     # 1 mil = 25.4 µm


def oz_to_um(oz: float) -> float:
    return oz * OZ_UM


def um_to_mil(um: float) -> float:
    return um / UM_PER_MIL


def mm_to_mil(mm: float) -> float:
    return mm * 1000.0 / UM_PER_MIL


def cross_section_mil2(width_mm: float, copper_um: float) -> float:
    """走线横截面积（mil²）= 线宽 × 铜厚。"""
    return mm_to_mil(width_mm) * um_to_mil(copper_um)


def current_capacity(width_mm: float, copper_um: float,
                     rise_c: float = 10.0, outer: bool = True) -> float:
    """IPC-2221 允许载流（A）。

    I = k * dT^0.44 * A^0.725
      外层 k=0.048，内层 k=0.024
    """
    k = 0.048 if outer else 0.024
    area = cross_section_mil2(width_mm, copper_um)
    return k * rise_c ** 0.44 * area ** 0.725


def temperature_rise(current_a: float, width_mm: float,
                      copper_um: float, outer: bool = True) -> float:
    """给定电流/线宽/铜厚，反算温升（℃）。"""
    k = 0.048 if outer else 0.024
    area = cross_section_mil2(width_mm, copper_um)
    return (current_a / (k * area ** 0.725)) ** (1 / 0.44)


def required_width(current_a: float, copper_um: float,
                    rise_c: float = 10.0, outer: bool = True) -> float:
    """满足给定电流与温升所需的最小线宽（mm）。"""
    k = 0.048 if outer else 0.024
    copper_mil = um_to_mil(copper_um)
    # 由 I = k*dT^0.44*(w_mil*cu_mil)^0.725 反解 w_mil
    area_mil2 = (current_a / (k * rise_c ** 0.44)) ** (1 / 0.725)
    w_mil = area_mil2 / copper_mil
    return w_mil * UM_PER_MIL / 1000.0


def microstrip_impedance(width_mm: float, height_mm: float,
                         dielectric: float, thickness_um: float = 35.0) -> float:
    """表面微带线特征阻抗（Ω）。

    Z0 = 87 / sqrt(er+1.41) * ln(5.98h / (0.8w + t))
    """
    w = mm_to_mil(width_mm)
    h = mm_to_mil(height_mm)
    t = um_to_mil(thickness_um)
    return 87 / math.sqrt(dielectric + 1.41) * math.log(5.98 * h / (0.8 * w + t))


if __name__ == '__main__':
    print('1oz 铜厚:', oz_to_um(1), 'µm =', round(um_to_mil(oz_to_um(1)), 2), 'mil')
    print()
    print('1mm 走线(1oz, 温升10℃, 外层) 载流 =',
          round(current_capacity(1.0, 35, 10), 2), 'A')
    print('2A 电流走 0.5mm 线(1oz) 温升 =',
          round(temperature_rise(2.0, 0.5, 35), 1), '℃')
    print('承载 2A(1oz, 温升10℃) 需线宽 =',
          round(required_width(2.0, 35, 10), 3), 'mm')
    print('微带线 0.25mm/介质0.1mm/FR4 阻抗 =',
          round(microstrip_impedance(0.25, 0.1, 4.4), 1), 'Ω')
