"""最小 MCP 客户端（标准库，JSON-RPC over HTTP，Bearer 鉴权）。

兼容 application/json 与 text/event-stream 两种响应。
token 从环境变量 LCSC_MCP_TOKEN 或显式参数读取；未配置时抛出明确异常。
"""
import json
import os
import urllib.request
import urllib.error


class MCPError(RuntimeError):
    pass


class MCPClient:
    def __init__(self, url: str, token: str = None,
                 protocol: str = '2024-11-05', timeout: int = 30):
        self.url = url
        self.token = token or os.environ.get('LCSC_MCP_TOKEN')
        self.protocol = protocol
        self.timeout = timeout
        self._id = 0
        self._ready = False

    def _next_id(self):
        self._id += 1
        return self._id

    def _post(self, payload: dict, expect_response: bool = True):
        data = json.dumps(payload).encode('utf-8')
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
        except urllib.error.HTTPError as e:
            detail = e.read().decode('utf-8', errors='ignore')
            raise MCPError(f'HTTP {e.code}: {detail}') from e

        if 'text/event-stream' in ctype:
            return self._parse_sse(body)
        return json.loads(body) if body else None

    @staticmethod
    def _parse_sse(body: str):
        for line in body.splitlines():
            if line.startswith('data:'):
                chunk = line[5:].strip()
                if chunk:
                    return json.loads(chunk)
        return None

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
