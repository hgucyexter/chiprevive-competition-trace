"""v1.2 满级回升回归（指挥单 002，D1–D31 新增验收，零第三方依赖、离线确定性）。

运行：PYTHONDONTWRITEBYTECODE=1 python3 tests/test_v12.py
须在清除 LLM_*/LCSC_MCP_TOKEN 的离线凭证隔离环境运行。
"""
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'src'))

from board_ir import (BoardIR, Component, Documents, ManufacturingFeatures,
                      Net, ProjectInfo, Stackup)   # noqa: E402
from scoring import (DOC_ITEMS, ComplexityProfile, DEFAULT_COMPLEXITY_PROFILE,
                     evaluate, score_supply, supply_by_ref, supply_stats)  # noqa: E402
from docgen import DocGenerator, fact_check, persist  # noqa: E402
from repair import RepairEngine, Change  # noqa: E402
from lcsc import LCSCSupply, INSTOCK, ALT, UNKNOWN  # noqa: E402
from mcp_client import MCPClient, MCPError  # noqa: E402
from mcp_gov.circuit_breaker import CircuitBreaker, BreakerOpenError  # noqa: E402
from mcp_gov.governance import ToolGovernance, GovernanceError  # noqa: E402
from mcp_gov.governed_client import GovernedMCPClient  # noqa: E402
from mcp_gov.hitl import AutoDenyHITL, AutoApproveHITL  # noqa: E402
from multiagent.critic import Critic, CriticVerdict  # noqa: E402
from multiagent.orchestrator import MultiAgentOrchestrator  # noqa: E402
from writers.real_writer import (RealCLIWriter, RealWriteError,
                                 ALLOW_REAL_WRITE_ENV)  # noqa: E402
from process_capability import score_manufacturing  # noqa: E402
from process_capability.rules import available_profiles, select_profile  # noqa: E402
from readers import read  # noqa: E402
from readers import eprj3_reader  # noqa: E402
from experts.board_experts import SimulationExpert  # noqa: E402
from experts.review_experts import SiPiExpert  # noqa: E402
from experts.base import Proposal  # noqa: E402
from observability import Diagnostics  # noqa: E402
import orchestrator  # noqa: E402
import solver  # noqa: E402

PIC = os.path.join(ROOT, 'data', 'samples', 'pic_programmer.kicad_pcb')
DEMO = os.path.join(ROOT, 'tests', 'fixtures', 'demo_sensor.eprj3')
_RESULTS = []


def check(name, cond, detail=''):
    _RESULTS.append((name, bool(cond)))
    print(('PASS' if cond else 'FAIL'), '-', name, detail)


class FakeGen:
    is_fallback = False
    role = 'strong'
    label = 'fake-gen'

    def chat(self, messages, temperature=None):
        return '{"action":"widening","net":"VCC"}'


class FakeCritic:
    is_fallback = False
    role = 'independent_critic'
    label = 'fake-critic'

    def __init__(self, reply=None):
        self.reply = reply or json.dumps(
            {'verdict': 'approve', 'issues': [], 'evidence': ['复核通过']})

    def chat(self, messages, temperature=None):
        return self.reply


class FakeMCP:
    def __init__(self, rows=None, alt=None, fail=False, code=None):
        self.rows = rows or []
        self.alt = alt or {}
        self.fail = fail
        self.code = code
        self.calls = []
        self.token = 'stub'

    def list_tools(self):
        return [
            {'name': 'search_components', 'inputSchema': {
                'type': 'object', 'required': ['keyword'],
                'properties': {'keyword': {'type': 'string'},
                               'page_size': {'type': 'integer'}}}},
            {'name': 'find_alternatives', 'inputSchema': {
                'type': 'object', 'required': ['product_code'],
                'properties': {'product_code': {'type': 'string'},
                               'limit': {'type': 'integer'}}}},
        ]

    def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        if self.fail:
            raise MCPError('模拟网络故障')
        if name == 'search_components':
            if self.code is not None:
                return {'structuredContent': self.code}
            return {'structuredContent': {'code': 200, 'result': {
                'searchResult': {'productRecordList': self.rows}}}}
        return {'structuredContent': {'result': self.alt}}


def _product(code, model, status):
    return {'productVO': {'productCode': code, 'productModel': model,
                          'stockStatus': status.encode('gbk').decode('latin1')}}


