"""MCP 调用前参数校验（JSON Schema 子集，确定性、零第三方依赖）。

按 list_tools 返回的 inputSchema 做调用前校验，覆盖 MCP 工具常见约束：
required、type（string/number/integer/boolean/array/object）、enum、
数组 items、additionalProperties=false。非法参数抛 ArgumentValidationError
（ValueError 子类），不发起真实调用。
"""
from typing import Any, List, Optional


class ArgumentValidationError(ValueError):
    def __init__(self, message: str, tool: str = ""):
        super().__init__(message)
        self.tool = tool


_TYPE_CHECKS = {
    'string': lambda v: isinstance(v, str),
    'number': lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    'integer': lambda v: isinstance(v, int) and not isinstance(v, bool),
    'boolean': lambda v: isinstance(v, bool),
    'array': lambda v: isinstance(v, list),
    'object': lambda v: isinstance(v, dict),
}


def _check_type(value: Any, expected: str, path: str, errors: List[str]) -> None:
    check = _TYPE_CHECKS.get(expected)
    if check is None:
        return  # 未知类型不硬判，保持宽容
    if not check(value):
        errors.append(f'{path} 期望 {expected}，实际 {type(value).__name__}')


def _validate_value(value: Any, schema: dict, path: str,
                    errors: List[str]) -> None:
    if not isinstance(schema, dict):
        return
    if 'enum' in schema and value not in schema['enum']:
        errors.append(f'{path} 不在允许枚举 {schema["enum"]} 内')
    expected = schema.get('type')
    if isinstance(expected, list):
        if not any(_TYPE_CHECKS.get(t, lambda v: False)(value)
                   for t in expected):
            errors.append(f'{path} 期望类型之一 {expected}，'
                          f'实际 {type(value).__name__}')
    elif expected:
        _check_type(value, expected, path, errors)

    if expected == 'array' or isinstance(value, list):
        item_schema = schema.get('items')
        if isinstance(value, list) and isinstance(item_schema, dict):
            for i, item in enumerate(value):
                _validate_value(item, item_schema, f'{path}[{i}]', errors)

    if expected == 'object' or isinstance(value, dict):
        props = schema.get('properties', {})
        for key, sub in props.items():
            if key in value:
                _validate_value(value[key], sub, f'{path}.{key}', errors)
        if schema.get('additionalProperties') is False:
            extra = set(value) - set(props)
            if extra:
                errors.append(f'{path} 含未声明属性 {sorted(extra)}')


def validate_arguments(tool_schema: Optional[dict], arguments: Any,
                       tool_name: str = "") -> bool:
    """按 inputSchema 校验 arguments，合法返回 True，否则抛错。"""
    if not isinstance(arguments, dict):
        raise ArgumentValidationError(
            f'工具 {tool_name} 参数必须是 JSON 对象，实际 '
            f'{type(arguments).__name__}', tool_name)

    if not isinstance(tool_schema, dict):
        return True  # 无 schema 无法校验，宽容放行

    errors: List[str] = []
    for required in tool_schema.get('required', []):
        if required not in arguments:
            errors.append(f'缺少必填参数 {required}')

    props = tool_schema.get('properties', {})
    for key, value in arguments.items():
        if key in props:
            _validate_value(value, props[key], key, errors)
        elif tool_schema.get('additionalProperties') is False:
            errors.append(f'含未声明参数 {key}')

    if errors:
        raise ArgumentValidationError(
            f'工具 {tool_name} 参数校验失败：' + '；'.join(errors), tool_name)
    return True


def find_tool(tools: List[dict], name: str) -> Optional[dict]:
    """从 list_tools 结果中按名取工具描述。"""
    for tool in tools:
        if tool.get('name') == name:
            return tool
    return None
