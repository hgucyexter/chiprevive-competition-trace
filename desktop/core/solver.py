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


# ---------- D30 扩展（004-3）：IPC-2152 多层板/2oz 矩阵 + 叠层差分联动 ----------
# 一阶经验修正系数（非场求解、非板厂认证值，均标注 assumed）：
#   内层散热弱于外层；4+ 层板内层热阻进一步上升。
_INNER_FACTOR = 0.80
_MULTILAYER_INNER_FACTOR = 0.90


def ipc2152_matrix_factor(layers: int, outer: bool) -> float:
    """按层数与内/外层返回 IPC-2152 一阶散热修正系数（全部标注 assumed）。"""
    if outer:
        return 1.0
    return _INNER_FACTOR * (_MULTILAYER_INNER_FACTOR if layers >= 4 else 1.0)


def ipc2152_capacity_matrix(width_mm: float, layers: int = 2,
                            rise_c: float = 10.0,
                            copper_um: float = 35.0) -> dict:
    """IPC-2152 多层板 / 1oz-2oz 载流矩阵（一阶一阶估算，非板厂认证）。

    返回 1oz/2oz × 外层/内层 × 1-2L/4L+ 组合的载流（A）与修正来源，
    系数显式披露，便于与 IPC-2221 互校。
    """
    out = {}
    for oz, cu in ((1, 35.0), (2, 70.0)):
        base = ipc2152_capacity(width_mm, cu, rise_c)
        for outer in (True, False):
            factor = ipc2152_matrix_factor(layers, outer)
            key = f'{oz}oz_{"outer" if outer else "inner"}'
            out[key] = {
                'layers': layers,
                'copper_oz': oz,
                'copper_um': cu,
                'outer': outer,
                'current_a': round(base * factor, 3),
                'base_a': round(base, 3),
                'thermal_factor': round(factor, 3),
                'model': 'IPC-2152 查表插值 × 一阶层叠/铜厚散热系数（assumed）',
            }
    return out


def required_width_ipc2152(current_a: float, layers: int = 2,
                           rise_c: float = 10.0,
                           copper_um: float = 35.0,
                           outer: bool = True) -> float:
    """由 IPC-2152 查表反解满足电流/温升所需最小线宽（mm，单调二分）。"""
    lo, hi = 0.01, 20.0
    factor = ipc2152_matrix_factor(layers, outer)
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if ipc2152_capacity(mid, copper_um, rise_c) * factor < current_a:
            lo = mid
        else:
            hi = mid
    return round(hi, 4)


def stackup_impedance(width_mm: float, gap_mm: float, layers: int,
                      dielectric_height_mm: float, dielectric: float = 4.4,
                      copper_um: float = 35.0,
                      mode: str = 'auto') -> dict:
    """叠层联动单端/差分阻抗（一阶闭式，显式标注 assumed）。

    mode='auto'：2 层取微带线，4+ 层取对称带状线；可显式指定
    'microstrip' / 'stripline'。返回模型、假设与阻抗值。
    """
    use = mode
    if use == 'auto':
        use = 'microstrip' if layers <= 2 else 'stripline'
    if use not in ('microstrip', 'stripline'):
        raise ValueError('mode 必须为 auto/microstrip/stripline')
    if use == 'microstrip':
        z0 = microstrip_impedance(width_mm, dielectric_height_mm,
                                  dielectric, copper_um)
        zdiff = differential_impedance(width_mm, gap_mm,
                                       dielectric_height_mm, dielectric,
                                       copper_um)
    else:
        z0 = stripline_impedance(width_mm, dielectric_height_mm,
                                 dielectric, copper_um)
        # 带状线边缘耦合：耦合强于微带（系数 0.72），仍为一阶估算
        zdiff = 2 * z0 * (1 - 0.72 * math.exp(
            -2.9 * gap_mm / max(dielectric_height_mm, 1e-6)))
    return {
        'mode': use, 'layers': layers,
        'width_mm': width_mm, 'gap_mm': gap_mm,
        'dielectric_height_mm': dielectric_height_mm,
        'copper_um': copper_um,
        'z0_ohm': round(z0, 2), 'zdiff_ohm': round(zdiff, 2),
        'assumed': True,
        'model': '一阶闭式（微带/带状线）+ 叠层数联动，需场求解或板厂阻抗条确认',
    }


