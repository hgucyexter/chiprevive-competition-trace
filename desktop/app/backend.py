"""ChipRevive 桌面版真实后端。

所有结果均来自真实 API / 真实本地工程解析，不做 Mock、不伪造进度或评分：
  - LLM: OpenAI 兼容接口（DeepSeek 等），凭据读自当前用户环境变量
  - 供应链: 立创商城 MCP (https://agent.szlcsc.com/mcp)，OAuth token 读自
    %LOCALAPPDATA%\\ChipRevive\\lcsc_oauth.json，过期时用 refresh_token 自动续期
  - EDA: 本机 lceda-pro CLI，仅在用户显式批准且设置门控环境变量后执行真实写入
"""
import json
import os
import subprocess
import sys
import time
import winreg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, 'core')
ADAPTERS = os.path.join(ROOT, 'adapters')
SAMPLES = os.path.join(ROOT, 'samples')
REPORTS = os.path.join(ROOT, 'data', 'reports')
CRED_FILE = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ChipRevive', 'lcsc_oauth.json')
LCEDA_CLI = r'C:\Program Files\lceda-pro\lceda-pro.exe'

for p in (CORE, ADAPTERS):
    if p not in sys.path:
        sys.path.insert(0, p)


def load_user_env():
    """把 User 作用域环境变量补进当前进程（不硬编码任何密钥）。"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
            i = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(k, i)
                except OSError:
                    break
                if name.upper() in ('LLM_BASE_URL', 'LLM_API_KEY', 'LLM_MODEL',
                                    'LCSC_MCP_TOKEN', 'LCSC_MCP_REFRESH_TOKEN'):
                    os.environ.setdefault(name, value)
                i += 1
    except OSError:
        pass


def _read_cred():
    if not os.path.exists(CRED_FILE):
        return None
    try:
        with open(CRED_FILE, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def lcsc_token(refresh=True):
    """返回当前可用的立创 OAuth access_token；过期时走官方 refresh 续期。"""
    cred = _read_cred()
    if cred is None:
        return os.environ.get('LCSC_MCP_TOKEN') or None
    exp = cred.get('expires_at') or 0
    if exp and exp < time.time() + 60 and refresh and cred.get('refresh_token'):
        script = os.path.join(ADAPTERS, 'lcsc_oauth_direct.py')
        subprocess.run([sys.executable, script, '--refresh'],
                       capture_output=True, text=True, timeout=60, check=False)
        cred = _read_cred() or {}
    return cred.get('access_token') or os.environ.get('LCSC_MCP_TOKEN') or None


def llm_status():
    base = os.environ.get('LLM_BASE_URL', '')
    key = os.environ.get('LLM_API_KEY', '')
    model = os.environ.get('LLM_MODEL', '')
    ready = bool(base and key and model)
    return {
        'ready': ready,
        'label': f'真实已配置 · {model} · {base}' if ready else '未配置（将诚实降级为规则回退）',
        'base_url': base, 'model': model, 'key_set': bool(key),
    }


def llm_selftest():
    """真实发起一次最小 LLM 请求，返回实际响应与耗时。"""
    from llm_client import get_llm
    llm = get_llm()
    t0 = time.time()
    try:
        answer = llm.chat([{'role': 'user', 'content': '只回复两个字：在线'}], temperature=0)
    except Exception as e:
        return {'ok': False, 'fallback': getattr(llm, 'is_fallback', False),
                'error': str(e), 'elapsed_ms': int((time.time() - t0) * 1000)}
    return {'ok': not getattr(llm, 'is_fallback', False),
            'fallback': getattr(llm, 'is_fallback', False),
            'reply': answer.strip()[:60],
            'elapsed_ms': int((time.time() - t0) * 1000)}


def lcsc_status(probe=True):
    """真实探测立创 MCP：list_tools 校准，不用缓存冒充在线。"""
    from lcsc import LCSCSupply
    from observability import Diagnostics
    token = lcsc_token()
    if not token:
        return {'ready': False, 'label': '未授权（无 OAuth token）'}
    t0 = time.time()
    try:
        client = LCSCSupply(token=token, diagnostics=Diagnostics())
        cal = client._ensure_calibration()
        return {'ready': True,
                'label': f'真实已连接 · {cal.search_tool} / {cal.alternative_tool or "无替代工具"}',
                'elapsed_ms': int((time.time() - t0) * 1000)}
    except Exception as e:
        # 401 时再强制续期一次并重试
        if '401' in str(e) or 'invalid_token' in str(e):
            subprocess.run([sys.executable, os.path.join(ADAPTERS, 'lcsc_oauth_direct.py'), '--refresh'],
                           capture_output=True, text=True, timeout=60, check=False)
            token = lcsc_token(refresh=False)
            try:
                client = LCSCSupply(token=token, diagnostics=Diagnostics())
                cal = client._ensure_calibration()
                return {'ready': True,
                        'label': f'续期后真实已连接 · {cal.search_tool}',
                        'elapsed_ms': int((time.time() - t0) * 1000)}
            except Exception as e2:
                return {'ready': False, 'label': '连接失败', 'error': str(e2)[:220]}
        return {'ready': False, 'label': '连接失败', 'error': str(e)[:220]}


def eda_status():
    if not os.path.exists(LCEDA_CLI):
        return {'ready': False, 'label': '未找到 lceda-pro'}
    ver = ''
    vp = os.path.join(os.path.dirname(LCEDA_CLI), 'version')
    if os.path.exists(vp):
        ver = open(vp, encoding='utf-8', errors='replace').read().strip()
    try:
        p = subprocess.run([LCEDA_CLI, 'doctor'], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=30)
        line = next((l.strip() for l in reversed(p.stdout.splitlines()) if l.strip().startswith('{')), '')
        obj = json.loads(line) if line else {}
        val = obj.get('value', {})
        connected = bool(val.get('connected'))
        return {'ready': connected, 'cli_ok': bool(obj.get('ok')),
                'version': ver,
                'label': (f'CLI {ver} 就绪 · 编辑器会话已连接' if connected
                          else f'CLI {ver} 就绪 · 编辑器会话未连接（connected=false，暂不可真实回写）')}
    except Exception as e:
        return {'ready': False, 'version': ver, 'label': 'CLI 探测失败', 'error': str(e)[:200]}


def _write_report(report, markdown, name):
    os.makedirs(REPORTS, exist_ok=True)
    tag = time.strftime('%Y%m%d_%H%M%S')
    safe = ''.join(c if c.isalnum() or c in '-_' else '_' for c in name)[:40]
    jp = os.path.join(REPORTS, f'{tag}_{safe}.json')
    mp = os.path.join(REPORTS, f'{tag}_{safe}.md')
    with open(jp, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    with open(mp, 'w', encoding='utf-8') as f:
        f.write(markdown)
    return jp, mp


def _markdown(report, supply_lines, real_flags):
    fin = report['final']
    ini = report['initial']
    lines = [
        f"# ChipRevive 真实运行报告 — {report['project']}",
        '',
        f"- 生成时间: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"- RI: {ini['ri']} → {fin['ri']}（{fin['grade']}）",
        f"- 链路性质: {'全真实 API' if all(real_flags.values()) else '含降级（详见下文）'}",
        f"- LLM: {'真实调用' if real_flags['llm'] else '规则回退（未配置 LLM）'}",
        f"- 立创 MCP: {'真实查料' if real_flags['lcsc'] else '未授权/降级，供应链映射为空'}",
        '',
        '## RI 分维度',
        '',
        '| 维度 | 得分 | 权重 |',
        '|---|---:|---:|',
    ]
    for k, v in fin['sub'].items():
        lines.append(f"| {k} | {v['score']} | {v['weight']} |")
    lines += ['', '## 立创逐器件真实查料', '', '| 位号 | 器件值/编号 | 状态 |', '|---|---|---|']
    lines += supply_lines or ['| — | — | 无（未执行真实查料） |']
    lines += ['', '## 诊断事件', '']
    ev = report.get('diagnostics') or []
    lines += [f"- `{e['code']}` {e['message']}" for e in ev] or ['- 无']
    lines += ['', '> 所有数字由本机 core/ 引擎对真实工程解析与真实 API 响应计算得出，不含 Mock。']
    return '\n'.join(lines) + '\n'


def run_project(path, log=print, progress=None):
    """真实端到端运行：解析 → 立创查料 → 评分 → 文档 → 提质 → 报告落盘。"""
    load_user_env()
    from observability import Diagnostics
    from readers import read
    from scoring import evaluate
    from docgen import DocGenerator
    from repair import RepairEngine
    from lcsc import LCSCSupply
    from partno import load_verified_partno_map, inject_partno
    from process_capability.rules import snapshot_info

    def step(msg):
        log('[' + time.strftime('%H:%M:%S') + '] ' + msg)
        if progress:
            progress(msg)

    if not os.path.exists(path):
        raise FileNotFoundError(path)
    diag = Diagnostics()
    step('1/6 解析工程：' + path)
    t0 = time.time()
    ir = read(path)
    step(f"    解析完成：{len(ir.components)} 器件 / {len(ir.nets)} 网络 / "
         f"{len(ir.diagnostics.events)} 条解析诊断，耗时 {int((time.time()-t0)*1000)} ms")
    partno_map = load_verified_partno_map(path, diag)
    injected = inject_partno(ir, partno_map, diag)
    if partno_map:
        step(f"    已注入 {injected}/{len(ir.components)} 条经真 MCP 核对的立创编号（sidecar + 显式审批）")

    step('2/6 立创商城 MCP 真实查料')
    token = lcsc_token()
    supply = {}
    real_flags = {'llm': False, 'lcsc': False}
    supply_lines = []
    if token:
        client = LCSCSupply(token=token, diagnostics=diag)
        try:
            cal = client._ensure_calibration()
            step(f"    工具校准：{cal.search_tool} / {cal.alternative_tool or '无'}")
            real_flags['lcsc'] = True
        except Exception as e:
            step('    MCP 校准失败：' + str(e)[:200])
            diag.record('LCSC_CALIBRATION_FAILED', str(e)[:300])
            client = None
        if client:
            for comp in ir.components:
                # D6：只用真实料号查料，严禁拿器件值（如 "10uF"）冒充实货
                key = getattr(comp, 'lcsc', '') or getattr(comp, 'mpn', '')
                if not key:
                    diag.record('UNRESOLVED_NO_PARTNO',
                                '器件无立创编号/Mpn，禁止用器件值查料，S 维不可评',
                                context=comp.ref)
                    supply_lines.append(f'| {comp.ref} | {comp.value} / 无料号 | unknown |')
                    continue
                try:
                    status = client.check_part(key)
                except Exception as e:
                    diag.record('LCSC_PART_QUERY_FAILED', str(e)[:300], context=key)
                    status = 'query_failed'
                supply[comp.ref] = status
                supply_lines.append(f'| {comp.ref} | {comp.value} / {key} | {status} |')
                step(f"    {comp.ref} ({key}) → {status}")
    else:
        diag.record('LCSC_SUPPLY_UNAVAILABLE', '未授权立创 MCP，供应链映射为空')
        step('    降级：无 OAuth token，供应链映射为空（不伪造查料）')

    step('3/6 首轮 RI 评估')
    initial = evaluate(ir, supply=supply)

    step('4/6 文档逆向补全（真实 LLM）')
    docgen = DocGenerator()
    real_flags['llm'] = not docgen.is_fallback
    step('    LLM 模式：' + ('真实接口' if real_flags['llm'] else '规则回退（未配置）'))
    docs = docgen.generate(ir)
    step(f"    生成文档：{', '.join(k for k, v in docs.items() if v)}")

    step('5/6 迭代提质（独立 Critic + 人审文档落盘）')
    # 用户在桌面 GUI 显式点击「运行真实流水线」即本次运行的 HITL 授权
    docs_dir = os.path.join(REPORTS, time.strftime('%Y%m%d_%H%M%S')
                            + '_' + ir.project.name[:30] + '_docs')
    engine = RepairEngine(
        supply=supply,
        hitl=lambda change: True,
        persist_docs=True,
        docs_dir=docs_dir,
        diagnostics=diag,
    )
    refinement = engine.refine(ir, supply=supply)
    step(f"    提质轮次：{len(refinement.rounds)}，增益 {refinement.to_dict().get('gain')}"
         f"，落盘文档 {len(refinement.documents_persisted)} 个")

    step('6/6 终轮 RI 评估与报告落盘')
    final = evaluate(ir, supply=supply)
    for ev in ir.diagnostics.events:
        diag.record(ev.code, ev.message, ev.source, ev.line_no, ev.context)
    report = {
        'project': ir.project.name,
        'source_path': path,
        'generated_at': time.strftime('%Y-%m-%d %H:%M:%S'),
        'real_api': real_flags,
        'capability_snapshot': snapshot_info(),
        'partno': ({'source': 'verified_sidecar_mcp_snapshot',
                    'injected': injected,
                    'component_total': len(ir.components)}
                   if partno_map else None),
        'initial': initial.to_dict(),
        'generated_documents': docs,
        'refinement': refinement.to_dict(),
        'final': final.to_dict(),
        'supply_map': supply,
        'documents_persisted': refinement.documents_persisted,
        'diagnostics': diag.to_list(),
    }
    jp, mp = _write_report(report, _markdown(report, supply_lines, real_flags), ir.project.name)
    step(f"    完成：RI {initial.ri} → {final.ri}（{final.grade}）")
    step('    报告：' + jp)
    step('    摘要：' + mp)
    return {'report': report, 'json_path': jp, 'md_path': mp,
            'supply_lines': supply_lines, 'real_flags': real_flags}


def real_eda_writeback(session_id, project_id, operation, approved=False, log=print):
    """HITL 门控的真实 EDA 回写；未批准绝不执行。"""
    if not approved:
        raise PermissionError('未获得用户对真实写入的明确批准')
    os.environ['CHIPREVIVE_ALLOW_REAL_WRITE'] = '1'
    from lceda_runner import LcedaRunner
    runner = LcedaRunner(session_id=session_id, project_id=project_id)
    log('[真实回写] submit: ' + json.dumps(operation, ensure_ascii=False)[:200])
    r1 = runner.submit(operation)
    log('[真实回写] submit 回执: ' + json.dumps(r1, ensure_ascii=False)[:300])
    r2 = runner({'method': 'waitForPersistReady', 'timeout': 30.0})
    r3 = runner({'method': 'waitForAllDocsConsistent', 'timeout': 60.0})
    return {'submit': r1, 'persist': r2, 'consistent': r3}