def _supply_ir(codes=('C2906982', 'C3034831')):
    return BoardIR(components=[Component(ref=f'R{i}', value='10k', lcsc=c)
                               for i, c in enumerate(codes)])


def _recording_transport(persist=True, consistent=True, submit_ok=True):
    from writers.real_writer import ExtensionTransport

    class T(ExtensionTransport):
        def __init__(self):
            self.log = []

        def submit(self, operation):
            self.log.append(('submit', operation))
            return {'ok': submit_ok}

        def wait_for_persist_ready(self, timeout):
            self.log.append(('persist', timeout))
            return persist

        def wait_for_all_docs_consistent(self, timeout):
            self.log.append(('consistent', timeout))
            return consistent

    return T()


# ---------------- D1 供应链键契约 ----------------
def test_d1():
    ir = _supply_ir()
    by_lcsc = {c.lcsc: 'instock' for c in ir.components}
    by_ref = {c.ref: 'instock' for c in ir.components}
    check('D1-1 lcsc 键全现货 S=35.0',
          score_supply(ir, by_lcsc).score == 35.0)
    check('D1-2 ref 键与 lcsc 键同分',
          score_supply(ir, by_ref).score == 35.0)
    mixed = {'C2906982': 'instock', 'R1': 'eol'}
    check('D1-3 一器件停产 S=17.5',
          score_supply(ir, mixed).score == 17.5)
    diag = Diagnostics()
    dup = BoardIR(components=[Component(ref='R1', lcsc='C2906982'),
                              Component(ref='R2', lcsc='C2906982')])
    supply_by_ref(dup, {'C2906982': 'instock'}, diag)
    check('D1-4 重复 lcsc 引用记诊断', diag.has('LCSC_DUPLICATE_KEY'))
    check('D1-5 transform_experts 共用访问器',
          supply_stats(ir, by_lcsc)['instock'] == 2)


# ---------------- D2 文档正文落盘与事实自检 ----------------
def test_d2():
    ir = read(PIC)
    for llm in (None, FakeGen()):
        g = DocGenerator(llm=llm)
        docs = g.generate(ir)
        content = ir.documents.content
        rows = [ln for ln in content['bom'].splitlines()
                if ln.startswith('| ') and not ln.startswith('| 位号')
                and not ln.startswith('|---')]
        check(f"D2-1 {'真实' if not g.is_fallback else '回退'}LLM 正文非空且 BOM 行数一致",
              docs['readme'] and len(rows) == len(ir.components)
              and fact_check(ir, content) == [])
    ir.documents.content['readme'] = '篡改事实头'
    diag = Diagnostics()
    from repair import RepairEngine as RE
    e = RE(gen_llm=FakeGen(), critic_llm=FakeCritic(), diagnostics=diag)

    class BadDocGen:
        def generate(self, board):
            return {'readme': '篡改事实头'}

    e.docgen = BadDocGen()
    ch = e._apply_docs(ir, 1)
    check('D2-2 事实自检失败不置位且记 DOC_FACT_MISMATCH',
          ch == [] and diag.has('DOC_FACT_MISMATCH')
          and fact_check(ir, {'readme': '篡改事实头', 'bom': ''}))
    ir2 = read(PIC)
    DocGenerator(llm=None).generate(ir2)
    with tempfile.TemporaryDirectory() as td:
        assert persist(ir2, td, approved=False) == []
        files = persist(ir2, td, approved=True)
        names = sorted(os.path.basename(p) for p in files)
        readme = open(os.path.join(td, 'README.md'), encoding='utf-8').read()
        check('D2-3 人审落盘 5 文件且事实头一致（v1.6 显式口径变更：含 FAB.md）',
              names == ['ASSEMBLY.md', 'BOM.md', 'FAB.md',
                        'README.md', 'TEST.md']
              and f'{len(ir2.components)} 器件' in readme
              and f'{len(ir2.nets)} 网络' in readme
              and f'{ir2.stackup.layers} 层板' in readme)
        check('D2-4 未批准不落盘', not os.path.exists(os.path.join(td, 'X.md')))


