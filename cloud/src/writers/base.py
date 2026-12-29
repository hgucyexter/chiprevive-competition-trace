"""回写器抽象（Writer 契约）。

两套实现：
  - DryRunWriter（云端默认）：只记录、不落盘，保证不臆造改板；
  - 真实回写器（本地，后续模块）：经 lceda-pro CLI / 扩展 API 把变更写回工程。
所有回写器实现同一接口，便于 RepairEngine 依赖注入、按环境切换。
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class WriteResult:
    """一次/一批回写的结果。

    :ivar ok: 是否成功（dry run 恒为 True，仅表示"已登记"）。
    :ivar target: 目标工程路径。
    :ivar operations: 人类可读的操作描述（确定性、可追溯）。
    :ivar dry_run: 是否为只登记不落盘。
    :ivar error: 失败原因；成功为空。
    """

    ok: bool
    target: str = ""
    operations: List[str] = field(default_factory=list)
    dry_run: bool = True
    error: str = ""


class BoardWriter(ABC):
    """回写器统一接口。"""

    #: 实现名，用于日志/诊断
    name = "board_writer"

    @abstractmethod
    def apply(self, change):
        """应用单条变更（与 repair.Change 协作）。

        实现须返回该 change（就地标记 dry_run/approved 等），
        不得在云端环境里真实改动工程文件。
        """

    @abstractmethod
    def write_project(self, ir, target: Optional[str] = None) -> WriteResult:
        """把整个 BoardIR 物化到 target；不支持整工程物化的实现须显式报错。"""
