"""工艺能力库：板厂规则（纯数据）+ 几何特征构建 + M 维真实评分。

公共 API：
  ProcessProfile / DEFAULT_PROFILE / available_profiles
  ManufacturingFeaturesBuilder
  score_manufacturing
"""
from .rules import (ProcessProfile, DEFAULT_PROFILE, SOURCE_URL,
                   DATA_VERSION, available_profiles)
from .features import ManufacturingFeaturesBuilder
from .m_score import score_manufacturing

__all__ = [
    "ProcessProfile", "DEFAULT_PROFILE", "SOURCE_URL", "DATA_VERSION",
    "available_profiles", "ManufacturingFeaturesBuilder",
    "score_manufacturing",
]
