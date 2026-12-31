"""受治理 MCP 客户端：在 MCPClient 外叠加熔断/治理/校验/Token。

调用链 call_tool：
  熔断 guard -> 治理 permit（写工具门控+HITL）-> 参数校验 -> 真实调用
  -> 成功 record_success / 失败 record_failure 并上抛具体异常。
list_tools 结果可缓存并用于校准；不改变核心确定性模块的依赖方向。
"""
from typing import Any, List, Optional

from mcp_client import MCPClient, MCPError

from .circuit_breaker import CircuitBreaker
from .governance import ToolGovernance
from .hitl import HITL, as_hitl
from .validation import validate_arguments, find_tool


class GovernedMCPClient:
    def __init__(self, client: MCPClient, governance: ToolGovernance,
                 breaker: Optional[CircuitBreaker] = None,
                 token_provider=None):
        self.client = client
        self.governance = governance
        self.breaker = breaker or CircuitBreaker()
        self.token_provider = token_provider
        self._tools: Optional[List[dict]] = None

    def list_tools(self, refresh: bool = False) -> List[dict]:
        if self._tools is None or refresh:
            self._tools = self.client.list_tools()
        return self._tools

    def call_tool(self, name: str, arguments: dict) -> Any:
        # 1) 熔断
        self.breaker.guard()
        # 2) 治理（写工具门控 + HITL）
        self.governance.permit(name, arguments)
        # 3) 参数校验（按真实 inputSchema）
        tool = find_tool(self.list_tools(), name)
        schema = tool.get("inputSchema") if tool else None
        validate_arguments(schema, arguments, tool_name=name)
        # 4) 真实调用 + 熔断记账
        try:
            result = self.client.call_tool(name, arguments)
        except MCPError:
            self.breaker.record_failure()
            raise
        self.breaker.record_success()
        return result
