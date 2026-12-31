"""M1 真实回写器离线测试（云端守卫/审批/一致性等待，零真实落盘）。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'core'))

from board_ir import BoardIR
from writers import (RealCLIWriter, CLITransport, ExtensionTransport,
                     RealWriteError, DryRunWriter, select_writer,
                     ALLOW_REAL_WRITE_ENV)
from repair import Change


class RecordingTransport(ExtensionTransport):
    """仅存在于 tests 的录制型替身：记录顺序并按脚本返回。"""

    def __init__(self, persist=True, consistent=True, submit_ok=True):
        self.log = []
        self._persist = persist
        self._consistent = consistent
        self._submit_ok = submit_ok

    def submit(self, operation):
        self.log.append(('submit', operation))
        return {'ok': self._submit_ok, 'seq': len(self.log)}

    def wait_for_persist_ready(self, timeout):
        self.log.append(('persist', timeout))
        return self._persist

    def wait_for_all_docs_consistent(self, timeout):
        self.log.append(('consistent', timeout))
        return self._consistent


def main():
    n = 0

    # 1) 云端守卫：未设环境变量拒绝实例化
    os.environ.pop(ALLOW_REAL_WRITE_ENV, None)
    try:
        RealCLIWriter(RecordingTransport(), env_guard=True); raise AssertionError
    except RealWriteError:
        pass
    n += 1; print("PASS - W1 云端守卫默认禁止真实回写")

    # 2) 本机开启后可实例化
    os.environ[ALLOW_REAL_WRITE_ENV] = '1'
    tr = RecordingTransport()
    w = RealCLIWriter(tr, target='proj')
    n += 1; print("PASS - W2 环境守卫开启后实例化")

    # 3) 未批准不写
    c = Change(1, 'S', 'a', 'b', 'r', approved=False)
    try:
        w.apply(c); raise AssertionError
    except RealWriteError:
        pass
    assert c.dry_run is False
    n += 1; print("PASS - W3 未批准变更拒绝写入")

    # 4) 批准后真实写：dry_run 置 False，进 transport
    c2 = Change(1, 'S', 'a', 'b', 'r', approved=True)
    out = w.apply(c2)
    assert out is c2 and c2.dry_run is False
    assert tr.log[0][0] == 'submit'
    n += 1; print("PASS - W4 批准后真实写入并置 dry_run=False")

    # 5) 通道回执失败 -> 报错
    bad = RealCLIWriter(RecordingTransport(submit_ok=False), target='p')
    try:
        bad.apply(Change(1, 'S', 'a', 'b', 'r', approved=True)); raise AssertionError
    except RealWriteError:
        pass
    n += 1; print("PASS - W5 通道回执失败显式报错")

    # 6) write_project 全流程：提交 + persist + consistent
    w6 = RealCLIWriter(RecordingTransport(), target='p')
    ir = BoardIR()
    res = w6.write_project(ir, target='p')
    assert res.ok is True and res.dry_run is False
    methods = [x[0] for x in w6.transport.log]
    assert 'persist' in methods and 'consistent' in methods
    n += 1; print("PASS - W6 write_project 含持久化与一致性等待")

    # 7) persist 超时 -> 失败结果
    w7 = RealCLIWriter(RecordingTransport(persist=False), target='p')
    r7 = w7.write_project(BoardIR(), target='p')
    assert r7.ok is False and 'PersistReady' in r7.error
    n += 1; print("PASS - W7 持久化未就绪返回失败")

    # 8) consistency 超时 -> 失败
    w8 = RealCLIWriter(RecordingTransport(consistent=False), target='p')
    r8 = w8.write_project(BoardIR(), target='p')
    assert r8.ok is False and 'Consistent' in r8.error
    n += 1; print("PASS - W8 一致性未满足返回失败")

    # 9) CLITransport 无 runner 显式报错（不伪装成功）
    ct = CLITransport('p')
    try:
        ct.submit({'x': 1}); raise AssertionError
    except RealWriteError:
        pass
    n += 1; print("PASS - W9 未接线 runner 显式报错")

    # 10) select_writer：未开启 -> DryRun；开启 -> Real
    os.environ.pop(ALLOW_REAL_WRITE_ENV, None)
    assert isinstance(select_writer(), DryRunWriter)
    os.environ[ALLOW_REAL_WRITE_ENV] = '1'
    assert isinstance(select_writer(), RealCLIWriter)
    os.environ.pop(ALLOW_REAL_WRITE_ENV, None)
    n += 1; print("PASS - W10 select_writer 按环境选择且默认 DryRun")

    print(f"\n========== {n}/{n} 通过 ==========")
    return n


if __name__ == '__main__':
    main()
