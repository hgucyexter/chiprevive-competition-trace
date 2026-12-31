"""DryRun 回写器：只登记电路类变更，不真正改板。

云端环境无本地编辑器/CLI，真实回写会损坏工程，故默认使用本实现。
它保留全部待办，供本地真实回写器（后续模块）接手。
"""
from typing import Optional

from .base import BoardWriter, WriteResult


class DryRunWriter(BoardWriter):
    name = "dry_run_writer"

    def __init__(self, target: str = ""):
        self.target = target
        self.operations = []

    def apply(self, change):
        change.dry_run = True
        self.operations.append(
            f"[{getattr(change, 'dimension', '')}] "
            f"{getattr(change, 'action', '')}")
        return change

    def write_project(self, ir, target: Optional[str] = None) -> WriteResult:
        # 不做整工程物化，只回报"将被写入"的规模，避免被误当成真实落盘。
        tgt = target or self.target
        return WriteResult(
            ok=True, target=tgt, dry_run=True,
            operations=[f"DRY RUN: 将物化 {len(ir.components)} 个器件、"
                        f"{len(ir.nets)} 个网络（未真实写盘）"],
        )
