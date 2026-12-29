"""专家共享辅助：器件分类、电压提取、网络连通查询。"""
import re
from typing import List


def ref_prefix(ref: str) -> str:
    m = re.match(r"^([A-Za-z]+)", ref or "")
    return m.group(1).upper() if m else ""


def is_ic(ref: str) -> bool:
    return ref_prefix(ref) in ("U", "IC")


def is_capacitor(ref: str) -> bool:
    return ref_prefix(ref) == "C"


def is_resistor(ref: str) -> bool:
    return ref_prefix(ref) == "R"


def is_inductor(ref: str) -> bool:
    return ref_prefix(ref) in ("L", "FB")


def is_diode(ref: str) -> bool:
    return ref_prefix(ref) in ("D", "LED")


def is_crystal(ref: str) -> bool:
    return ref_prefix(ref) == "Y"


def is_connector(ref: str) -> bool:
    return ref_prefix(ref) in ("J", "P", "CN", "H")


def is_mosfet(ref: str, footprint: str = "") -> bool:
    return ref_prefix(ref) == "Q" or "MOS" in (footprint or "").upper()


_POWER_KEYS = ("VCC", "VDD", "VSS", "GND", "VBAT", "VBUS", "VIN",
               "VOUT", "VSYS", "AVDD", "DVDD", "3V3", "5V", "12V",
               "24V", "1V8", "1V2", "PVDD", "HV", "AGND", "DGND")


def is_power_net(name: str) -> bool:
    up = (name or "").upper()
    return any(k in up for k in _POWER_KEYS)


def is_ground_net(name: str) -> bool:
    up = (name or "").upper()
    return "GND" in up or up in ("0",)


def extract_voltage(text: str) -> float:
    """从 '3V3'/'5V'/'VCC_3.3'/'12V' 提取电压（V），无法识别返回 0。"""
    s = (text or "").upper().replace("VCC", "V").replace("VDD", "V")
    # 3V3 这种写法
    m = re.search(r"(\d+)V(\d)", s)
    if m:
        return float(f"{m.group(1)}.{m.group(2)}")
    m = re.search(r"(\d+(?:\.\d+)?)\s*V", s)
    if m:
        return float(m.group(1))
    m = re.search(r"V[_-]?(\d+(?:\.\d+)?)", s)
    if m:
        return float(m.group(1))
    return 0.0


def nets_of_component(ir, ref: str) -> List[str]:
    """器件各引脚所在网络（去重，保持顺序）。"""
    out = []
    for net in ir.nets:
        for member in net.members:
            if member.split(".")[0] == ref and net.name not in out:
                out.append(net.name)
    return out


def components_on_net(ir, netname: str) -> List[str]:
    for net in ir.nets:
        if net.name == netname:
            refs = []
            for m in net.members:
                r = m.split(".")[0]
                if r not in refs:
                    refs.append(r)
            return refs
    return []


def estimate_board_size(ir):
    """reader 未给板框时，用所有焊盘坐标包围盒估算板尺寸（mm）。

    返回 (width, height)；无坐标数据返回 (0, 0)。
    """
    xs, ys = [], []
    for c in ir.components:
        if c.x or c.y:
            xs.append(c.x); ys.append(c.y)
        for p in c.pads:
            xs.append(p.x); ys.append(p.y)
    if not xs:
        return 0.0, 0.0
    w = max(xs) - min(xs)
    h = max(ys) - min(ys)
    return round(max(w, 0) + 2.0, 2), round(max(h, 0) + 2.0, 2)


def board_area_mm2(ir) -> float:
    if ir.board.width_mm and ir.board.height_mm:
        return ir.board.width_mm * ir.board.height_mm
    w, h = estimate_board_size(ir)
    return w * h
