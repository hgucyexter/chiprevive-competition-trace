"""最小 MCP 客户端（标准库，JSON-RPC over HTTP，Bearer 鉴权，D19 满级）。

兼容 application/json 与 text/event-stream 两种响应。
token 从环境变量 LCSC_MCP_TOKEN 或显式参数读取；未配置时抛出明确异常。
D19：401 -> token_provider.refresh_token() -> 重试 1 次；429/5xx 指数退避；
SSE 聚合全部 data 事件后解析，不再因首个 data 截断长响应。
"""
import json
import os
import time
import urllib.request
import urllib.error


class MCPError(RuntimeError):
    pass


class MCPClient:
    def __init__(self, url: str, token: str = None,
                 protocol: str = '2024-11-05', timeout: int = 30,
                 max_retries: int = 3, backoff_base: float = 0.5,
                 clock=None, sleep=None, token_provider=None):
        self.url = url
        self.token = token or os.environ.get('LCSC_MCP_TOKEN')
        self.protocol = protocol
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self._clock = clock or time.monotonic
        self._sleep = sleep or time.sleep
        self.token_provider = token_provider
        self.refresh_count = 0
        self.backoffs = []
        self._id = 0
        self._ready = False

    def _next_id(self):
        self._id += 1
        return self._id

    def _post(self, payload: dict, expect_response: bool = True):
        data = json.dumps(payload).encode('utf-8')
        attempts = max(0, self.max_retries)
        refreshed = False
        for attempt in range(attempts + 1):
            headers = {
                'Content-Type': 'application/json',
                'Accept': 'application/json, text/event-stream',
            }
            if self.token:
                headers['Authorization'] = f'Bearer {self.token}'
            req = urllib.request.Request(self.url, data=data, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    ctype = resp.headers.get('Content-Type', '')
                    body = resp.read().decode('utf-8', errors='ignore')
                if 'text/event-stream' in ctype:
                    return self._parse_sse(body)
                return json.loads(body) if body else None
            except urllib.error.HTTPError as e:
                detail = e.read().decode('utf-8', errors='ignore')
                if e.code == 401 and not refreshed and self.token_provider is not None:
                    try:
                        self.token = self.token_provider.refresh_token()
                        self.refresh_count += 1
                        refreshed = True
                        continue
                    except Exception as exc:
                        raise MCPError(f'HTTP 401 且刷新失败: {exc}') from exc
                retryable = e.code == 429 or 500 <= e.code < 600
                if retryable and attempt < attempts:
                    delay = self.backoff_base * (2 ** attempt)
                    self.backoffs.append(round(delay, 4))
                    self._sleep(delay)
                    continue
                raise MCPError(f'HTTP {e.code}: {detail}') from e
            except urllib.error.URLError as e:
                if attempt < attempts:
                    delay = self.backoff_base * (2 ** attempt)
                    self.backoffs.append(round(delay, 4))
                    self._sleep(delay)
                    continue
                raise MCPError(f'网络错误: {e}') from e

    @staticmethod
    def _parse_sse(body: str):
        """聚合全部 data 事件：先逐块解析，单块不完整时拼接后解析。"""
        chunks = [line[5:].strip() for line in body.splitlines()
                  if line.startswith('data:') and line[5:].strip()]
        if not chunks:
            return None
        parsed = []
        for chunk in chunks:
            try:
                parsed.append(json.loads(chunk))
            except ValueError:
                continue
        if parsed:
            # 取最后一个带 id 或 result/error 的完整 JSON-RPC 响应
            for obj in reversed(parsed):
                if isinstance(obj, dict) and any(k in obj for k in ('id', 'result', 'error')):
                    return obj
            return parsed[-1]
        joined = '\n'.join(chunks)
        try:
            return json.loads(joined)
        except ValueError as exc:
            raise MCPError('SSE 响应无法解析为 JSON') from exc

    def initialize(self):
        if not self.token:
            raise MCPError(
                '未配置 MCP token：请在 https://passport.jlc.com 授权后，'
                '设置环境变量 LCSC_MCP_TOKEN（详见交接单）。')
        result = self._post({
            'jsonrpc': '2.0', 'id': self._next_id(),
            'method': 'initialize',
            'params': {'protocolVersion': self.protocol,
                       'capabilities': {},
                       'clientInfo': {'name': 'chiprevive', 'version': '0.1'}},
        })
        # 通知已就绪（无响应）
        self._post({'jsonrpc': '2.0',
                    'method': 'notifications/initialized',
                    'params': {}}, expect_response=False)
        self._ready = True
        return result

    def list_tools(self):
        if not self._ready:
            self.initialize()
        r = self._post({'jsonrpc': '2.0', 'id': self._next_id(),
                        'method': 'tools/list', 'params': {}})
        return r.get('result', {}).get('tools', []) if r else []

    def call_tool(self, name: str, arguments: dict):
        if not self._ready:
            self.initialize()
        r = self._post({'jsonrpc': '2.0', 'id': self._next_id(),
                        'method': 'tools/call',
                        'params': {'name': name, 'arguments': arguments}})
        if r and 'error' in r:
            raise MCPError(str(r['error']))
        return r.get('result') if r else None
