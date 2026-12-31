"""回写器包：统一接口 + DryRun/真实回写实现。

云端默认 DryRunWriter（只登记不落盘）；真实回写器 RealCLIWriter 仅在本机
经环境守卫开启后使用，须继承 BoardWriter 并保持方法签名不变。
"""
import os

from .base import BoardWriter, WriteResult
from .dry_run import DryRunWriter
from .real_writer import (RealCLIWriter, ExtensionTransport, CLITransport,
                          RealWriteError, ALLOW_REAL_WRITE_ENV)

__all__ = ["BoardWriter", "WriteResult", "DryRunWriter", "RealCLIWriter",
           "ExtensionTransport", "CLITransport", "RealWriteError",
           "ALLOW_REAL_WRITE_ENV", "get_default_writer", "select_writer"]


def get_default_writer(target: str = "") -> BoardWriter:
    """云端默认回写器（DryRun）。"""
    return DryRunWriter(target=target)


def select_writer(target: str = "", runner=None,
                  env_guard: bool = True) -> BoardWriter:
    """按环境选择回写器。

    仅当 CHIPREVIVE_ALLOW_REAL_WRITE=1（本机显式开启）且提供执行 runner
    时返回 RealCLIWriter；其余情况一律返回 DryRunWriter，保证云端永不真实
    落盘。真实 writer 缺 runner 时会在首次执行显式报错。
    """
    if os.environ.get(ALLOW_REAL_WRITE_ENV) == "1":
        transport = CLITransport(target, runner=runner)
        return RealCLIWriter(transport, target=target, env_guard=env_guard)
    return DryRunWriter(target=target)