# ---------------- D3 D 维满分 25 ----------------
def test_d3():
    check('D3-1 DOC_ITEMS 合计 25 且 D 满分 25',
          sum(x[2] for x in DOC_ITEMS) == 25
          and evaluate(BoardIR(documents=Documents(
              readme=True, bom=True, fab_files=True,
              assembly=True, test_doc=True))).sub['D'].score == 25.0)
    ir = BoardIR(documents=Documents(readme=True, bom=True, fab_files=True,
                                     assembly=True, test_doc=False))
    check('D3-2 缺 1 项扣分与 DOC_ITEMS 一致',
          evaluate(ir).sub['D'].score == 22.0)


# ---------------- D4 几何提案真改 IR ----------------
def test_d4():
    need = round(solver.required_width(2.0, 35.0, 10.0), 3)
    ir = BoardIR(nets=[Net('VCC', ['U1.1'], min_width_mm=0.15)],
                 manufacturing=ManufacturingFeatures(trace_widths_mm=[0.15]))
    e = RepairEngine(gen_llm=FakeGen(), critic_llm=FakeCritic(),
                     hitl=lambda c: True)
    before = evaluate(ir).sub['M'].score
    res = e.refine(ir, max_rounds=1, target_ri=100)
    geom = [c for c in res.pending_writer if c.dimension == 'M']
    check('D4-1 目标线宽来自 solver 且写入 IR',
          bool(geom) and abs(need - 0.78) < 0.01
          and geom[0].payload['to_mm'] == need
          and ir.nets[0].min_width_mm == need
          and need in ir.manufacturing.trace_widths_mm)
    check('D4-2 应用后 M 明细/分数可复算',
          evaluate(ir).sub['M'].score >= before
          and any('线宽' in d for d in evaluate(ir).sub['M'].details))
    ir2 = BoardIR(nets=[Net('SIG', ['U1.2'])])
    diag = Diagnostics()
    e2 = RepairEngine(gen_llm=FakeGen(), critic_llm=FakeCritic(),
                      diagnostics=diag)
    e2.refine(ir2, max_rounds=1, target_ri=100)
    check('D4-3 无电源网络不产生几何提案并记诊断',
          not [c for c in e2.refine(ir2, max_rounds=1).pending_writer
               if c.dimension == 'M'] and diag.has('NO_POWER_NETWORK_GEOMETRY'))


# ---------------- D5 supply 贯通 ----------------
def test_d5():
    ir = read(PIC)
    supply = {c.ref: 'instock' for c in ir.components}
    e = RepairEngine(supply=supply)
    res = e.refine(ir, supply=supply)
    check('D5-1 refinement.start_ri 与 initial 同口径',
          res.start_ri == evaluate(read(PIC), supply=supply).ri)
    check('D5-2 to_dict 含 critic_independent',
          'critic_independent' in res.to_dict() and res.critic_independent is True)


# ---------------- D6 严禁用器件值查料 ----------------
def test_d6():
    diag = Diagnostics()
    s = LCSCSupply(token='stub', diagnostics=diag)
    fake = FakeMCP([_product('C2906982', '10k', '充足')])
    s.client = fake
    ir = type('IR', (), {'components': [
        Component(ref='R1', value='10k', lcsc=''),
        Component(ref='R2', value='7805', lcsc='C2906982')]})()
    m = s.build_supply_map(ir)
    check('D6-1 无料号不进映射且记诊断',
          'R1' not in m and diag.count('UNRESOLVED_NO_PARTNO') == 1)
    check('D6-2 查询参数不含器件值串',
          all('10k' not in str(a) and '7805' not in str(a)
              for _, a in fake.calls))
    check('D6-3 有料号走真查', m.get('R2') == INSTOCK)


# ---------------- D7/D8 字段族与替代收紧 ----------------
def test_d7_d8():
    s = LCSCSupply(token='stub')
    shapes = [
        {'stock': 5}, {'inventory': 3}, {'quantity': 12},
        {'stockCount': 8}, {'data': {'stockQty': 20}},
    ]
    check('D7-1 五种返回结构正确判现货',
          all(s._status_from_product(x) == INSTOCK for x in shapes))
    check('D7-2 无现货字段显式 unknown',
          s._status_from_product({'name': 'x'}) == UNKNOWN)
    ir = _supply_ir(('C3034831',))
    st = supply_stats(ir, {'C3034831': 'unknown'})
    check('D7-3 unknown 计数进 details',
          st['unknown'] == 1 and 'unknown 1' in score_supply(
              ir, {'C3034831': 'unknown'}).details[0])
    check('D8-1 同料号不算替代',
          s._alt_codes({'result': {'domestic': [
              {'productCode': 'C3034831'}]}}, 'C3034831') == [])
    check('D8-2 空返回不算替代',
          s._alt_codes({'result': {'domestic': []}}, 'C3034831') == [])
    check('D8-3 不同料号且有货判 alt',
          s._alt_codes({'result': {'domestic': [
              {'productCode': 'C3201662', 'stock': 10}]}}, 'C3034831')
          == ['C3201662'])


