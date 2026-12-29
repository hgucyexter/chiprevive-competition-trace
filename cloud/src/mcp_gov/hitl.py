"""人在回路（HITL）审批统一契约。

M2（MCP 写工具门控）与 M3（多 Agent 写节点）共用同一契约：
    hitl(subject) -> bool
subject 为 repair.Change 或受控工具调用描述；返回 True 放行、False 拒绝。
写操作默认必须经此审批，不得绕过。所有实现可直接作为回调 callable 使用。
"""
from abc import ABC, abstractmethod
from typing import Callable, Any


class HITL(ABC):
    """HITL 审批抽象。"""

    @abstractmethod
    def approve(self, subject: Any) -> bool:
        """返回是否批准该 subject。"""

    def __call__(self, subject: Any) -> bool:
        return self.approve(subject)


class CallbackHITL(HITL):
    """适配任意 ``subject -> bool`` 的回调函数（如 RepairEngine(hitl=...)）。"""

    def __init__(self, callback: Callable[[Any], bool]):
        if not callable(callback):
            raise TypeError("CallbackHITL 需要一个可调用对象")
        self._cb = callback

    def approve(self, subject: Any) -> bool:
        return bool(self._cb(subject))


class AutoDenyHITL(HITL):
    """安全默认：无人审批时一律拒绝（防止云端误写）。"""

    def approve(self, subject: Any) -> bool:
        return False


class AutoApproveHITL(HITL):
    """显式自动放行（仅限离线测试/受控环境，命名即风险提示）。"""

    def approve(self, subject: Any) -> bool:
        return True


def as_hitl(hitl) -> HITL:
    """把 None/回调/HITL 实例归一为 HITL；None 取安全默认 AutoDeny。"""
    if hitl is None:
        return AutoDenyHITL()
    if isinstance(hitl, HITL):
        return hitl
    if callable(hitl):
        return CallbackHITL(hitl)
    raise TypeError(f"无法识别的 HITL 对象: {hitl!r}")
