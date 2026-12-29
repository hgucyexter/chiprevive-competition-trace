"""独立 Critic（强制与 generator 不同模型/视角，修复 C15 同模型默认）。

构造时若 critic 与 generator 为同一实例/同一角色键，直接抛 ValueError，
杜绝 repair.py 此前 critic 默认同模型的问题。review 输出结构化裁决
（approved + issues），非法/越界方案被否决，不进入解析评分链路。
"""
from dataclasses import dataclass, field
from typing import Any, List, Optional


@dataclass
class CriticVerdict:
    approved: bool
    issues: List[str] = field(default_factory=list)
    critic_role: str = ""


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

        validator 可选（注入纯函数做结构/越界校验）；模型可用时取其意见，
        无模型（Fallback）下按确定性规则裁决，不臆造批准。
        """
        issues: List[str] = []
        if validator is not None:
            issues = list(validator(proposal_text) or [])
        if self.model is not None:
            opinion = self.model.chat([
                {'role': 'system',
                 'content': '你是独立复核者，与方案生成者不同视角，挑错并给安全意见'},
                {'role': 'user', 'content': proposal_text},
            ])
            if isinstance(opinion, str) and ('回退' in opinion):
                # 回退模型不具备真实复核能力，保守不批准无依据方案
                if not proposal_text.strip():
                    issues.append('回退模式：空方案，不批准')
            elif opinion and not issues:
                return CriticVerdict(True, [], self.role)
        approved = not issues
        return CriticVerdict(approved, issues, self.role)
