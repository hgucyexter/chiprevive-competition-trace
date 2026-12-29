"""统一中间表示 Board IR。

所有 reader（KiCad / .eprj3 / ...）都把原始工程归一为 BoardIR，
下游评估、补全、提质模块只依赖本结构，不关心原始格式。
"""
from dataclasses import dataclass, field, asdict
from typing import Dict, List


@dataclass
class Pad:
    num: str
    x: float
    y: float
    net: str = ""


@dataclass
class Component:
    ref: str
    value: str = ""
    footprint: str = ""          # 库封装路径，如 Capacitor_SMD:C_0603
    lcsc: str = ""               # 立创商城编号
    mpn: str = ""                # 显式厂商料号（可选）
    mount: str = "unknown"       # smt | tht | unknown
    x: float = 0.0
    y: float = 0.0
    min_width_mm: float = 0.0    # 该器件相关网络实测最小线宽（D4）
    pads: List[Pad] = field(default_factory=list)


@dataclass
class Net:
    name: str
    members: List[str] = field(default_factory=list)   # 形如 "U1.3"
    min_width_mm: float = 0.0    # 该网络实测最小线宽（D4/D17）


@dataclass
class Stackup:
    layers: int = 0
    copper_weight: str = ""


@dataclass
class Documents:
    readme: bool = False
    bom: bool = False
    assembly: bool = False
    fab_files: bool = False
    test_doc: bool = False
    # 文档正文（D2）：键为 readme/bom/assembly/test_note，值为真实生成正文
    content: Dict[str, str] = field(default_factory=dict)


@dataclass
class BoardOutline:
    width_mm: float = 0.0
    height_mm: float = 0.0


@dataclass
class ProjectInfo:
    name: str = ""
    format: str = ""             # kicad | eprj3
    version: str = ""


@dataclass
class ManufacturingFeatures:
    """可制造性几何特征（reader 从原始工程提取，单位 mm）。

    承载 reader 真实读到的逐特征值列表；available=False 表示该工程未提取到
    任何 DfM 几何，M 维不得据此给满分。最小值与计数为派生属性，字段名是
    L1 契约的一部分。
    """
    trace_widths_mm: List[float] = field(default_factory=list)
    hole_diameters_mm: List[float] = field(default_factory=list)
    annular_rings_mm: List[float] = field(default_factory=list)
    clearances_mm: List[float] = field(default_factory=list)
    # 设计规则声明值（D15）：仅作约束是否设置的辅助证据，不与实测间距混算
    design_rule_clearances_mm: List[float] = field(default_factory=list)

    @property
    def available(self) -> bool:
        return bool(self.trace_widths_mm or self.hole_diameters_mm
                    or self.annular_rings_mm or self.clearances_mm)

    @property
    def has_clearance(self) -> bool:
        return bool(self.clearances_mm)

    @property
    def min_trace_width_mm(self) -> float:
        return min(self.trace_widths_mm) if self.trace_widths_mm else 0.0

    @property
    def min_hole_diameter_mm(self) -> float:
        return min(self.hole_diameters_mm) if self.hole_diameters_mm else 0.0

    @property
    def min_annular_ring_mm(self) -> float:
        return min(self.annular_rings_mm) if self.annular_rings_mm else 0.0

    @property
    def min_clearance_mm(self) -> float:
        return min(self.clearances_mm) if self.clearances_mm else 0.0

    @property
    def n_traces(self) -> int:
        return len(self.trace_widths_mm)

    @property
    def n_holes(self) -> int:
        return len(self.hole_diameters_mm)

    @property
    def n_annular(self) -> int:
        return len(self.annular_rings_mm)


@dataclass
class BoardIR:
    project: ProjectInfo = field(default_factory=ProjectInfo)
    components: List[Component] = field(default_factory=list)
    nets: List[Net] = field(default_factory=list)
    stackup: Stackup = field(default_factory=Stackup)
    documents: Documents = field(default_factory=Documents)
    board: BoardOutline = field(default_factory=BoardOutline)
    manufacturing: ManufacturingFeatures = field(
        default_factory=ManufacturingFeatures)

    def to_dict(self) -> dict:
        return asdict(self)
