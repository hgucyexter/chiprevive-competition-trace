"""步骤级模型路由（确定性、可注入多厂商配置）。

按步骤性质路由：
  - parse/compute（解析/计算）-> 确定性代码，不调 LLM（DETERMINISTIC 哨兵）；
  - diagnose/attribution/repair（诊断/归因/修复）-> 强模型；
  - final_review（最终复核）-> 独立强模型（与 generator 不同视角）。
模型以"角色键"标识，真实模型实例由本机按 LLM_* 注入；无凭证时各角色
回退到 Fallback，保证可跑且确定。
"""
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

# 步骤性质
PARSE, COMPUTE = 'parse', 'compute'
DIAGNOSE, ATTRIBUTE, REPAIR = 'diagnose', 'attribute', 'repair'
FINAL_REVIEW = 'final_review'

DETERMINISTIC = 'deterministic_code'   # 哨兵：纯代码，不调模型

# 步骤性质 -> 模型角色
DEFAULT_ROUTES = {
    PARSE: DETERMINISTIC,
    COMPUTE: DETERMINISTIC,
    DIAGNOSE: 'strong',
    ATTRIBUTE: 'strong',
    REPAIR: 'strong',
    FINAL_REVIEW: 'independent_critic',
}


@dataclass
class ModelRouter:
    routes: Dict[str, str] = field(default_factory=lambda: dict(DEFAULT_ROUTES))
    models: Dict[str, Any] = field(default_factory=dict)
    model_factory: Optional[Callable[[str], Any]] = None

    def route(self, step_kind: str) -> str:
        """返回该步骤应使用的模型角色键。"""
        if step_kind not in self.routes:
            raise KeyError(f"未知步骤性质：{step_kind}")
        return self.routes[step_kind]

    def model_for(self, step_kind: str) -> Any:
        """返回该步骤的模型实例；确定性步骤返回 None。"""
        role = self.route(step_kind)
        if role == DETERMINISTIC:
            return None
        if role in self.models:
            return self.models[role]
        if self.model_factory:
            instance = self.model_factory(role)
            self.models[role] = instance
            return instance
        raise KeyError(f"模型角色 {role} 未注入且无 model_factory")

    def is_deterministic(self, step_kind: str) -> bool:
        return self.route(step_kind) == DETERMINISTIC

    def step_kinds(self) -> List[str]:
        return list(self.routes)
