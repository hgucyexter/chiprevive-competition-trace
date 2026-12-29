"""Token 提供者抽象（OAuth，token 经注入、不入库、不硬编码）。

TokenProvider 暴露 get_token / refresh_token；refresh 所需的 refresh token
只从构造参数或环境变量读取，绝不写进源码或日志。云端先闭环接口与刷新
计数，本机接真实 OAuth 端点。
"""
import os
from abc import ABC, abstractmethod
from typing import Optional


class TokenError(RuntimeError):
    pass


class TokenProvider(ABC):
    """token 提供者契约。"""

    @abstractmethod
    def get_token(self) -> str:
        """返回当前有效 token；无 token 抛 TokenError。"""

    def refresh_token(self) -> str:
        """刷新并返回新 token；不支持刷新的实现抛 TokenError。"""
        raise TokenError("该 TokenProvider 不支持刷新")


class EnvTokenProvider(TokenProvider):
    """从环境变量读取 bearer token；刷新走可注入的 refresher。"""

    def __init__(self, env_var: str = "LCSC_MCP_TOKEN",
                 refresh_env_var: str = "LCSC_MCP_REFRESH_TOKEN",
                 refresher=None):
        self.env_var = env_var
        self.refresh_env_var = refresh_env_var
        self._refresher = refresher
        self.refresh_count = 0

    def get_token(self) -> str:
        token = os.environ.get(self.env_var)
        if not token:
            raise TokenError(
                f"未配置 token：请设置环境变量 {self.env_var}")
        return token

    def refresh_token(self) -> str:
        secret = os.environ.get(self.refresh_env_var)
        if self._refresher is None:
            raise TokenError(
                "未注入 OAuth refresher，无法刷新（本机接线项）")
        new_token = self._refresher(secret)
        if not new_token:
            raise TokenError("refresher 未返回有效 token")
        self.refresh_count += 1
        return new_token


class StaticTokenProvider(TokenProvider):
    """显式构造注入 token（测试/本机直传），不读环境、不落盘。"""

    def __init__(self, token: str, refresh_token_value: Optional[str] = None):
        if not token:
            raise TokenError("StaticTokenProvider 需要非空 token")
        self._token = token
        self._refresh = refresh_token_value
        self.refresh_count = 0

    def get_token(self) -> str:
        return self._token

    def refresh_token(self) -> str:
        if not self._refresh:
            raise TokenError("未提供可刷新 token")
        self.refresh_count += 1
        self._token = self._refresh
        return self._token