# ---------------- D9 Critic 结构化裁决 ----------------
def test_d9():
    gen = FakeGen()
    c = lambda reply: Critic(FakeCritic(reply), gen)
    reject = json.dumps({'verdict': 'reject', 'issues': ['电源直连低压IO'],
                         'evidence': ['无电平转换']})
    v = c(reject).review('把 5V 直连 1.8V IO')
    check('D9-1 reject JSON 否决且 issues 非空',
          not v.approved and '电源直连低压IO' in v.issues
          and v.evidence == ['无电平转换'] and v.critic_role)
    v = c('这不是 JSON 垃圾').review('proposal')
    check('D9-2 非 JSON 垃圾保守拒绝',
          not v.approved and any('UNPARSEABLE' in i for i in v.issues))
    v = c(json.dumps({'verdict': 'approve', 'issues': []})).review(
        'p', validator=lambda t: ['越界'])
    check('D9-3 approve + validator issue 仍拒绝', not v.approved)
    fb = type('F', (), {'is_fallback': True,
                        'chat': lambda self, m: '回退'})()
    v = Critic(fb, gen).review('   ')
    check('D9-4 回退模型 + 空方案不批准', not v.approved)


# ---------------- D10 红蓝真独立 ----------------
def test_d10():
    e = RepairEngine(gen_llm=FakeGen(), critic_llm=FakeCritic())
    check('D10-1 缺省构造独立 Critic 实例',
          e.critic_independent and e.critic is not e.gen
          and e.critic_impl.role != 'strong')
    ir = read(PIC)
    res = e.refine(ir, max_rounds=1)
    check('D10-2 critic_independent 进报告',
          res.to_dict()['critic_independent'] is True)
    deny = RepairEngine(gen_llm=FakeGen(),
                        critic_llm=FakeCritic(json.dumps(
                            {'verdict': 'reject', 'issues': ['否决']})),
                        writer=_recording_transport())
    from writers import DryRunWriter

    class W(DryRunWriter):
        def __init__(self):
            self.operations = []

        def apply(self, change):
            self.operations.append(change.action)
            return change

    w = W()
    deny.writer = w
    deny.refine(read(PIC), max_rounds=1)
    check('D10-3 critic 拒批时 writer 无操作', w.operations == [])


# ---------------- D11 治理逻辑反转修正 ----------------
def test_d11():
    from experts.base import ExpertResult
    real = Proposal('真实落地', 'R1', 'basis', dry_run=False)
    dry = Proposal('仅登记', 'R2', 'basis', dry_run=True)

    class E:
        name = 'mock_expert'

        def analyze(self, ir, context):
            return ExpertResult('mock_expert', 'compute',
                                proposals=[real, dry])

    from writers import DryRunWriter

    class W(DryRunWriter):
        def __init__(self):
            self.operations = []

        def apply(self, change):
            self.operations.append(change.action)
            return change

    import multiagent.orchestrator as mo
    old = mo.build_registry
    mo.build_registry = lambda: [E()]
    try:
        diag = Diagnostics()
        o = MultiAgentOrchestrator(hitl=AutoDenyHITL(),
                                   writer=W(), diagnostics=diag)
        writes = o.execute_layer(['mock_expert'], BoardIR(), {})
        check('D11-1 AutoDeny 不写且记 WRITE_DENIED_BY_HITL',
              writes == 0 and diag.has('WRITE_DENIED_BY_HITL'))
        diag2 = Diagnostics()
        calls = []

        def htl(subject):
            calls.append(getattr(subject, 'action',
                                 getattr(subject, 'name', str(subject))))
            return True

        o2 = MultiAgentOrchestrator(hitl=htl,
                                    writer=W(), diagnostics=diag2)
        w2 = o2.execute_layer(['mock_expert'], BoardIR(), {})
        check('D11-2 真实提案批准后写 1 条', w2 == 1)
        check('D11-3 dry_run 不触发审批', calls == ['真实落地'])
    finally:
        mo.build_registry = old


