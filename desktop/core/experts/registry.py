"""专家注册表与 DAG 调度顺序。

专家按 stage 归入许愿开发流水线：
  design -> simulate -> layout -> review -> transform
Planner 据此顺序调度；专家可单个取用，也可整链运行。
"""
from typing import List, Dict

# 许愿 DAG 的阶段顺序
STAGE_ORDER = ["design", "simulate", "layout", "review", "transform"]

_REGISTRY: Dict[str, object] = {}


def register(expert) -> object:
    """@register 可作用于类（自动实例化）或现成实例。

    作用于类时返回原类以保留类名绑定，注册表内存其实例。
    """
    if isinstance(expert, type):
        instance = expert()
        _REGISTRY[instance.name] = instance
        return expert
    _REGISTRY[expert.name] = expert
    return expert


def get(name: str):
    return _REGISTRY[name]


def names() -> List[str]:
    return list(_REGISTRY.keys())


def by_stage(stage: str) -> List[object]:
    return [e for e in _REGISTRY.values() if e.stage == stage]


def ordered() -> List[object]:
    """按 DAG 阶段、再按注册顺序返回全部专家。"""
    out = []
    for stage in STAGE_ORDER:
        out.extend(by_stage(stage))
    # 兜底：归入未列出 stage 的专家
    staged = {e.name for e in out}
    out.extend(e for e in _REGISTRY.values() if e.name not in staged)
    return out


def build_registry():
    """导入各专家模块，触发 @register。幂等。"""
    from . import review_experts      # noqa: F401
    from . import board_experts       # noqa: F401
    from . import transform_experts   # noqa: F401
    return ordered()
