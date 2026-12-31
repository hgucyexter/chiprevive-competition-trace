"""工具治理：allowlist、读写分类、写工具默认禁用、HITL 放行。

写工具默认禁用，必须同时满足：
  1. 显式 enable_write(name) 开启；
  2. 调用时 HITL 审批通过（subject 为受控工具调用描述）。
读工具默认放行；未在 allowlist/已知分类中的工具默认拒绝（显式报错，
不做静默兜底）。
"""
from dataclasses import dataclass
from typing import Any, List, Optional, Set

from .hitl import HITL, as_hitl

READ, WRITE = 'read', 'write'


class GovernanceError(RuntimeError):
    pass


@dataclass
class ToolCallSubject:
    """受控工具调用（作为 HITL 审批 subject）。"""
    name: str
    arguments: dict
    kind: str


class ToolGovernance:
    def __init__(self, read_tools: Optional[List[str]] = None,
                 write_tools: Optional[List[str]] = None,
                 enabled_write_tools: Optional[Set[str]] = None,
                 hitl: Optional[Any] = None):
        self._read_tools = set(read_tools or [])
        self._write_tools = set(write_tools or [])
        # 写工具默认禁用：enabled 集合初始为空（即使列出了 write_tools）
        self._enabled_write = set(enabled_write_tools or [])
        self.hitl = as_hitl(hitl)

    def register(self, name: str, kind: str) -> None:
        if kind == READ:
            self._read_tools.add(name)
        elif kind == WRITE:
            self._write_tools.add(name)
        else:
            raise GovernanceError(f"工具分类必须是 read/write：{kind}")

    def classify(self, name: str) -> Optional[str]:
        if name in self._read_tools:
            return READ
        if name in self._write_tools:
            return WRITE
        return None

    def enable_write(self, name: str) -> None:
        if name not in self._write_tools:
            raise GovernanceError(
                f'不能启用未知/非写工具：{name}（须先 register 为 write）')
        self._enabled_write.add(name)

    def is_write_enabled(self, name: str) -> bool:
        return name in self._enabled_write

    def permit(self, name: str, arguments: dict) -> ToolCallSubject:
        """裁决一次调用：返回 subject 或抛 GovernanceError。"""
        kind = self.classify(name)
        if kind is None:
            raise GovernanceError(f'工具 {name} 不在治理 allowlist，拒绝调用')
        subject = ToolCallSubject(name=name, arguments=arguments, kind=kind)
        if kind == READ:
            return subject
        # 写工具：默认禁用 + HITL 强制审批
        if not self.is_write_enabled(name):
            raise GovernanceError(
                f'写工具 {name} 默认禁用：须先 enable_write 并经 HITL 审批')
        if not self.hitl.approve(subject):
            raise GovernanceError(
                f'写工具 {name} 未获 HITL 批准，拒绝执行')
        return subject
