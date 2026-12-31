"""真实回滚：IR 快照与恢复（修复 C2 空操作回滚）。

每轮变更前对 BoardIR 做 deep copy 快照；当 after < before 时用 restore
把目标 IR 的内部状态真实恢复到快照，而不是只置标记、空 pass。
纯内存操作、确定性、零 LLM。
"""
import copy
from typing import Any

from board_ir import BoardIR


def snapshot_ir(ir: BoardIR) -> BoardIR:
    """深拷贝当前 IR 作为可回滚快照。"""
    return copy.deepcopy(ir)


def restore_ir(ir: BoardIR, snapshot: BoardIR) -> BoardIR:
    """把 ir 的全部状态真实恢复为 snapshot（就地恢复，返回同一 ir）。"""
    restored = copy.deepcopy(snapshot)
    ir.__dict__.update(restored.__dict__)
    return ir


class RollbackController:
    """封装快照-判定-恢复，trace 可记录是否真实回滚。"""

    def __init__(self):
        self._snapshot: Any = None

    def capture(self, ir: BoardIR) -> BoardIR:
        self._snapshot = snapshot_ir(ir)
        return self._snapshot

    def should_rollback(self, before: float, after: float) -> bool:
        return after < before

    def rollback(self, ir: BoardIR) -> bool:
        if self._snapshot is None:
            raise RuntimeError("回滚前未捕获快照")
        restore_ir(ir, self._snapshot)
        return True