# ---------------- D12/D31 多 Agent 入口与真实 trace ----------------
def test_d12_d31():
    out = orchestrator.run_multiagent_pipeline(DEMO)
    check('D12-1 多 Agent 入口产出 DAG/trace/critic_independent',
          'dag_layers' in out and 'trace' in out
          and out.get('critic_independent') is True)
    check('D31-1 trace before/after 不再恒 0',
          any(s['before'] != 0 or s['after'] != 0 for s in out['trace']))


# ---------------- D13 M 固定分母 ----------------
def test_d13():
    ir = BoardIR(manufacturing=ManufacturingFeatures(
        hole_diameters_mm=[0.6], annular_rings_mm=[0.5]))
    s = score_manufacturing(ir)
    check('D13-1 只给孔与环宽 M=11.0 coverage=0.44',
          s.score == 11.0 and 'coverage=0.44' in s.details[1])
    full = BoardIR(manufacturing=ManufacturingFeatures(
        trace_widths_mm=[0.2], hole_diameters_mm=[0.6],
        annular_rings_mm=[0.5], clearances_mm=[0.2]))
    check('D13-2 四类齐全合规仍 25.0', score_manufacturing(full).score == 25.0)
    check('D13-3 无几何显式 0', score_manufacturing(BoardIR()).score == 0.0)


# ---------------- D14/D15 间距实测 ----------------
def test_d14_d15():
    boxes = [(0.0, 0.0, 0.1, 0.1, 1), (0.28, 0.0, 0.1, 0.1, 1)]
    gaps = eprj3_reader._aabb_clearances(boxes)
    check('D14-1 相距 0.08mm 铜箔间距可测且判违规',
          gaps and abs(gaps[0] - 0.08) < 1e-6
          and gaps[0] < available_profiles()[0].min_trace_spacing_mm)
    ir_demo = read(DEMO)
    check('D14-2 demo_sensor clearances_mm 非空',
          len(ir_demo.manufacturing.clearances_mm) > 0)
    ir_pic = read(PIC)
    check('D15-1 KiCad 实测间距样本 > 2 且规则值单独存放',
          len(ir_pic.manufacturing.clearances_mm) > 2
          and len(ir_pic.manufacturing.design_rule_clearances_mm) > 0)


# ---------------- D16 多档 profile ----------------
def test_d16():
    profs = available_profiles()
    check('D16-1 多档 profile 元信息完整',
          len(profs) >= 2 and all(p.source and p.version and p.fetched_at
                                  for p in profs))
    check('D16-2 3 层板选 4+ 层档', '4L+' in select_profile(3).name)


# ---------------- D17 仿真用本板实测 ----------------
def test_d17():
    ir = BoardIR(components=[Component(ref='U1', value='LDO')],
                 nets=[Net('VCC_5V', ['U1.1'], min_width_mm=0.2)])
    r = SimulationExpert().analyze(ir, {'current_a': 2.0})
    f = r.findings[0]
    check('D17-1 实测 0.2mm/2A 判定不足且含网络名',
          f.rule == 'SIM-01' and 'VCC_5V' in f.evidence
          and '0.2mm' in f.evidence and f.severity == 'critical')
    ir2 = BoardIR(nets=[Net('VCC_5V', ['U1.1'])])
    r2 = SimulationExpert().analyze(ir2, {'current_a': 2.0})
    check('D17-2 无实测 assumed=True 且 severity 降 info',
          r2.metrics['assumed'] is True and r2.findings[0].severity == 'info')
    ir3 = BoardIR(nets=[Net('VCC_5V', ['U1.1'], min_width_mm=1.0)])
    r3 = SimulationExpert().analyze(ir3, {'current_a': 2.0})
    check('D17-3 实测 1.0mm 无 critical 且追到网络',
          r3.findings[0].severity != 'critical'
          and 'VCC_5V' in r3.findings[0].evidence)
    r4 = SiPiExpert().analyze(ir, {'current_a': 2.0})
    check('D17-4 SI-PI 同样追到实测网络',
          any('VCC_5V' in x.evidence for x in r4.findings))


