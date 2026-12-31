"""ChipRevive 独立直连立创 MCP 的本地 OAuth 2.0 + PKCE 授权工具。

流程（纯标准库，不依赖第三方）：
  1. 读取 https://passport.jlc.com/.well-known/oauth-authorization-server 元数据
  2. 动态客户端注册（token_endpoint_auth_method=none，loopback redirect_uri）
  3. 生成 PKCE verifier / S256 challenge 与随机 state
  4. 起本地回环 HTTP 服务，打印浏览器授权 URL，等待回调
  5. 用 authorization_code + code_verifier 换 access_token / refresh_token
  6. token 只写入当前用户可读凭据文件与 User 作用域环境变量，绝不打印/落日志

用法：
  python local_wiring/lcsc_oauth_direct.py            # 首次授权
  python local_wiring/lcsc_oauth_direct.py --refresh  # 用 refresh_token 续期
"""
import argparse
import base64
import hashlib
import http.server
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

ISSUER = 'https://passport.jlc.com'
META_URL = ISSUER + '/.well-known/oauth-authorization-server'
REGISTER_URL = ISSUER + '/oauth/register'
CRED_DIR = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'ChipRevive')
CRED_FILE = os.path.join(CRED_DIR, 'lcsc_oauth.json')
SCOPE = 'mcp:invoke'
TIMEOUT = 600


def _http_json(url, payload=None, method=None):
    data = None
    headers = {'Accept': 'application/json'}
    if payload is not None:
        data = json.dumps(payload).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=headers,
                                 method=method or ('POST' if data else 'GET'))
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode('utf-8', errors='replace'))
    except urllib.error.HTTPError as e:
        detail = e.read().decode('utf-8', errors='replace')
        raise RuntimeError(f'HTTP {e.code}: {detail}') from e


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')


def _pkce():
    verifier = _b64url(secrets.token_bytes(48))
    challenge = _b64url(hashlib.sha256(verifier.encode('ascii')).digest())
    return verifier, challenge


def _free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def _save_credentials(cred: dict):
    os.makedirs(CRED_DIR, exist_ok=True)
    # Windows: 用 icacls 把目录与文件限制为当前用户，避免其他本地用户读取
    if os.name == 'nt':
        user = os.environ.get('USERNAME')
        if user:
            subprocess.run(['icacls', CRED_DIR, '/grant', f'{user}:F', '/inheritance:r'],
                           capture_output=True, check=False)
    fd = os.open(CRED_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(cred, f, ensure_ascii=False, indent=2)
    if os.name == 'nt':
        subprocess.run(['icacls', CRED_FILE, '/grant', f'{os.environ.get("USERNAME","")}:F',
                        '/inheritance:r'], capture_output=True, check=False)
    print(f'凭据文件（仅当前用户可读）: {CRED_FILE}')


def _load_credentials():
    if not os.path.exists(CRED_FILE):
        return None
    with open(CRED_FILE, encoding='utf-8') as f:
        return json.load(f)


def _set_user_env(name: str, value: str):
    if os.name != 'nt':
        print(f'请手动设置环境变量 {name}（当前非 Windows 平台）')
        return
    ps = (f"[Environment]::SetEnvironmentVariable('{name}', "
          f"[Runtime.InteropServices.Marshal]::PtrToStringBSTR("
          f"[Runtime.InteropServices.Marshal]::SecureStringToBSTR("
          f"(ConvertTo-SecureString -String $env:CHIPREVIVE_TMP_VAL -AsPlainText -Force))), 'User')")
    env = os.environ.copy()
    env['CHIPREVIVE_TMP_VAL'] = value
    p = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps],
                       env=env, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f'设置用户环境变量 {name} 失败: {p.stderr.strip()[:300]}')
    print(f'用户环境变量已注入: {name} (set={bool(value)})')


def _exchange(token_endpoint: str, payload: dict) -> dict:
    """OAuth token 端点要求 application/x-www-form-urlencoded。"""
    data = urllib.parse.urlencode(payload).encode('utf-8')
    req = urllib.request.Request(
        token_endpoint, data=data,
        headers={'Content-Type': 'application/x-www-form-urlencoded',
                 'Accept': 'application/json'},
        method='POST')
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode('utf-8', errors='replace'))
    except urllib.error.HTTPError as e:
        detail = e.read().decode('utf-8', errors='replace')
        raise RuntimeError(f'HTTP {e.code}: {detail}') from e


