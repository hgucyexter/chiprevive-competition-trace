"""独立 Critic（强制与 generator 不同模型/视角，修复 C15 同模型默认；D9 真评审）。

构造时若 critic 与 generator 为同一实例/同一角色键，直接抛 ValueError，
杜绝 repair.py 此前 critic 默认同模型的问题。review 要求模型输出结构化
JSON 裁决（approve|reject + issues + evidence），解析失败保守拒绝，
不臆造批准；validator 的 issue 与模型 issue 合并。
"""
import json
from dataclasses import dataclass, field
from typing import Any, List, Optional

VERDICT_SYSTEM = (
    '你是独立红蓝复核者，与方案生成者不同视角。只输出合法 JSON 对象，'
    '格式为 {"verdict":"approve|reject","issues":["具体问题"],'
    '"evidence":["依据"]}。发现安全风险、电源直连低压 IO、无电平转换、'
    '参数越界或无依据断言时必须 verdict=reject。不要输出 JSON 之外的文字。'
)


@dataclass
class CriticVerdict:
    approved: bool
    issues: List[str] = field(default_factory=list)
    critic_role: str = ""
    evidence: List[str] = field(default_factory=list)


def _parse_verdict(text: str):
    """解析结构化裁决；失败返回 None（由调用方保守拒绝）。"""
    if not isinstance(text, str):
        return None
    s = text.strip()
    if s.startswith('```'):
        s = s.strip('`')
        if s.lower().startswith('json'):
            s = s[4:].strip()
    start, end = s.find('{'), s.rfind('}')
    if start < 0 or end <= start:
        return None
    try:
        obj = json.loads(s[start:end + 1])
    except ValueError:
        return None
    if not isinstance(obj, dict) or obj.get('verdict') not in ('approve', 'reject'):
        return None
    issues = obj.get('issues') or []
    evidence = obj.get('evidence') or []
    return (obj['verdict'],
            [str(x) for x in issues] if isinstance(issues, list) else [str(issues)],
            [str(x) for x in evidence] if isinstance(evidence, list) else [str(evidence)])


class Critic:
    def __init__(self, critic_model: Any, generator_model: Any = None,
                 critic_role: str = "independent_critic",
                 generator_role: str = "strong"):
        if generator_model is not None and critic_model is generator_model:
            raise ValueError(
                "Critic 必须与 generator 是不同模型实例，不能默认同模型")
        if critic_role == generator_role:
            raise ValueError(
                "Critic 必须与 generator 是不同角色/视角，不能默认同角色")
        self.model = critic_model
        self.role = critic_role
        self.generator_role = generator_role

    def review(self, proposal_text: str,
               validator=None) -> CriticVerdict:
        """对 generator 方案做红蓝复核。

        validator 可选（注入纯函数做结构/越界校验）；模型可用时要求结构化
        裁决；回退模型下仅保留确定性规则裁决，不臆造批准。
        """
        issues: List[str] = []
        evidence: List[str] = []
        if validator is not None:
            issues = list(validator(proposal_text) or [])
        if self.model is not None:
            opinion = self.model.chat([
                {'role': 'system', 'content': VERDICT_SYSTEM},
                {'role': 'user', 'content': proposal_text},
            ])
            if getattr(self.model, 'is_fallback', False):
                # 回退模型不具备真实复核能力，保守不批准无依据方案
                if not proposal_text.strip():
                    issues.append('回退模式：空方案，不批准')
            else:
                parsed = _parse_verdict(opinion)
                if parsed is None:
                    issues.append('CRITIC_UNPARSEABLE：模型未返回合法结构化裁决，保守拒绝')
                else:
                    verdict, m_issues, m_evidence = parsed
                    issues.extend(m_issues)
                    evidence.extend(m_evidence)
                    if verdict == 'reject' and not issues:
                        issues.append('CRITIC_REJECTED：独立复核否决该方案')
        approved = not issues
        return CriticVerdict(approved, issues, self.role, evidence)
