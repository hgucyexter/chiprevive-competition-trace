"""MCP 治理包（M2）：校验 / 熔断 / 写工具门控 / Token / HITL / 校准。

公共 API：
  HITL / CallbackHITL / AutoDenyHITL / AutoApproveHITL / as_hitl
  ArgumentValidationError / validate_arguments / find_tool
  CircuitBreaker / BreakerOpenError
  ToolGovernance / GovernanceError / ToolCallSubject
  TokenProvider / EnvTokenProvider / StaticTokenProvider / TokenError
  ToolCalibration / ToolNotFoundError / calibrate
  GovernedMCPClient
"""
from .hitl import (HITL, CallbackHITL, AutoDenyHITL, AutoApproveHITL,
                   as_hitl)
from .validation import (ArgumentValidationError, validate_arguments,
                         find_tool)
from .circuit_breaker import CircuitBreaker, BreakerOpenError
from .governance import ToolGovernance, GovernanceError, ToolCallSubject
from .tokens import (TokenProvider, EnvTokenProvider, StaticTokenProvider,
                     TokenError)
from .calibration import ToolCalibration, ToolNotFoundError, calibrate
from .governed_client import GovernedMCPClient

__all__ = [
    "HITL", "CallbackHITL", "AutoDenyHITL", "AutoApproveHITL", "as_hitl",
    "ArgumentValidationError", "validate_arguments", "find_tool",
    "CircuitBreaker", "BreakerOpenError",
    "ToolGovernance", "GovernanceError", "ToolCallSubject",
    "TokenProvider", "EnvTokenProvider", "StaticTokenProvider", "TokenError",
    "ToolCalibration", "ToolNotFoundError", "calibrate",
    "GovernedMCPClient",
]
