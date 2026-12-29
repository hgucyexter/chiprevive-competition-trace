"""OpenAI 兼容 LLM 客户端（标准库）+ 无 key 规则回退。

配置优先从环境变量读取：
  LLM_BASE_URL / LLM_API_KEY / LLM_MODEL
未配置 key 时使用 FallbackLLM，返回确定性模板，保证整条流水线可端到端跑通。
"""
import json
import os
import urllib.request
import urllib.error


class LLMError(RuntimeError):
    pass


class LLMClient:
    #: 能力标记：真实 LLM 非回退（替代类名字符串判定，修复 C3/C4）
    is_fallback = False

    def __init__(self, base_url: str, api_key: str, model: str,
                 timeout: int = 60, role: str = 'strong',
                 temperature: float = 0.2):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.role = role
        self.label = f'llm:{role}:{model}'
        self.default_temperature = temperature

    def chat(self, messages: list, temperature: float = None) -> str:
        temperature = self.default_temperature if temperature is None else temperature
        url = self.base_url + '/chat/completions'
        payload = json.dumps({
            'model': self.model,
            'messages': messages,
            'temperature': temperature,
        }).encode('utf-8')
        req = urllib.request.Request(url, data=payload, headers={
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.api_key}',
        })
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            raise LLMError(f'HTTP {e.code}: '
                           f'{e.read().decode("utf-8", "ignore")}') from e
        return data['choices'][0]['message']['content']


class FallbackLLM:
    """无 key 时的确定性回退：按任务标签返回模板，保证可演示、可测试。"""
    label = 'fallback'
    role = 'fallback'
    #: 能力标记：显式标明回退（替代类名字符串判定，修复 C3/C4）
    is_fallback = True

    def chat(self, messages: list, temperature: float = 0.2) -> str:
        blob = '\n'.join(m.get('content', '') for m in messages)
        if '文档' in blob or 'README' in blob:
            return ('【回退模式·待接入LLM】\n'
                    '本工程文档由规则回退生成，配置 LLM_API_KEY 后将输出完整自然语言文档。')
        if '修复' in blob or '提质' in blob:
            return json.dumps({'action': 'noop',
                               'reason': '回退模式：未配置LLM，不生成修改'},
                              ensure_ascii=False)
        return '【回退模式】未配置 LLM，请设置 LLM_API_KEY。'


def get_llm(role: str = None):
    """按角色构造独立 LLM 实例（D10 红蓝分离）；缺省角色为 strong。"""
    key = os.environ.get('LLM_API_KEY')
    base = os.environ.get('LLM_BASE_URL')
    model = os.environ.get('LLM_MODEL')
    if key and base and model:
        r = role or 'strong'
        # 独立 Critic 角色采用更低温度以稳定复核裁决
        temp = 0.0 if r == 'independent_critic' else 0.2
        return LLMClient(base, key, model, role=r, temperature=temp)
    return FallbackLLM()
