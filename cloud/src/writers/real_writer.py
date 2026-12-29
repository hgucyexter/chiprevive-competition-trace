"""真实回写器（M1，本机 lceda-pro 扩展 API/CLI）。

云端只交付编排逻辑与离线测试：真实落盘须经本机登录态/CLI。设计要点：
  - ExtensionTransport 抽象扩展通道（submit + waitForPersistReady +
    waitForAllDocsConsistent），真实命令执行经注入的 runner，缺本机接线时
    显式报错，不伪装已实测；
  - RealCLIWriter 继承 BoardWriter，未批准（approved=False）不写，成功后
    dry_run=False；
  - 云端环境守卫：构造时要求环境变量 CHIPREVIVE_ALLOW_REAL_WRITE=1，
    否则拒绝实例化，保证云端代码路径永不触达真实落盘。
离线测试用仅存在于 tests 的录制型替身 transport 验证顺序/等待/拦截。
"""
import os
from abc import ABC, abstractmethod
from typing import Callable, List, Optional

from .base import BoardWriter, WriteResult

ALLOW_REAL_WRITE_ENV = "CHIPREVIVE_ALLOW_REAL_WRITE"


class RealWriteError(RuntimeError):
    pass


class ExtensionTransport(ABC):
    """lceda-pro 扩展/CLI 通道抽象。"""

    @abstractmethod
    def submit(self, operation: dict) -> dict:
        """提交单条操作，返回引擎回执（含 ok/序列号）。"""

    @abstractmethod
    def wait_for_persist_ready(self, timeout: float) -> bool:
        """对应官方 waitForPersistReady：超时返回 False。"""

    @abstractmethod
    def wait_for_all_docs_consistent(self, timeout: float) -> bool:
        """对应官方 waitForAllDocsConsistent：超时返回 False。"""


class CLITransport(ExtensionTransport):
    """构造确定性 CLI 命令并经注入 runner 执行（本机接线点）。

    runner 签名：runner(command: dict) -> dict。未注入 runner 时任何执行
    都抛 RealWriteError，明确提示本机未接线，而不是静默成功。
    """

    def __init__(self, target: str, runner: Optional[Callable] = None):
        self.target = target
        self._runner = runner
        self.commands: List[dict] = []

    def _run(self, command: dict) -> dict:
        self.commands.append(command)
        if self._runner is None:
            raise RealWriteError(
                "本机 CLI runner 未注入：lceda-pro 登录态/CLI 尚未接线，"
                "无法真实落盘（详见 docs/runbook.md）")
        return self._runner(command)

    def submit(self, operation: dict) -> dict:
        return self._run({'channel': 'extension', 'target': self.target,
                          'method': 'submit', 'operation': operation})

    def wait_for_persist_ready(self, timeout: float) -> bool:
        r = self._run({'channel': 'extension', 'target': self.target,
                       'method': 'waitForPersistReady', 'timeout': timeout})
        return bool(r.get('ready', False))

    def wait_for_all_docs_consistent(self, timeout: float) -> bool:
        r = self._run({'channel': 'extension', 'target': self.target,
                       'method': 'waitForAllDocsConsistent',
                       'timeout': timeout})
        return bool(r.get('consistent', False))


class RealCLIWriter(BoardWriter):
    """经扩展通道真实回写；未批准不写，含云端守卫与一致性等待。"""

    name = "real_cli_writer"

    def __init__(self, transport: ExtensionTransport, target: str = "",
                 persist_timeout: float = 30.0,
                 consistency_timeout: float = 60.0,
                 env_guard: bool = True):
        if env_guard and os.environ.get(ALLOW_REAL_WRITE_ENV) != "1":
            raise RealWriteError(
                "云端环境默认禁止真实回写：本机确认接线后设置 "
                f"{ALLOW_REAL_WRITE_ENV}=1 再实例化 RealCLIWriter")
        self.transport = transport
        self.target = target
        self.persist_timeout = persist_timeout
        self.consistency_timeout = consistency_timeout
        self.operations: List[str] = []
        # D21：写后语义校验（可注入 verifier）与失败补偿状态
        self.verifier = None
        self.last_good_operations: List[str] = []
        self.compensation = ""

    def apply(self, change):
        # D26：显式契约校验，缺 approved 字段给明确错误码而非静默拒绝
        if not hasattr(change, 'approved'):
            raise RealWriteError(
                "WRITE_CONTRACT_UNSUPPORTED：变更对象缺少 approved 字段，"
                "请使用 repair.Change 或带 approved/dimension 的 Proposal")
        if not change.approved:
            raise RealWriteError(
                f"变更未获批准，拒绝真实写入："
                f"{getattr(change, 'action', '')}")
        receipt = self.transport.submit({
            'dimension': getattr(change, 'dimension', ''),
            'action': getattr(change, 'action', ''),
            'basis': getattr(change, 'basis', '')})
        if not receipt.get('ok', False):
            raise RealWriteError(
                f"扩展通道回执失败：{receipt}")
        # D20：apply 成功语义 = 已提交 + 落盘就绪 + 文档一致
        if not self.transport.wait_for_persist_ready(self.persist_timeout):
            change.unconfirmed = '已提交未确认：waitForPersistReady 未就绪'
            raise RealWriteError(change.unconfirmed)
        if not self.transport.wait_for_all_docs_consistent(
                self.consistency_timeout):
            change.unconfirmed = '已提交未确认：waitForAllDocsConsistent 未一致'
            raise RealWriteError(change.unconfirmed)
        change.dry_run = False
        entry = (f"REAL WRITE: {getattr(change, 'dimension', '')} "
                 f"{getattr(change, 'action', '')}")
        self.operations.append(entry)
        self.last_good_operations = list(self.operations)
        return change

    def write_project(self, ir, target: Optional[str] = None,
                      verifier=None) -> WriteResult:
        tgt = target or self.target
        operations = []
        for comp in ir.components:
            op = {'ref': comp.ref, 'value': comp.value, 'lcsc': comp.lcsc}
            receipt = self.transport.submit(op)
            if not receipt.get('ok', False):
                return WriteResult(ok=False, target=tgt, dry_run=False,
                                   operations=self.operations,
                                   error=f"提交失败: {receipt}")
            operations.append(f"提交 {comp.ref}")

        if not self.transport.wait_for_persist_ready(self.persist_timeout):
            return WriteResult(ok=False, target=tgt, dry_run=False,
                               operations=self.operations,
                               error="waitForPersistReady 超时")
        if not self.transport.wait_for_all_docs_consistent(
                self.consistency_timeout):
            return WriteResult(ok=False, target=tgt, dry_run=False,
                               operations=self.operations,
                               error="waitForAllDocsConsistent 超时")

        # D21：写后不信任布尔字段，用同一 reader 重读做语义 diff
        check = verifier or self.verifier
        if check is not None:
            issues = check(ir, tgt)
            if issues:
                self.compensation = '语义不一致：保留 last-good 操作集，需人工介入'
                return WriteResult(ok=False, target=tgt, dry_run=False,
                                   operations=self.operations,
                                   error=f"语义不一致: {'; '.join(map(str, issues))}")
        self.operations.extend(operations)
        self.last_good_operations = list(self.operations)
        self.compensation = ''
        return WriteResult(ok=True, target=tgt, dry_run=False,
                           operations=self.operations)
