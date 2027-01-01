"""芯活内部「许愿式硬件开发」智能体（WishfulReproAgent）。

把一句愿望 + 源工程变成真实嘉立创 EDA 工程，决策与执行都在芯活内部完成：
  1) 愿望规划 Agent：get_llm(role='wishful_planner') 从源工程 IR 与愿望
     生成结构化复刻规格 JSON（选型、坐标、导线、板框、设计说明）；
  2) 真料号核验 Tool：真实立创 MCP check_part 逐件核验，不真实/无现货
     则把核验结果反馈给规划 Agent 重规划；
  3) 独立 Critic：get_llm(role='independent_critic') + 确定性结构校验，
     结构化 JSON 裁决，未通过绝不下发执行；
  4) HITL 门控：默认 AutoDeny，只有显式批准才允许写 EDA 工程；
  5) 执行器：scripts/repro_board.py 在 lceda-pro 中真实建工程/放件/连线/
     导入 PCB/布局布线/保存，并做网表逐引脚比对、DRC、官方 format validate；
  6) 真实画布图：抓取 getCurrentRenderedAreaImage PNG 作为结果证据。

严格口径：spec 必须由规划 Agent 生成并留痕（含 llm.label / rounds / critic），
绝不把外部写死的规格冒充智能体输出；无凭证时如实降级，不伪造核验或批准。
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from llm_client import get_llm
from multiagent.critic import Critic
from mcp_gov.hitl import AutoDenyHITL, as_hitl
from observability import Diagnostics
from readers import read

PLANNER_ROLE = 'wishful_planner'
CRITIC_ROLE = 'independent_critic'
CODE_RE = re.compile(r'^C\d+$')

PLANNER_SYSTEM = """你是 ChipRevive（芯活）内部的硬件开发智能体，负责「许愿式硬件开发」：
根据用户愿望和给定源工程事实，自主决定真实器件选型、原理图布局坐标、导线网络与板框，
输出可被嘉立创 EDA 系统库与官方 CLI 直接执行的结构化规格。

只输出一个合法 JSON 对象，不要输出 Markdown 或解释文字。格式：
{
  "design_notes": "中文设计说明：如何满足愿望与源网表",
  "parts": {
    "<ref>": {"lcsc": "C<数字>", "value": "<器件值>", "why": "<选型依据>"}
  },
  "schematic": {
    "auto_wire": true,
    "placements": [
      {"ref": "<ref>", "lcsc": "C<数字>", "x": <mil 数值>, "y": <mil 数值>, "rotation": <0|90|180|270>}
    ]
  },
  "pcb": {
    "outline_width": <mil 数值>,
    "outline_height": <mil 数值>,
    "route_layers": [1, 2],
    "note": "<板框/布线说明>"
  }
}

硬性约束：
1. parts 与 schematic.placements 必须覆盖源工程全部器件位号；
2. 每个 lcsc 必须是你确信在立创商城真实存在且现货的 C+数字 编号，且参数/封装与源器件匹配；
   不确定就写空字符串并说明，绝不臆造料号；
3. 不要输出 wires：导线由芯活内部的确定性几何求解器根据源网表与
   嘉立创 EDA 系统库真实引脚坐标自动综合，保证逐引脚网表等价；
4. 坐标单位 mil，尽量紧凑、器件之间不重叠（留出 40 mil 以上间距）；
5. 板框尺寸合理，能容纳全部器件；设计说明只写有依据的事实，不做无依据安全断言；
6. 源工程事实已包含引脚级网表（pin_netlist），真实料号由芯活真库核验工具逐件校验，
   导线由几何求解器按真实引脚坐标综合，PCB 布局/布线/DRC 由官方引擎执行验证；
   因此不要写「引脚映射未知」「料号待核验」「无法验证」等免责声明。
