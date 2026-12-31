"""M2 MCP 治理离线测试（校验/熔断/门控/Token/HITL/校准，零网络）。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'core'))

from mcp_gov import (
    GovernedMCPClient, ToolGovernance, CircuitBreaker,
    AutoDenyHITL, AutoApproveHITL, CallbackHITL, as_hitl,
    ArgumentValidationError, validate_arguments, find_tool,
    BreakerOpenError, GovernanceError,
    TokenProvider, EnvTokenProvider, StaticTokenProvider, TokenError,
    calibrate, ToolNotFoundError, ToolCallSubject)
from mcp_client import MCPError


class FakeMCP:
    def __init__(self, fail_names=()):
        self.tools = [
            {'name': 'search_product', 'inputSchema': {
                'type': 'object', 'required': ['keyword'],
                'properties': {'keyword': {'type': 'string'},
                               'limit': {'type': 'integer', 'enum': [1, 2]}}}},
            {'name': 'find_alternative', 'inputSchema': {
                'type': 'object', 'required': ['keyword'],
                'properties': {'keyword': {'type': 'string'}}}},
            {'name': 'write_pcb', 'inputSchema': {
                'type': 'object', 'required': ['op'],
                'additionalProperties': False,
                'properties': {'op': {'type': 'string'}}}}]
        self.fail_names = set(fail_names)
        self.calls = []

    def list_tools(self):
        return self.tools

    def call_tool(self, name, args):
        if name in self.fail_names:
            raise MCPError("boom")
        self.calls.append((name, args))
        return {'ok': True, 'name': name}


def main():
    n = 0

    # ---- 参数校验 ----
    schema = FakeMCP().tools[0]['inputSchema']
    assert validate_arguments(schema, {'keyword': 'R1', 'limit': 1})
    for bad in [{'limit': 1}, {'keyword': 1}, {'keyword': 'R', 'limit': 9}]:
        try:
            validate_arguments(schema, bad, 'search_product')
            raise AssertionError("应拒绝: %r" % bad)
        except ArgumentValidationError:
            pass
    n += 1; print("PASS - G1 required/type/enum 校验")

    # 非 dict 参数
    try:
        validate_arguments(schema, ['x'])
        raise AssertionError
    except ArgumentValidationError:
        pass
    n += 1; print("PASS - G2 非对象参数拒绝")

    # additionalProperties=false
    ws = FakeMCP().tools[2]['inputSchema']
    try:
        validate_arguments(ws, {'op': 'x', 'extra': 1})
        raise AssertionError
    except ArgumentValidationError:
        pass
    n += 1; print("PASS - G3 additionalProperties 拒绝额外字段")

    # find_tool
    assert find_tool(FakeMCP().tools, 'write_pcb')['name'] == 'write_pcb'
    assert find_tool(FakeMCP().tools, 'nope') is None
    n += 1; print("PASS - G4 find_tool 查找")

    # ---- 熔断器（假时钟）----
    t = [0.0]
    cb = CircuitBreaker(2, 10, clock=lambda: t[0])
    cb.record_failure()
    assert cb.state == 'closed'
    cb.record_failure()
    assert cb.state == 'open' and not cb.allow()
    try:
        cb.guard(); raise AssertionError
    except BreakerOpenError:
        pass
    t[0] = 10
    assert cb.allow() and cb.state == 'half_open'
    cb.record_failure(); assert cb.state == 'open'
    t[0] = 21; assert cb.allow()
    cb.record_success(); assert cb.state == 'closed'
    n += 1; print("PASS - G5 熔断状态机 closed/open/half-open")

    # half-open 成功即闭合
    cb2 = CircuitBreaker(1, 5, clock=lambda: t[0])
    cb2.record_failure(); t[0] += 6
    assert cb2.allow() == True and cb2.state == 'half_open'
    cb2.record_success(); assert cb2.state == 'closed'
    n += 1; print("PASS - G6 half-open 试探成功闭合")

    # ---- 治理 ----
    gov = ToolGovernance(read_tools=['search_product', 'find_alternative'],
                         write_tools=['write_pcb'], hitl=AutoDenyHITL())
    assert gov.classify('search_product') == 'read'
    assert gov.classify('write_pcb') == 'write'
    assert gov.classify('ghost') is None
    n += 1; print("PASS - G7 读写分类与未知识别")

    # 读工具放行
    subj = gov.permit('search_product', {'keyword': 'x'})
    assert isinstance(subj, ToolCallSubject) and subj.kind == 'read'
    # 写工具默认禁用
    try:
        gov.permit('write_pcb', {'op': 'x'}); raise AssertionError
    except GovernanceError:
        pass
    # 未知工具拒绝
    try:
        gov.permit('ghost', {}); raise AssertionError
    except GovernanceError:
        pass
    n += 1; print("PASS - G8 读放行/写默认禁用/未知拒绝")

    # 启用写但 HITL 拒绝
    gov.enable_write('write_pcb')
    assert gov.is_write_enabled('write_pcb')
    try:
        gov.permit('write_pcb', {'op': 'x'}); raise AssertionError
    except GovernanceError:
        pass
    n += 1; print("PASS - G9 写启用后仍须 HITL 批准")

    # 启用写 + 自动批准 -> 放行
    gov2 = ToolGovernance(write_tools=['write_pcb'], hitl=AutoApproveHITL())
    gov2.enable_write('write_pcb')
    assert gov2.permit('write_pcb', {'op': 'x'}).kind == 'write'
    n += 1; print("PASS - G10 写启用且 HITL 批准放行")

    # enable 未知/非写工具报错
    try:
        gov.enable_write('search_product'); raise AssertionError
    except GovernanceError:
        pass
    n += 1; print("PASS - G11 不能启用非写工具")

    # ---- HITL 归一 ----
    assert isinstance(as_hitl(None), AutoDenyHITL)
    assert as_hitl(AutoApproveHITL()).approve('x') is True
    cb_hitl = as_hitl(lambda s: 'ok' in str(s))
    assert cb_hitl.approve('ok') is True and cb_hitl.approve('no') is False
    try:
        as_hitl(123); raise AssertionError
    except TypeError:
        pass
    n += 1; print("PASS - G12 HITL 统一契约归一")

    # ---- 受治理客户端端到端 ----
    g = ToolGovernance(read_tools=['search_product'],
                       write_tools=['write_pcb'], hitl=AutoApproveHITL())
    gc = GovernedMCPClient(FakeMCP(), g,
                           CircuitBreaker(3, clock=lambda: 0.0))
    assert gc.call_tool('search_product', {'keyword': 'R1'})['ok']
    # 写未启用 -> 拒绝
    try:
        gc.call_tool('write_pcb', {'op': 'x'}); raise AssertionError
    except GovernanceError:
        pass
    n += 1; print("PASS - G13 受治理客户端读调用与写拦截")

    # 熔断记账：底层失败 -> 熔断打开
    gfail = GovernedMCPClient(
        FakeMCP(fail_names=['search_product']),
        ToolGovernance(read_tools=['search_product']),
        CircuitBreaker(2, clock=lambda: 0.0))
    for _ in range(2):
        try:
            gfail.call_tool('search_product', {'keyword': 'x'})
        except MCPError:
            pass
    assert gfail.breaker.state == 'open'
    try:
        gfail.call_tool('search_product', {'keyword': 'x'}); raise AssertionError
    except BreakerOpenError:
        pass
    n += 1; print("PASS - G14 底层失败触发熔断并阻断后续调用")

    # ---- 校准 ----
    cal = calibrate(FakeMCP().tools)
    assert cal.search_tool == 'search_product'
    assert cal.alternative_tool == 'find_alternative'
    assert cal.n_tools == 3
    try:
        calibrate([{'name': 'foo'}], search_keywords=('zzz',)); raise AssertionError
    except ToolNotFoundError:
        pass
    n += 1; print("PASS - G15 list_tools 校准且无 names[0] 兜底")

    # ---- Token ----
    os.environ['TEST_MCP_TOKEN'] = 'secret123'
    etp = EnvTokenProvider('TEST_MCP_TOKEN')
    assert etp.get_token() == 'secret123'
    n += 1; print("PASS - G16 EnvTokenProvider 读取")
    del os.environ['TEST_MCP_TOKEN']
    try:
        etp.get_token(); raise AssertionError
    except TokenError:
        pass
    n += 1; print("PASS - G17 缺 token 显式报错")
    stp = StaticTokenProvider('abc')
    assert stp.get_token() == 'abc'
    try:
        StaticTokenProvider(''); raise AssertionError
    except TokenError:
        pass
    # 刷新计数
    stp2 = StaticTokenProvider('a', refresh_token_value='b')
    assert stp2.refresh_token() == 'b' and stp2.refresh_count == 1
    n += 1; print("PASS - G18 StaticToken 注入与刷新计数")

    print(f"\n========== {n}/{n} 通过 ==========")
    return n


if __name__ == '__main__':
    main()