def do_authorize():
    meta = _http_json(META_URL)
    auth_endpoint = meta['authorization_endpoint']
    token_endpoint = meta['token_endpoint']
    reg_endpoint = meta['registration_endpoint']
    port = _free_port()
    redirect_uri = f'http://127.0.0.1:{port}/callback'

    client = _http_json(reg_endpoint, {
        'client_name': 'ChipRevive Local Direct',
        'redirect_uris': [redirect_uri],
        'grant_types': ['authorization_code', 'refresh_token'],
        'response_types': ['code'],
        'token_endpoint_auth_method': 'none',
    })
    client_id = client['client_id']
    verifier, challenge = _pkce()
    state = _b64url(secrets.token_bytes(24))

    result = {}
    done = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            if parsed.path != '/callback':
                self.send_response(404)
                self.end_headers()
                return
            if qs.get('state') != [state]:
                result['error'] = 'state mismatch'
                body = b'Authorization failed: state mismatch'
            elif qs.get('error'):
                result['error'] = qs['error'][0]
                body = ('Authorization failed: ' + result['error']).encode('utf-8')
            elif qs.get('code'):
                result['code'] = qs['code'][0]
                body = b'OK: ChipRevive authorization received. You can close this tab.'
            else:
                result['error'] = 'missing code'
                body = b'Authorization failed: missing code'
            self.send_response(200 if 'code' in result else 400)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            done.set()

        def log_message(self, *args):
            pass

    srv = http.server.ThreadingHTTPServer(('127.0.0.1', port), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    params = urllib.parse.urlencode({
        'response_type': 'code',
        'client_id': client_id,
        'redirect_uri': redirect_uri,
        'scope': SCOPE,
        'state': state,
        'code_challenge': challenge,
        'code_challenge_method': 'S256',
    })
    url = f'{auth_endpoint}?{params}'
    print('=== 请在浏览器打开以下授权 URL，登录立创商城账号并点击授权 ===', flush=True)
    print(url, flush=True)
    print(f'等待回调（最多 {TIMEOUT}s）...', flush=True)

    ok = done.wait(TIMEOUT)
    srv.shutdown()
    srv.server_close()
    if not ok:
        raise RuntimeError('授权等待超时')
    if result.get('error'):
        raise RuntimeError('授权被拒绝: ' + result['error'])

    token = _exchange(token_endpoint, {
        'grant_type': 'authorization_code',
        'code': result['code'],
        'redirect_uri': redirect_uri,
        'client_id': client_id,
        'code_verifier': verifier,
    })
    _persist_token(token, {'client_id': client_id, 'redirect_uri': redirect_uri,
                           'token_endpoint': token_endpoint})


def do_refresh():
    cred = _load_credentials()
    if not cred or not cred.get('refresh_token'):
        raise RuntimeError('无可用 refresh_token，请先执行首次授权')
    token = _exchange(cred['token_endpoint'], {
        'grant_type': 'refresh_token',
        'refresh_token': cred['refresh_token'],
        'client_id': cred['client_id'],
    })
    _persist_token(token, cred)


def _persist_token(token: dict, meta: dict):
    access = token.get('access_token')
    if not access:
        raise RuntimeError('授权服务器未返回 access_token: ' + json.dumps(token, ensure_ascii=False)[:300])
    merged = dict(meta)
    merged['token_type'] = token.get('token_type', 'Bearer')
    merged['scope'] = token.get('scope', SCOPE)
    merged['access_token'] = access
    if token.get('refresh_token'):
        merged['refresh_token'] = token['refresh_token']
    if token.get('expires_in'):
        merged['expires_at'] = time.time() + int(token['expires_in'])
    _save_credentials(merged)
    _set_user_env('LCSC_MCP_TOKEN', access)
    if merged.get('refresh_token'):
        _set_user_env('LCSC_MCP_REFRESH_TOKEN', merged['refresh_token'])
    print('授权完成：token 已注入当前用户环境变量（本脚本不回显 token 值）')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--refresh', action='store_true', help='使用 refresh_token 续期')
    args = ap.parse_args()
    try:
        do_refresh() if args.refresh else do_authorize()
    except Exception as e:
        print('ERROR:', e, file=sys.stderr)
        sys.exit(1)
