"""可观测性与配置：诊断收集器 + 集中工程默认假设。

公共 API：
  Diagnostics / DiagnosticEvent
  EngineeringDefaults / DEFAULTS / resolve
"""
from .diagnostics import Diagnostics, DiagnosticEvent
from .config import EngineeringDefaults, DEFAULTS, resolve

__all__ = [
    "Diagnostics", "DiagnosticEvent",
    "EngineeringDefaults", "DEFAULTS", "resolve",
]