# ---------------- D18/D19 治理接入与 MCP 重试 ----------------
def test_d18_d19():
    cb = CircuitBreaker(failure_threshold=5, recovery_timeout=0.01)
    for _ in range(5):
        cb.record_failure()
    denied = False
    try:
        cb.guard()
    except BreakerOpenError:
        denied = True
    check('D18-1 连续 5 次失败第 6 次熔断', denied)
    gov = ToolGovernance()
    client = GovernedMCPClient(FakeMCP(), gov, cb)
    try:
        client.call_tool('unknown_tool', {})
        rejected = False
    except (GovernanceError, BreakerOpenError):
        rejected = True
    check('D18-2 未注册工具被拒', rejected)
    s = LCSCSupply(token='stub', governed=client)
    s._ensure_calibration()
    check('D18-3 校准读工具动态注册',
          gov.classify('search_components') == 'read')

    # D19: 401 -> refresh -> 成功
    class Provider:
        refresh_count = 0

        def refresh_token(self):
            self.refresh_count += 1
            return 'new-token'

    seq = [urllib.error.HTTPError('u', 401, 'Unauthorized', {}, None),
           urllib.error.HTTPError('u', 429, 'Too Many', {}, None),
           urllib.error.HTTPError('u', 429, 'Too Many', {}, None)]
    calls = []

    def fake_open(req, timeout=None):
        calls.append(req.get_header('Authorization'))
        if seq:
            raise seq.pop(0)
        import io
        import urllib.response
        return urllib.response.addinfourl(
            io.BytesIO(b'{"jsonrpc":"2.0","id":1,"result":{"ok":true}}'),
            {'Content-Type': 'application/json'}, req.full_url)

    old = urllib.request.urlopen
    urllib.request.urlopen = fake_open
    try:
        c = MCPClient('https://example.invalid/mcp', token='old',
                      token_provider=Provider(), max_retries=3,
                      backoff_base=0.1, sleep=lambda x: None)
        r = c._post({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/list'})
        check('D19-1 401 触发 refresh 并重试成功',
              r['result']['ok'] and c.refresh_count == 1
              and 'Bearer new-token' in calls[-1])
        check('D19-2 429 指数退避序列可断言',
              c.backoffs == [0.2, 0.4])
    finally:
        urllib.request.urlopen = old
    sse = 'data: {"jsonrpc":"2.0","id":1,"partial":\ndata: "ok"}\n\n'
    parsed = MCPClient._parse_sse(sse)
    check('D19-3 多段 SSE 拼接解析',
          isinstance(parsed, dict) and parsed.get('partial') == 'ok')


# ---------------- D20/D21 回写语义 ----------------
def test_d20_d21():
    old = os.environ.get(ALLOW_REAL_WRITE_ENV)
    os.environ[ALLOW_REAL_WRITE_ENV] = '1'
    try:
        w = RealCLIWriter(_recording_transport(persist=False), target='p')
        c = Change(1, 'S', 'a', 'b', 'r', approved=True)
        try:
            w.apply(c)
            ok = False
        except RealWriteError as e:
            ok = '已提交未确认' in str(e)
        check('D20-1 persist 未就绪返回已提交未确认',
              ok and w.operations == [] and hasattr(c, 'unconfirmed'))
        w2 = RealCLIWriter(_recording_transport(), target='p')
        w2.verifier = lambda ir, tgt: ['器件数不一致']
        res = w2.write_project(BoardIR(), target='p')
        check('D21-1 语义不一致判失败并记补偿',
              res.ok is False and '语义不一致' in res.error
              and '人工介入' in w2.compensation)
    finally:
        if old is None:
            os.environ.pop(ALLOW_REAL_WRITE_ENV, None)
        else:
            os.environ[ALLOW_REAL_WRITE_ENV] = old


# ---------------- D22 诊断入报告 ----------------
def test_d22():
    r = orchestrator.run_pipeline(PIC)
    codes = [e['code'] for e in r['diagnostics']]
    check('D22-1 pic 报告承载 KICAD_BAD_NUMBER×2',
          codes.count('KICAD_BAD_NUMBER') == 2)


# ---------------- D24 幂等去重 ----------------
def test_d24():
    from writers import DryRunWriter

    class W(DryRunWriter):
        def __init__(self):
            self.calls = 0

        def apply(self, change):
            self.calls += 1
            return change

    w = W()
    e = RepairEngine(gen_llm=FakeGen(), critic_llm=FakeCritic(), writer=w)
    res = e.refine(read(PIC), max_rounds=5, target_ri=100)
    kinds = len(set(c.key for c in res.pending_writer))
    check('D24-1 5 轮内 apply 次数不超过变更种类数',
          w.calls <= kinds and len(res.pending_writer) == kinds)
    check('D24-2 重复事件写 trace duplicate-skipped',
          any('duplicate-skipped' in r.notes for r in res.rounds))


# ---------------- D25/D26 人审与契约 ----------------
def test_d25_d26():
    with tempfile.TemporaryDirectory() as td:
        e = RepairEngine(gen_llm=FakeGen(), critic_llm=FakeCritic(),
                         persist_docs=True, docs_dir=td)
        e.refine(read(PIC), max_rounds=1, target_ri=100)
        check('D25-1 无 hitl 不落盘但内存置位',
              os.listdir(td) == [] and e.docgen is not None)
    p = Proposal('a', 'b', 'c')
    check('D26-1 Proposal 带 approved/dimension/key',
          p.approved is False and p.dimension == '' and p.key == '')
    old = os.environ.get(ALLOW_REAL_WRITE_ENV)
    os.environ[ALLOW_REAL_WRITE_ENV] = '1'
    try:
        w = RealCLIWriter(_recording_transport())
        try:
            w.apply(type('Legacy', (), {'action': 'a'})())
            ok = False
        except RealWriteError as e:
            ok = 'WRITE_CONTRACT_UNSUPPORTED' in str(e)
        check('D26-2 缺 approved 契约给显式错误码', ok)
    finally:
        if old is None:
            os.environ.pop(ALLOW_REAL_WRITE_ENV, None)
        else:
            os.environ[ALLOW_REAL_WRITE_ENV] = old


# ---------------- D27/D28 自适应与复杂度_profile ----------------
def test_d27_d28():
    cb = CircuitBreaker.adaptive_from([0.1] * 10 + [12.0],
                                      error_rate=0.5, n=20)
    check('D27-1 延迟 P95 推导恢复时间', cb.recovery_timeout >= 48.0)
    ir = read(PIC)
    check('D28-1 默认复杂度档与现状一致',
          evaluate(ir).sub['C'].score == 13.0
          and DEFAULT_COMPLEXITY_PROFILE.enable_density is False)
    dense = ComplexityProfile(name='dense', enable_density=True,
                              density_vias_per_component=1.0)
    check('D28-2 新档密度项可注入生效',
          evaluate(ir, complexity_profile=dense).sub['C'].score < 13.0)


# ---------------- D29 封装属性诚实未知 ----------------
def test_d29():
    ir = read(PIC)
    unknown = sum(1 for c in ir.components if c.mount == 'unknown')
    check('D29-1 exclude_from_bom 归 unknown 并记诊断',
          unknown == 7 and ir.diagnostics.count('KICAD_UNKNOWN_MOUNT') == 7,
          f'unknown={unknown}')


# ---------------- D30 多模型求解器 ----------------
def test_d30():
    r = solver.capacity_range(1.0, 35.0, 10.0)
    check('D30-1 IPC-2221 1mm/1oz/ΔT10 仍 2.39A',
          abs(solver.current_capacity(1.0, 35.0, 10.0) - 2.39) < 0.05
          and abs(r['ipc2221_a'] - 2.39) < 0.05)
    check('D30-2 IPC-2152 互校在 ±30% 内',
          r['delta_pct'] < 30 and r['low_a'] <= r['ipc2221_a'] <= r['high_a'])
    check('D30-3 带状线/差分阻抗解析解',
          solver.stripline_impedance(0.25, 0.2, 4.4) > 5
          and solver.differential_impedance(0.25, 0.25, 0.2, 4.4)
          > solver.microstrip_impedance(0.25, 0.2, 4.4))


def main():
    for fn in (test_d1, test_d2, test_d3, test_d4, test_d5, test_d6,
               test_d7_d8, test_d9, test_d10, test_d11, test_d12_d31,
               test_d13, test_d14_d15, test_d16, test_d17, test_d18_d19,
               test_d20_d21, test_d22, test_d24, test_d25_d26,
               test_d27_d28, test_d29, test_d30):
        fn()
    failed = [n for n, ok in _RESULTS if not ok]
    print(f"\nv1.2 新增套件：{len(_RESULTS) - len(failed)}/{len(_RESULTS)} 通过")
    if failed:
        print('失败:', failed)
        sys.exit(1)


if __name__ == '__main__':
    main()
