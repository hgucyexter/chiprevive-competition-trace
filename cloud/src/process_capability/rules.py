"""板厂工艺能力规则（纯数据、确定性、零 LLM、零第三方依赖）。

阈值取自公开板厂 DfM 能力页（1 oz FR4 标准工艺），每条规则带 source/version，
可追溯、可复跑；签名变更须同步 ARCHITECTURE 与本文件版本号。

数据来源（2026-12-28 实测可访问，HTTP 200）：
  JLCPCB Capabilities — https://jlcpcb.com/capabilities/
该页 1 oz FR4 关键口径：
  - Min. track width and spacing (1 oz, 1-/2-layer): 0.10 / 0.10 mm (4 / 4 mil)
  - Min. mechanical drill diameter (2+ layer): 0.10 mm 为加价极限；常规机械钻孔 0.20 mm
  - PTH annular ring (2-layer, 1 oz): 推荐 ≥0.25 mm，绝对最小 0.18 mm
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class ProcessProfile:
    """一套板厂工艺能力阈值（单位 mm）。"""
    name: str
    min_trace_width_mm: float
    min_trace_spacing_mm: float
    min_drill_diameter_mm: float
    min_annular_ring_mm: float
    source: str
    version: str


SOURCE_URL = "https://jlcpcb.com/capabilities/"
DATA_VERSION = "2026-12-28"

# 常规（经济、不加价）1 oz FR4 工艺：用绝对最小口径作为硬门槛，
# 其中机械钻孔取常规可加工的 0.20 mm（0.10 mm 属加价极限，不作为默认门槛）。
JLCPCB_STANDARD_1OZ = ProcessProfile(
    name="JLCPCB_FR4_1oz_standard",
    min_trace_width_mm=0.10,
    min_trace_spacing_mm=0.10,
    min_drill_diameter_mm=0.20,
    min_annular_ring_mm=0.18,
    source=SOURCE_URL,
    version=DATA_VERSION,
)

# 默认 profile（云端评估统一使用，可经构造参数替换为本机实际板厂能力）。
DEFAULT_PROFILE = JLCPCB_STANDARD_1OZ


def available_profiles():
    """返回全部内置工艺 profile（确定性顺序）。"""
    return (JLCPCB_STANDARD_1OZ,)
