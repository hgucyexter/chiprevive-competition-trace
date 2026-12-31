"""可制造性几何特征构建器（确定性、零 LLM）。

reader 在解析原始工程时用本构建器逐图元登记真实线宽/孔径/环宽/间距，
最终 build() 出 L1 ManufacturingFeatures。只做收集与排序，不做工艺判定，
阈值比较统一在 m_score 完成，保证关注点分离、同输入同输出。
"""
from typing import List

from board_ir import ManufacturingFeatures


class ManufacturingFeaturesBuilder:
    def __init__(self):
        self._widths: List[float] = []
        self._holes: List[float] = []
        self._annular: List[float] = []
        self._clearances: List[float] = []

    def add_trace_width(self, width_mm: float) -> None:
        if width_mm and width_mm > 0:
            self._widths.append(round(float(width_mm), 6))

    def add_hole(self, diameter_mm: float) -> None:
        if diameter_mm and diameter_mm > 0:
            self._holes.append(round(float(diameter_mm), 6))

    def add_annular_ring(self, ring_mm: float) -> None:
        if ring_mm and ring_mm > 0:
            self._annular.append(round(float(ring_mm), 6))

    def add_clearance(self, clearance_mm: float) -> None:
        if clearance_mm and clearance_mm > 0:
            self._clearances.append(round(float(clearance_mm), 6))

    @staticmethod
    def annular_from_pad(pad_size_mm: float, hole_diameter_mm: float) -> float:
        """由焊盘/过孔外径与钻孔直径算单边环宽：(size - hole)/2。"""
        return round((pad_size_mm - hole_diameter_mm) / 2.0, 6)

    def build(self) -> ManufacturingFeatures:
        return ManufacturingFeatures(
            trace_widths_mm=sorted(self._widths),
            hole_diameters_mm=sorted(self._holes),
            annular_rings_mm=sorted(self._annular),
            clearances_mm=sorted(self._clearances),
        )
