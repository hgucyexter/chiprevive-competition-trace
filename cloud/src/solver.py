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


# ---------- D30：IPC-2152 查表校核 + 带状线/差分阻抗 ----------
# IPC-2152 外层 1oz FR4 温升 10℃ 经验曲线（宽度 mm -> 载流 A），线性插值。
_IPC2152_1OZ_10C = (
    (0.20, 0.60), (0.25, 0.70), (0.50, 1.20), (0.75, 1.70),
    (1.00, 2.40), (1.50, 3.20), (2.00, 4.00), (3.00, 5.40),
    (4.00, 6.60), (6.00, 9.00),
)


def ipc2152_capacity(width_mm: float, copper_um: float = 35.0,
                     rise_c: float = 10.0) -> float:
    """IPC-2152 一阶查表插值载流（A）；铜厚/温升按 sqrt 比例换算。"""
    pts = _IPC2152_1OZ_10C
    if width_mm <= pts[0][0]:
        base = pts[0][1] * (width_mm / pts[0][0])
    elif width_mm >= pts[-1][0]:
        base = pts[-1][1] * (width_mm / pts[-1][0]) ** 0.5
    else:
        base = pts[-1][1]
        for (w1, i1), (w2, i2) in zip(pts, pts[1:]):
            if w1 <= width_mm <= w2:
                base = i1 + (i2 - i1) * (width_mm - w1) / (w2 - w1)
                break
    copper_scale = (copper_um / 35.0) ** 0.5
    rise_scale = (rise_c / 10.0) ** 0.5
    return base * copper_scale * rise_scale


def capacity_range(width_mm: float, copper_um: float = 35.0,
                   rise_c: float = 10.0, outer: bool = True) -> dict:
    """IPC-2221 与 IPC-2152 并列互校，给出载流区间与偏差（仍标注一阶）。"""
    a = current_capacity(width_mm, copper_um, rise_c, outer)
    b = ipc2152_capacity(width_mm, copper_um, rise_c)
    lo, hi = min(a, b), max(a, b)
    return {
        'ipc2221_a': round(a, 3), 'ipc2152_a': round(b, 3),
        'low_a': round(lo, 3), 'high_a': round(hi, 3),
        'delta_pct': round(100.0 * abs(a - b) / max(a, b, 1e-9), 1),
        'model': '一阶双模型互校（IPC-2221 闭式 + IPC-2152 查表插值）',
    }


def stripline_impedance(width_mm: float, height_mm: float,
                        dielectric: float, thickness_um: float = 35.0) -> float:
    """对称带状线特征阻抗一阶闭式（Ω）。"""
    w = mm_to_mil(width_mm)
    h = mm_to_mil(height_mm)
    t = um_to_mil(thickness_um)
    return 60 / math.sqrt(dielectric) * math.log(
        4 * h / (0.67 * math.pi * (0.8 * w + t)))


def differential_impedance(width_mm: float, gap_mm: float, height_mm: float,
                           dielectric: float,
                           thickness_um: float = 35.0) -> float:
    """边缘耦合差分阻抗一阶估算（Ω）。"""
    z0 = microstrip_impedance(width_mm, height_mm, dielectric, thickness_um)
    return 2 * z0 * (1 - 0.48 * math.exp(-0.96 * gap_mm / max(height_mm, 1e-6)))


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