def ipc2152_full_matrix(width_mm: float, rise_c: float = 10.0) -> dict:
    """完整 8 组 IPC-2152 载流矩阵：1oz/2oz × 外层/内层 × 1-2L/4L+。

    与 ipc2152_capacity_matrix 同系数口径，同时给出 1-2L 与 4L+ 两档层数，
    便于层数/铜厚选型横向比较；全部标注 assumed。
    """
    out = {}
    for group, layers in (('1-2L', 2), ('4L+', 4)):
        for oz, cu in ((1, 35.0), (2, 70.0)):
            base = ipc2152_capacity(width_mm, cu, rise_c)
            for outer in (True, False):
                factor = ipc2152_matrix_factor(layers, outer)
                key = f'{group}_{oz}oz_{"outer" if outer else "inner"}'
                out[key] = {
                    'layers_group': group, 'layers': layers,
                    'copper_oz': oz, 'copper_um': cu, 'outer': outer,
                    'current_a': round(base * factor, 3),
                    'base_a': round(base, 3),
                    'thermal_factor': round(factor, 3),
                    'assumed': True,
                    'model': 'IPC-2152 查表插值 × 一阶层叠/铜厚散热系数（assumed）',
                }
    return out


def _width_for_impedance(target_ohm: float, gap_mm: float, layers: int,
                         height_mm: float, dielectric: float,
                         copper_um: float, key: str = 'z0_ohm') -> float:
    """单调二分反解达到目标单端/差分阻抗所需线宽（mm）。"""
    lo, hi = 0.005, 20.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        val = stackup_impedance(mid, gap_mm, layers, height_mm,
                                dielectric, copper_um)[key]
        if val > target_ohm:
            lo = mid
        else:
            hi = mid
    return round(hi, 4)


def solve_stackup_constraints(current_a: float, layers: int,
                              copper_um: float, rise_c: float,
                              dielectric_height_mm: float,
                              dielectric: float = 4.4,
                              gap_mm: float = 0.2,
                              target_z0: float = None,
                              target_zdiff: float = None,
                              outer: bool = True) -> dict:
    """载流反解线宽与叠层单端/差分阻抗联动校核（一阶闭式，全标 assumed）。

    返回：载流最小线宽、阻抗目标线宽、共同可行线宽与冲突说明；
    若载流要求更宽导致阻抗偏低（或反之），明确给出不可同时满足的诊断，
    不臆造"二者都达标"的结论。
    """
    w_cur = required_width_ipc2152(current_a, layers, rise_c,
                                   copper_um, outer)
    w_imp = {}
    for key, target in (('z0_ohm', target_z0), ('zdiff_ohm', target_zdiff)):
        if target is not None and target > 0:
            w_imp[key] = _width_for_impedance(
                float(target), gap_mm, layers, dielectric_height_mm,
                dielectric, copper_um, key)
    at_current = stackup_impedance(w_cur, gap_mm, layers,
                                   dielectric_height_mm, dielectric, copper_um)
    if w_imp:
        w_need = max([w_cur] + list(w_imp.values()))
        at_need = stackup_impedance(w_need, gap_mm, layers,
                                    dielectric_height_mm, dielectric, copper_um)
        cap_at_need = ipc2152_capacity(w_need, copper_um, rise_c) * (
            ipc2152_matrix_factor(layers, outer))
        target_match = True
        for key, target in (('z0_ohm', target_z0), ('zdiff_ohm', target_zdiff)):
            if target is not None and abs(at_need[key] - float(target)) > 0.5:
                target_match = False
        feasible = (cap_at_need >= current_a - 1e-3 and target_match)
        conflict = '' if feasible else (
            f'载流最小线宽 {w_cur:g}mm 与阻抗目标线宽 '
            f'{", ".join(f"{k}={v:g}mm" for k, v in w_imp.items())} 冲突：'
            f'按 {w_need:g}mm 时载流 {cap_at_need:.3f}A / '
            f'Z0={at_need["z0_ohm"]:g}Ω / Zdiff={at_need["zdiff_ohm"]:g}Ω，'
            '需调叠层介质厚度、线距或目标阻抗')
    else:
        w_need, at_need, cap_at_need, feasible, conflict = (
            w_cur, at_current, current_a, True, '')
    return {
        'assumed': True,
        'layers': layers, 'copper_um': copper_um, 'rise_c': rise_c,
        'current_a': current_a,
        'min_width_current_mm': w_cur,
        'width_for_impedance_mm': w_imp,
        'suggested_width_mm': w_need,
        'capacity_at_suggested_a': round(cap_at_need, 3),
        'z0_at_current_ohm': at_current['z0_ohm'],
        'zdiff_at_current_ohm': at_current['zdiff_ohm'],
        'z0_at_suggested_ohm': at_need['z0_ohm'],
        'zdiff_at_suggested_ohm': at_need['zdiff_ohm'],
        'feasible': feasible,
        'conflict': conflict,
        'model': 'IPC-2152 反解线宽 + 一阶微带/带状线阻抗联立（assumed，需场求解确认）',
    }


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
