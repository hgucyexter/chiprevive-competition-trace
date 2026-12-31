# -*- coding: utf-8 -*-
"""v1.8 许愿式硬件开发智能体离线测试（零网络、零第三方依赖）。"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from wishful_repro import (  # noqa: E402
    WishfulReproAgent, parse_spec, validate_spec, spec_to_repro,
    pin_count_from_desc, PlanResult,
)
from mcp_gov.hitl import AutoDenyHITL, CallbackHITL  # noqa: E402
from multiagent.critic import Critic  # noqa: E402
from readers import read  # noqa: E402

SAMPLE = os.path.join(ROOT, 'data', 'samples', 'demo_sensor.eprj3')
IR = read(SAMPLE)
CHECKS = []


def check(name, cond, extra=''):
    CHECKS.append((name, bool(cond), extra))
    print(('PASS ' if cond else 'FAIL ') + name + ((' | ' + str(extra)) if extra else ''))


GOOD = {
    'design_notes': 'R1/R2 10k 0603 分压，J1 1x2P 排针，保持 VCC/SIG/GND。',
    'parts': {
        'R1': {'lcsc': 'C25804', 'value': '10k', 'why': '0603 10kΩ 现货'},
        'R2': {'lcsc': 'C25804', 'value': '10k', 'why': '0603 10kΩ 现货'},
        'J1': {'lcsc': 'C124375', 'value': 'HDR2', 'why': '1x2P 2.54mm 排针'},
    },
    'schematic': {
        'auto_wire': True,
        'placements': [
            {'ref': 'R1', 'lcsc': 'C25804', 'x': 100, 'y': 100, 'rotation': 0},
            {'ref': 'R2', 'lcsc': 'C25804', 'x': 100, 'y': 0, 'rotation': 0},
            {'ref': 'J1', 'lcsc': 'C124375', 'x': 200, 'y': 50, 'rotation': 0},
        ],
    },
    'pcb': {'outline_width': 600, 'outline_height': 400,
            'route_layers': [1, 2], 'note': '双层板'},
}


class StubLLM:
    label = 'stub:planner'
    is_fallback = False

    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.calls = 0

    def chat(self, messages, temperature=0.2):
        p = self.payloads[min(self.calls, len(self.payloads) - 1)]
        self.calls += 1
        return p if isinstance(p, str) else json.dumps(p, ensure_ascii=False)


class StubCritic:
    def __init__(self, approved=True):
        self.calls = 0
        self.approved = approved

    def review(self, text, validator=None):
        self.calls += 1
        issues = list(validator(text) or []) if validator else []
        from multiagent.critic import CriticVerdict
        return CriticVerdict(self.approved and not issues, issues, 'independent_critic',
                             ['stub critic'])


class StubSupply:
    def available(self):
        return True

    def check_part(self, code):
        return 'instock' if code in ('C25804', 'C124375', 'C2337') else 'unknown'


class StubLib:
    def __init__(self, fail=False):
        self.fail = fail
        self.calls = 0

    def inspect(self, codes, project_path=''):
        self.calls += 1
        if self.fail:
            return {}
        return {
            'C25804': {'name': '0603WAF1002T5E', 'description': '10kΩ 0603'},
            'C124375': {'name': 'B-2100S02P-A110', 'description': '1x2P 2.54mm'},
            'C2337': {'name': '2.54-1*40P直针', 'description': '插针结构:1x40P'},
        }

    def search_candidates(self, keyword, project_path='', limit=6):
        return [{'name': 'B-2100S02P-A110', 'description': '1x2P 2.54mm 排针'}]


# 1) JSON 解析与结构校验
parsed = parse_spec('```json\n' + json.dumps(GOOD, ensure_ascii=False) + '\n```')
check('V18-1 parse_spec 兼容 markdown 代码块', parsed == GOOD)
check('V18-2 validate_spec 通过合法规格', validate_spec(GOOD, IR) == [])

bad = json.loads(json.dumps(GOOD))
bad['parts'].pop('R1')
bad['schematic']['placements'].pop(0)
bad['parts']['J1']['lcsc'] = 'NOT_A_CODE'
bad['schematic']['auto_wire'] = False
issues = validate_spec(bad, IR)
check('V18-3 validate_spec 抓缺位号/非法料号/无连线',
      any('MISSING_REFS' in x for x in issues)
      and any('BAD_LCSC' in x for x in issues)
      and any('NO_WIRING' in x for x in issues))

# 2) 规格转换（auto_wire 透传）
conv = spec_to_repro(GOOD, SAMPLE, '测试板')
check('V18-4 spec_to_repro 生成 auto_wire 与板框',
      conv['schematic']['auto_wire'] is True
      and conv['schematic']['wires'] == []
      and len(conv['pcb']['outline_points']) == 11
      and conv['agent_generated'] is True)

# 3) 系统库引脚数解析
check('V18-5 pin_count_from_desc 识别 1x2P/1x40P/S04P',
      pin_count_from_desc({'name': 'B-2100S02P-A110', 'description': '1x2P'}) == 2
      and pin_count_from_desc({'name': '2.54-1*40P直针'}) == 40
      and pin_count_from_desc({'name': 'B-2100S04P-A110'}) == 4)

# 4) 智能体规划：错误引脚数料号被拦并反馈重规划
agent = WishfulReproAgent(
    planner=StubLLM([
        dict(GOOD, parts=dict(GOOD['parts'],
                              J1={'lcsc': 'C2337', 'value': 'HDR2', 'why': '排针'})),
        GOOD,
    ]),
    critic=StubCritic(True), supply=StubSupply(), lib_verifier=StubLib(),
    max_rounds=3)
plan = agent.plan('复刻 demo_sensor', SAMPLE, ir=IR)
check('V18-6 错选 1x40P 被系统库引脚数核验拦下并反馈重规划',
      plan.approved and plan.rounds == 2
      and plan.spec['parts']['J1']['lcsc'] == 'C124375'
      and plan.verified_parts == {'C25804': 'instock', 'C124375': 'instock'},
      f'rounds={plan.rounds} j1={plan.spec["parts"]["J1"]["lcsc"]}')

# 5) 系统库核验失败必须保守拒绝（不臆造批准）
agent2 = WishfulReproAgent(
    planner=StubLLM([GOOD]), critic=StubCritic(True),
    supply=StubSupply(), lib_verifier=StubLib(fail=True), max_rounds=1)
plan2 = agent2.plan('复刻 demo_sensor', SAMPLE, ir=IR)
check('V18-7 系统库核验缺失时保守拒绝',
      not plan2.approved and any('WISHFUL_LIB_UNVERIFIED' in x for x in plan2.issues))

# 6) 回退 LLM 不得批准
agent3 = WishfulReproAgent(
    planner=StubLLM([GOOD]), critic=StubCritic(True),
    supply=StubSupply(), lib_verifier=StubLib(), max_rounds=1)
agent3.planner.is_fallback = True
plan3 = agent3.plan('复刻 demo_sensor', SAMPLE, ir=IR)
check('V18-8 回退 LLM 不批准真实建板', not plan3.approved and plan3.is_fallback)

# 7) HITL 默认拒绝，显式批准才放行
res_deny = agent.execute(plan, SAMPLE, hitl=AutoDenyHITL())
check('V18-9 HITL 默认 AutoDeny', res_deny['status'] == 'DENIED_BY_HITL')
res_no = agent.execute(plan2, SAMPLE, hitl=CallbackHITL(lambda _s: True))
check('V18-10 未批准方案即使 HITL 放行也不执行',
      res_no['status'] == 'PLAN_NOT_APPROVED')

# 8) 独立 Critic 否决时拒绝（不依赖 stub）
strict = Critic(StubLLM(['{"verdict":"reject","issues":"存在无依据断言","evidence":[]}']),
                StubLLM([GOOD]), critic_role='independent_critic',
                generator_role='wishful_planner')
agent4 = WishfulReproAgent(
    planner=StubLLM([GOOD]), critic=strict,
    supply=StubSupply(), lib_verifier=StubLib(), max_rounds=1)
plan4 = agent4.plan('复刻 demo_sensor', SAMPLE, ir=IR)
check('V18-11 独立 Critic 否决后不批准', not plan4.approved
      and any('无依据断言' in x for x in plan4.issues))

fails = [x for x in CHECKS if not x[1]]
print(f'\n{len(CHECKS) - len(fails)}/{len(CHECKS)} 通过')
sys.exit(1 if fails else 0)