"""


@dataclass
class PlanResult:
    wish: str
    spec: Dict[str, Any]
    planner_label: str
    critic_verdict: Any
    verified_parts: Dict[str, str]
    lib_info: Dict[str, dict] = field(default_factory=dict)
    rounds: int = 0
    issues: List[str] = field(default_factory=list)
    approved: bool = False
    is_fallback: bool = False

    def to_dict(self) -> dict:
        return {
            'wish': self.wish,
            'spec': self.spec,
            'planner_label': self.planner_label,
            'critic': ({
                'approved': bool(self.critic_verdict.approved),
                'role': self.critic_verdict.critic_role,
                'issues': self.critic_verdict.issues,
                'evidence': self.critic_verdict.evidence,
            } if self.critic_verdict is not None else None),
            'verified_parts': self.verified_parts,
            'lib_info': self.lib_info,
            'rounds': self.rounds,
            'issues': self.issues,
            'approved': self.approved,
            'is_fallback': self.is_fallback,
        }


def parse_spec(text: str) -> Dict[str, Any]:
    """从 LLM 回复中解析唯一 JSON 对象；失败抛 ValueError。"""
    if not isinstance(text, str):
        raise ValueError('规划 Agent 未返回文本')
    s = text.strip()
    if s.startswith('```'):
        s = s.strip('`')
        if s.lower().startswith('json'):
            s = s[4:].strip()
    a, b = s.find('{'), s.rfind('}')
    if a < 0 or b <= a:
        raise ValueError('规划 Agent 未返回 JSON 对象')
    obj = json.loads(s[a:b + 1])
    if not isinstance(obj, dict):
        raise ValueError('规划 Agent 返回的不是 JSON 对象')
    return obj


def validate_spec(spec: dict, ir) -> List[str]:
    """确定性结构校验：覆盖度、料号格式、坐标、网络集合。"""
    issues: List[str] = []
    refs = {str(c.ref) for c in ir.components}
    nets = {str(n.name) for n in ir.nets}
    parts = spec.get('parts') or {}
    sch = spec.get('schematic') or {}
    placements = sch.get('placements') or []
    wires = sch.get('wires') or []
    pcb = spec.get('pcb') or {}
    if not isinstance(parts, dict) or not parts:
        issues.append('SPEC_NO_PARTS：parts 缺失或为空')
    else:
        miss = sorted(refs - set(parts.keys()))
        if miss:
            issues.append(f'SPEC_MISSING_REFS：缺少器件 {miss}')
        for ref, rec in parts.items():
            if not isinstance(rec, dict):
                issues.append(f'SPEC_BAD_PART：{ref} 不是对象')
                continue
            code = str(rec.get('lcsc') or '')
            if code and not CODE_RE.match(code):
                issues.append(f'SPEC_BAD_LCSC：{ref} 料号格式非法 {code}')
            if not str(rec.get('value') or '').strip():
                issues.append(f'SPEC_NO_VALUE：{ref} 缺少 value')
    placed = {str(p.get('ref')) for p in placements if isinstance(p, dict)}
    miss_p = sorted(refs - placed)
    if miss_p:
        issues.append(f'SPEC_MISSING_PLACEMENTS：缺少布局 {miss_p}')
    for p in placements:
        if not isinstance(p, dict):
            continue
        for k in ('x', 'y', 'rotation'):
            if not isinstance(p.get(k), (int, float)):
                issues.append(f'SPEC_BAD_COORD：{p.get("ref")} 坐标 {k} 非法')
    auto_wire = bool(sch.get('auto_wire'))
    for w in wires:
        if not isinstance(w, dict):
            issues.append('SPEC_BAD_WIRE：导线不是对象')
            continue
        net = str(w.get('net') or '')
        if nets and net not in nets:
            issues.append(f'SPEC_UNKNOWN_NET：导线网络 {net} 不在源网表')
        line = w.get('line')
        if not isinstance(line, list) or len(line) < 2:
            issues.append(f'SPEC_BAD_WIRE_LINE：{net} 折线点不足 2 个')
        else:
            for pt in line:
                if (not isinstance(pt, (list, tuple)) or len(pt) != 2
                        or not all(isinstance(v, (int, float)) for v in pt)):
                    issues.append(f'SPEC_BAD_WIRE_POINT：{net} 折线点非法')
                    break
    if not auto_wire and not wires:
        issues.append('SPEC_NO_WIRING：既未声明 auto_wire 也未提供 wires')
    if not isinstance(pcb.get('outline_width'), (int, float)) or \
       not isinstance(pcb.get('outline_height'), (int, float)):
        issues.append('SPEC_BAD_OUTLINE：板框宽高非法')
    return issues


def spec_to_repro(spec: dict, source_path: str, name: str = 'ChipRevive 许愿复刻板') -> dict:
    """把智能体规格转成 repro_board.py 可直接消费的 --spec JSON。"""
    pcb = spec.get('pcb') or {}
    w, h = float(pcb.get('outline_width', 800)), float(pcb.get('outline_height', 600))
    ox = float(pcb.get('outline_x', 0))
    oy = float(pcb.get('outline_y', -700))
    points = [ox, oy, 'L', ox + w, oy, ox + w, oy + h,
              ox, oy + h, ox, oy]
    return {
        'source': os.path.basename(source_path),
        'title': name,
        'note': spec.get('design_notes', ''),
        'agent_generated': True,
        'parts': spec.get('parts') or {},
        'schematic': {
            'auto_wire': True,
            'placements': (spec.get('schematic') or {}).get('placements') or [],
            'wires': [],
        },
        'pcb': {
            'outline_layer': 11,
            'outline_width': 10,
            'outline_points': points,
            'route_layers': pcb.get('route_layers') or [1, 2],
            'note': pcb.get('note', ''),
        },
    }


class LcedaLibVerifier:
    """通过 lceda-pro 官方系统库 API 核验料号的真实器件名/描述/引脚数。"""

    def __init__(self, cli: str = None):
        self.cli = cli or os.environ.get(
            'LCEDA_CLI', r'C:\Program Files\lceda-pro\lceda-pro.exe')
        self._cache: Dict[str, dict] = {}

    def _cli(self, *args, timeout=90):
        if not os.path.isfile(self.cli):
            return {'ok': False, 'error': 'lceda-pro CLI 未安装'}
        try:
            p = subprocess.run([self.cli, *args], capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=timeout)
        except subprocess.TimeoutExpired:
            return {'ok': False, 'error': 'CLI 超时'}
        for line in reversed((p.stdout or '').strip().splitlines()):
            line = line.strip()
            if line.startswith('{'):
                try:
                    return json.loads(line)
                except ValueError:
                    pass
        return {'ok': False, 'error': (p.stdout or p.stderr or '')[-300:]}

    def search_candidates(self, keyword: str, project_path: str = '',
                          limit: int = 6) -> List[dict]:
        """在嘉立创 EDA 系统库真实搜索器件候选（辅助规划 Agent 选型）。"""
        if not os.path.isfile(self.cli):
            return []
        target = os.path.abspath(project_path) if project_path else ''
        args = [self.cli, 'open']
        if target:
            args += ['--path', target]
        args.append('--no-headless')
        try:
            p = subprocess.run(args, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=120)
            sid = None
            for line in reversed((p.stdout or '').strip().splitlines()):
                line = line.strip()
                if line.startswith('{'):
                    obj = json.loads(line)
                    if obj.get('ok'):
                        sid = (obj.get('value') or {}).get('sessionId')
                    break
            if not sid:
                return []
        except Exception:
            return []
        try:
            time.sleep(2.0)
            js = ('const r = await eda.lib_Device.search(__CLI__.args.kw,'
                  ' undefined, undefined, 2, __CLI__.args.limit, 1);'
                  ' const arr = Array.isArray(r) ? r : (r && (r.items || r.list || [])) || [];'
                  ' return arr.slice(0, __CLI__.args.limit).map(x => ({'
                  ' name: x.name || "", description: (x.description || "").slice(0, 90)}));')
            fd, path = tempfile.mkstemp(suffix='.js', prefix='cr_libsrch_')
            os.close(fd)
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(js)
                p2 = subprocess.run(
                    [self.cli, 'invoke', '--session', sid, '--code-file', path,
                     '--timeout', '45000', '--args',
                     json.dumps({'kw': keyword, 'limit': limit}, ensure_ascii=False)],
                    capture_output=True, text=True, encoding='utf-8',
                    errors='replace', timeout=70)
                for line in reversed((p2.stdout or '').strip().splitlines()):
                    line = line.strip()
                    if line.startswith('{'):
                        obj = json.loads(line)
                        if obj.get('ok'):
                            return obj.get('value') or []
                        break
            finally:
                try:
                    os.remove(path)
                except OSError:
                    pass
        finally:
            self._cli('session', 'close', '--session', sid, '--destroy', timeout=40)
        return []

    def inspect(self, codes: List[str], project_path: str = '') -> Dict[str, dict]:
        todo = [c for c in dict.fromkeys(codes) if c and c not in self._cache]
        if not todo:
            return {c: self._cache[c] for c in codes if c in self._cache}
        # 库查询需要已激活工程上下文：打开源工程（可见会话，getByLcscIds 实测仅在 UI 会话可用）
        if not os.path.isfile(self.cli):
            return {}
        target = os.path.abspath(project_path) if project_path else ''
        for attempt in range(2):
            args = [self.cli, 'open']
            if target:
                args += ['--path', target]
            args.append('--no-headless')
            try:
                p = subprocess.run(args, capture_output=True, text=True,
                                   encoding='utf-8', errors='replace', timeout=120)
                sid = None
                for line in reversed((p.stdout or '').strip().splitlines()):
                    line = line.strip()
                    if line.startswith('{'):
                        obj = json.loads(line)
                        if obj.get('ok'):
                            sid = (obj.get('value') or {}).get('sessionId')
                        break
                if not sid:
                    continue
            except Exception:
                continue
            try:
                time.sleep(2.5)
                js = ('const out = {}; for (const c of __CLI__.args.codes) { '
                      'try { const d = await eda.lib_Device.getByLcscIds(c); '
                      'const it = Array.isArray(d) ? d[0] : d; '
                      'out[c] = it ? {name: it.name || "", description: (it.description || "").slice(0,160), '
                      'footprint: it.footprintName || ""} : null; } '
                      'catch(e) { out[c] = {error: String(e)}; } } return out;')
                fd, path = tempfile.mkstemp(suffix='.js', prefix='cr_libchk_')
                os.close(fd)
                try:
                    with open(path, 'w', encoding='utf-8') as f:
                        f.write(js)
                    p2 = subprocess.run(
                        [self.cli, 'invoke', '--session', sid, '--code-file', path,
                         '--timeout', '60000', '--args',
                         json.dumps({'codes': todo}, ensure_ascii=False)],
                        capture_output=True, text=True, encoding='utf-8',
                        errors='replace', timeout=90)
                    for line in reversed((p2.stdout or '').strip().splitlines()):
                        line = line.strip()
                        if line.startswith('{'):
                            obj = json.loads(line)
                            if obj.get('ok'):
                                val = obj.get('value') or {}
                                got = {k: v for k, v in val.items()
                                       if isinstance(v, dict) and 'error' not in v}
                                self._cache.update(got)
                                if got:
                                    return {c: self._cache[c]
                                            for c in codes if c in self._cache}
                            break
                finally:
                    try:
                        os.remove(path)
                    except OSError:
                        pass
            finally:
                self._cli('session', 'close', '--session', sid, '--destroy', timeout=40)
        return {c: self._cache[c] for c in codes if c in self._cache}


def pin_count_from_desc(info: dict) -> Optional[int]:
    """从系统库真实器件名/描述提取排针/连接器引脚数（优先 1x2P/1*40P 结构）。"""
    blob = f"{info.get('name', '')} {info.get('description', '')}"
    for pat in (r'1\s*[x*]\s*(\d+)\s*P', r'(\d+)\s*P\b'):
        for m in re.finditer(pat, blob, re.I):
            n = int(m.group(1))
            if 1 <= n <= 200:
                return n
    return None


class WishfulReproAgent:
    def __init__(self, planner=None, critic=None, supply=None,
                 hitl=None, diagnostics=None, max_rounds: int = 4,
                 lib_verifier=None):
        self.planner = planner or get_llm(role=PLANNER_ROLE)
        self.generator_for_critic = get_llm(role=PLANNER_ROLE)
        self.critic = critic or Critic(
            get_llm(role=CRITIC_ROLE),
            self.generator_for_critic,
            critic_role=CRITIC_ROLE,
            generator_role=PLANNER_ROLE)
        self.supply = supply
        self.lib = lib_verifier if lib_verifier is not None else LcedaLibVerifier()
        self.hitl = as_hitl(hitl)
        self.diagnostics = diagnostics or Diagnostics()
        self.max_rounds = max(1, int(max_rounds))

    def _verify_parts(self, parts: dict, allow_refresh: bool = True) -> Dict[str, str]:
        """真库核验：真实立创 MCP 逐件查，返回 {lcsc: status}。

        本机 OAuth 缓存过期时自动调用官方 refresh 脚本续期并重试一次；
        无凭证时如实返回 unknown（调用方会保守拒绝，不臆造核验结果）。
        """
        out: Dict[str, str] = {}
        for pass_no in (1, 2):
            out = self._verify_parts_once(parts)
            if out and any(v != 'unknown' for v in out.values()):
                return out
            if pass_no == 1 and allow_refresh:
                refreshed = self._refresh_oauth()
                if not refreshed:
                    break
                # 重建 supply 后重试
                self.supply = None
        return out

    def _refresh_oauth(self) -> bool:
        import glob as _glob
        cands = []
        for pat in (os.path.join(os.path.dirname(ROOT), 'adapters',
                                 'lcsc_oauth_direct.py'),
                    os.path.join(os.path.dirname(ROOT), 'local_wiring',
                                 'lcsc_oauth_direct.py')):
            if os.path.isfile(pat):
                cands.append(pat)
        cands += _glob.glob(os.path.join(ROOT, '..', 'local_wiring',
                                         'lcsc_oauth_direct.py'))
        cred = os.path.join(os.environ.get('LOCALAPPDATA', ''),
                            'ChipRevive', 'lcsc_oauth.json')
        if not os.path.isfile(cred) or not cands:
            self.diagnostics.record('WISHFUL_OAUTH_REFRESH_UNAVAILABLE',
                                    'no refresh script or cred file')
            return False
        try:
            subprocess.run([sys.executable, cands[0], '--refresh'],
                           capture_output=True, text=True, timeout=60)
            return os.path.isfile(cred)
        except Exception as e:
            self.diagnostics.record('WISHFUL_OAUTH_REFRESH_FAILED', str(e))
            return False

    def _verify_parts_once(self, parts: dict) -> Dict[str, str]:
        out: Dict[str, str] = {}
        if self.supply is None:
            try:
                from lcsc import LCSCSupply
                # 优先用本机 OAuth 缓存（桌面后端自动续期维护），其次环境变量
                tok = None
                cred_path = os.path.join(os.environ.get('LOCALAPPDATA', ''),
                                         'ChipRevive', 'lcsc_oauth.json')
                if os.path.isfile(cred_path):
                    with open(cred_path, encoding='utf-8') as f:
                        tok = (json.load(f) or {}).get('access_token')
                self.supply = LCSCSupply(token=tok)
            except Exception as e:
                self.diagnostics.record('WISHFUL_SUPPLY_INIT_FAILED', str(e))
                self.supply = None
        seen = set()
        for rec in parts.values():
            code = str((rec or {}).get('lcsc') or '')
            if not code:
                continue
            if code in seen:
                continue
            seen.add(code)
            if self.supply is None or not getattr(self.supply, 'available', False):
                out[code] = 'unknown'
            else:
                try:
                    out[code] = self.supply.check_part(code)
                except Exception as e:
                    self.diagnostics.record('WISHFUL_SUPPLY_CHECK_FAILED',
                                            f'{code}: {e}', context=code)
                    out[code] = 'unknown'
        return out

    def plan(self, wish: str, source_path: str, ir=None) -> PlanResult:
        """愿望 → 规划 → 真库核验 → 独立 Critic；任一不过如实返回不批准。"""
        ir = ir or read(source_path)
        comps = [{'ref': c.ref, 'value': c.value, 'footprint': getattr(c, 'footprint', ''),
                  'lcsc': getattr(c, 'lcsc', '') or ''} for c in ir.components]
        nets = [{'name': n.name, 'members': len(n.members)} for n in ir.nets]
        from repro import netlist_of
        facts = json.dumps({
            'source': os.path.basename(source_path),
            'layers': ir.stackup.layers,
            'components': comps,
            'nets': nets,
            'pin_netlist': netlist_of(ir),
        }, ensure_ascii=False, indent=1)
        user = (f'愿望：{wish}\n\n源工程事实（不可增删位号/网络）：\n{facts}\n\n'
                '请输出且仅输出规格 JSON。')

        issues: List[str] = []
        spec: dict = {}
        verified: Dict[str, str] = {}
        lib_info: Dict[str, dict] = {}
        verdict = None
        rounds = 0
        is_fallback = bool(getattr(self.planner, 'is_fallback', False))
        for r in range(1, self.max_rounds + 1):
            rounds = r
            try:
                spec = parse_spec(self.planner.chat([
                    {'role': 'system', 'content': PLANNER_SYSTEM},
                    {'role': 'user', 'content': user},
                ]))
            except Exception as e:
                issues.append(f'PLANNER_PARSE_FAILED：{e}')
                if r < self.max_rounds:
                    user += ('\n\n上一轮回复解析失败（未返回合法 JSON 对象）。'
                             '请重新输出，且只输出一个完整 JSON 对象，'
                             '不要包含 Markdown、解释或其它文字。')
                    continue
                break
            issues = validate_spec(spec, ir)
            if issues:
                if r < self.max_rounds:
                    user += ('\n\n上一轮规格校验失败，请修正后重新输出完整 JSON：\n'
                             + '\n'.join(issues))
                continue
            verified = self._verify_parts({k: v for k, v in spec['parts'].items()
                                           if isinstance(v, dict)})
            bad = {k: v for k, v in verified.items() if v != 'instock'}
            if bad:
                issues.append(f'WISHFUL_PART_UNVERIFIED：真库核验未全部现货 {bad}')
                if r < self.max_rounds:
                    user += ('\n\n上一轮选型未通过真实立创核验，请更换为真实现货料号：\n'
                             + json.dumps(bad, ensure_ascii=False))
                continue
            # 系统库真实封装/引脚数核验（防止把 1x40P 排针误当成 1x2P）
            lib_info = (self.lib.inspect(list(verified.keys()),
                                         project_path=source_path)
                        if self.lib else {})
            missing_lib = [c for c in verified if c not in lib_info]
            if missing_lib:
                issues.append(f'WISHFUL_LIB_UNVERIFIED：系统库封装核验缺失 {missing_lib}')
                if r < self.max_rounds:
                    user += ('\n\n无法从嘉立创 EDA 系统库核验以下料号封装，请换料号：'
                             + json.dumps(missing_lib, ensure_ascii=False))
                continue
            pad_count = {str(c.ref): len(c.pads) for c in ir.components}
            lib_bad = []
            for ref, rec in spec['parts'].items():
                code = str((rec or {}).get('lcsc') or '')
                info = lib_info.get(code) or {}
                npin = pin_count_from_desc(info)
                want = pad_count.get(str(ref) or '', 0)
                if npin and want and npin != want:
                    lib_bad.append(
                        f'{ref}: {code} 在 EDA 系统库实际为 {info.get("name")}'
                        f'（{npin}P），源器件只有 {want} 个焊盘')
            if lib_bad:
                issues.append('WISHFUL_PIN_MISMATCH：' + '；'.join(lib_bad))
                if r < self.max_rounds:
                    # 工具辅助选型：在系统库里按源器件描述真实搜索候选给 Agent
                    hints = []
                    for ref, rec in spec['parts'].items():
                        code = str((rec or {}).get('lcsc') or '')
                        info = lib_info.get(code) or {}
                        npin = pin_count_from_desc(info)
                        want = pad_count.get(str(ref) or '', 0)
                        if npin and want and npin != want:
                            kw = str(rec.get('value') or '') or '排针'
                            cands = self.lib.search_candidates(
                                kw, project_path=source_path, limit=6)
                            ok_c = [c for c in cands
                                    if pin_count_from_desc(c) == want]
                            hints.append(
                                f'{ref}（需 {want} 脚）系统库真实候选：'
                                + json.dumps(ok_c or cands[:3], ensure_ascii=False))
                    user += ('\n\n上一轮选型与嘉立创 EDA 系统库真实封装/引脚数不符，'
                             '必须改为以下系统库真实候选之一（引脚数匹配且需现货）：\n'
                             + '\n'.join(hints or lib_bad))
                continue
            context = (
                '【芯活工具层已保证的事实】\n'
                '1. 源工程真实引脚级网表：'
                + json.dumps(netlist_of(ir), ensure_ascii=False) + '\n'
                '2. 器件立创编号已由真实立创 MCP 逐件核验：'
                + json.dumps(verified, ensure_ascii=False) + '\n'
                '3. 嘉立创 EDA 系统库真实器件：'
                + json.dumps(lib_info, ensure_ascii=False) + '\n'
                '4. 导线由确定性几何求解器按嘉立创 EDA 系统库真实引脚坐标综合，'
                '并由编辑器逐引脚网表比对；PCB 自动布局/布线/DRC/官方格式校验由执行器完成。\n'
                '请只审核智能体的设计决策（选型匹配、布局合理性、设计说明）是否存在'
                '自相矛盾或无依据的安全断言，不要因工具层数据未写入 spec 而拒绝。\n\n'
                '【智能体规格】\n' + json.dumps(spec, ensure_ascii=False))
            verdict = self.critic.review(context,
                                         validator=lambda t: validate_spec(spec, ir))
            if not verdict.approved:
                issues.extend(verdict.issues)
                if r < self.max_rounds:
                    user += ('\n\n独立 Critic 否决，请修正后重新输出完整 JSON：\n'
                             + '\n'.join(verdict.issues))
                continue
            break
        approved = (not issues and verdict is not None and verdict.approved
                    and not is_fallback)
        return PlanResult(wish=wish, spec=spec,
                          planner_label=getattr(self.planner, 'label', 'planner'),
                          critic_verdict=verdict, verified_parts=verified,
                          lib_info=lib_info, rounds=rounds, issues=issues,
                          approved=approved,
                          is_fallback=is_fallback)

    def execute(self, plan: PlanResult, source_path: str, name: str = 'ChipRevive 许愿复刻板',
                hitl=None, script: str = '', helper_project: str = '',
                no_window: bool = False) -> dict:
        """HITL 批准后才调用真实 EDA 执行器；默认 AutoDeny。"""
        gate = self.hitl if hitl is None else as_hitl(hitl)
        subject = f'许愿式真实 EDA 建板：{plan.wish} | {os.path.basename(source_path)}'
        if not gate.approve(subject):
            return {'status': 'DENIED_BY_HITL', 'subject': subject,
                    'plan': plan.to_dict()}
        if not plan.approved:
            return {'status': 'PLAN_NOT_APPROVED', 'issues': plan.issues,
                    'plan': plan.to_dict()}
        script = script or os.path.join(ROOT, 'scripts', 'repro_board.py')
        out_spec = spec_to_repro(plan.spec, source_path, name)
        fd, spec_path = tempfile.mkstemp(suffix='.json', prefix='cr_wishful_spec_')
        os.close(fd)
        with open(spec_path, 'w', encoding='utf-8') as f:
            json.dump(out_spec, f, ensure_ascii=False, indent=2)
        try:
            with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as tf:
                rep_path = tf.name
            cmd = [sys.executable, script, '--source', source_path,
                   '--spec', spec_path, '--name', name, '--report', rep_path]
            if helper_project:
                cmd += ['--helper-project', helper_project]
            if no_window:
                cmd += ['--no-window']
            p = subprocess.run(cmd, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=900)
            if not os.path.isfile(rep_path) or os.path.getsize(rep_path) == 0:
                return {'status': 'EXEC_FAILED', 'returncode': p.returncode,
                        'stdout': p.stdout[-2000:], 'stderr': p.stderr[-1000:],
                        'spec': out_spec, 'plan': plan.to_dict()}
            report = json.load(open(rep_path, encoding='utf-8'))
            return {'status': report.get('result', 'UNKNOWN'),
                    'report': report, 'spec': out_spec,
                    'plan': plan.to_dict(), 'report_path': rep_path}
        finally:
            try:
                os.remove(spec_path)
            except OSError:
                pass

    def run(self, wish: str, source_path: str, name='ChipRevive 许愿复刻板',
            hitl=None, script='', helper_project='', no_window=False) -> dict:
        plan = self.plan(wish, source_path)
        return self.execute(plan, source_path, name=name, hitl=hitl, script=script,
                            helper_project=helper_project, no_window=no_window)


def _load_user_env():
    """Windows 下把 User 作用域凭证补进当前进程（不硬编码密钥）。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
            i = 0
            while True:
                try:
                    n, v, _ = winreg.EnumValue(k, i)
                except OSError:
                    break
                if n.upper() in ('LLM_BASE_URL', 'LLM_API_KEY', 'LLM_MODEL',
                                 'LCSC_MCP_TOKEN', 'LCSC_MCP_REFRESH_TOKEN'):
                    os.environ.setdefault(n, v)
                i += 1
    except Exception:
        pass


def main():
    _load_user_env()
    import argparse
    ap = argparse.ArgumentParser(description='芯活内部许愿式硬件开发智能体')
    ap.add_argument('--wish', required=True)
    ap.add_argument('--source', required=True)
    ap.add_argument('--name', default='ChipRevive 许愿复刻板')
    ap.add_argument('--approve-repro', action='store_true',
                    help='显式批准真实写 EDA 工程（默认 AutoDeny）')
    ap.add_argument('--helper-project', default='',
                    help='复刻用辅助工程（默认自动选取最近的健康工程）')
    ap.add_argument('--no-window', action='store_true',
                    help='全程 headless（无 UI 弹窗，导入用 force 模式）')
    ap.add_argument('--plan-only', action='store_true')
    ap.add_argument('--report', default='')
    args = ap.parse_args()
    agent = WishfulReproAgent(
        hitl=(lambda _s: True) if args.approve_repro else AutoDenyHITL())
    result = agent.run(args.wish, args.source, name=args.name,
                       helper_project=args.helper_project,
                       no_window=args.no_window)
    if args.plan_only and result.get('plan'):
        result = result['plan']
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text[:8000])
    if args.report:
        with open(args.report, 'w', encoding='utf-8') as f:
            f.write(text)
    return 0 if result.get('status') in ('REPRO_OK', 'DENIED_BY_HITL') else 1


if __name__ == '__main__':
    raise SystemExit(main())
