"""立创商城供应链封装。

把 MCP 工具结果归一为 instock / alt / eol / unknown 状态，输出 scoring
需要的 supply 映射。工具名不再写死猜测：首次使用时经 mcp_gov 用 list_tools
校准，未命中显式报错（无 names[0] 兜底）；单器件失败进诊断，不静默跳过。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcp_client import MCPClient, MCPError
from mcp_gov import (calibrate, ToolNotFoundError, validate_arguments,
                     find_tool, ArgumentValidationError)
from observability import Diagnostics

MCP_URL = 'https://agent.szlcsc.com/mcp'

# 历史猜测名仅作为校准的别名候选，不再直接当真实工具名调用（C6）。
# search_components 为线上 list_tools 的真实商品查询名，作为精确别名优先于
# 关键词匹配，避免 ('search', 'product') 误命中 search_channel_products。
LEGACY_SEARCH_ALIASES = ('search_components', 'search_product')
LEGACY_ALT_ALIASES = ('find_alternatives', 'find_alternative')

INSTOCK, ALT, EOL, UNKNOWN = 'instock', 'alt', 'eol', 'unknown'


class LCSCSupply:
    def __init__(self, token: str = None, url: str = MCP_URL,
                 diagnostics: Diagnostics = None):
        self.client = MCPClient(url, token=token)
        self._calibration = None
        self.diagnostics = diagnostics or Diagnostics()

    def available(self) -> bool:
        return bool(self.client.token)

    def _ensure_calibration(self):
        """用 list_tools 校准真实工具名（失败显式报错，不兜底）。"""
        if self._calibration is not None:
            return self._calibration
        tools = self.client.list_tools()
        try:
            self._calibration = calibrate(
                tools,
                search_aliases=LEGACY_SEARCH_ALIASES,
                search_keywords=('search', 'product'),
                alternative_aliases=LEGACY_ALT_ALIASES,
                alternative_keywords=('altern',))
        except ToolNotFoundError:
            raise
        return self._calibration

    def _status_from_product(self, info: dict) -> str:
        """根据商品查询结果判断状态；信息不足显式 unknown，不臆断 EOL（C8）。"""
        stock = info.get('stock', info.get('inventory'))
        has_stock_field = stock is not None
        try:
            stock = int(stock) if has_stock_field else 0
        except (TypeError, ValueError):
            stock = 0
        if has_stock_field and stock > 0:
            return INSTOCK
        if info.get('eol') or info.get('discontinued'):
            return EOL
        # 无现货字段且无 eol 标记：证据不足，显式 unknown（保守不计分但不冒充 EOL）
        return UNKNOWN

    def _validated_call(self, tool_name, arguments):
        tools = self.client.list_tools()
        tool = find_tool(tools, tool_name)
        schema = tool.get('inputSchema') if tool else None
        validate_arguments(schema, arguments, tool_name=tool_name)
        return self.client.call_tool(tool_name, arguments)

    @staticmethod
    def _decode_status(value):
        """线上 MCP 把 GBK 中文以 latin1 字节回传，还原后才是可读库存状态。"""
        if not isinstance(value, str):
            return ''
        try:
            return value.encode('latin1').decode('gbk')
        except (UnicodeEncodeError, UnicodeDecodeError):
            return value

    @staticmethod
    def _norm(text):
        return ''.join(str(text or '').lower().split()).replace('µ', 'u')

    @classmethod
    def _products(cls, info):
        """提取线上 search_components 的商品列表：result.searchResult.productRecordList[].productVO。"""
        if not isinstance(info, dict):
            return []
        res = info.get('result') or info
        sr = res.get('searchResult') if isinstance(res, dict) else None
        if isinstance(sr, dict):
            return [x.get('productVO', x) for x in (sr.get('productRecordList') or [])]
        return []

    @classmethod
    def _classify(cls, products, query):
        """严格口径判定（不凑绿、不臆断 EOL，C8）：

        instock：精确商品编号/型号命中且有现货；
        alt：仅同值/同系列模糊命中且有现货，需工程确认；
        unknown：无可靠匹配或无现货；证据不足绝不冒充 EOL。
        返回 (status, exact_product_code_or_None)。
        """
        if not products:
            return UNKNOWN, None
        q = cls._norm(query)
        exact = None
        for vo in products:
            code = vo.get('productCode') or ''
            model = vo.get('productModel') or ''
            name = vo.get('productName') or ''
            if (q.startswith('c') and cls._norm(code) == q) \
                    or cls._norm(model) == q or cls._norm(name) == q:
                exact = vo
                break
        vo = exact or products[0]
        status = cls._decode_status(vo.get('stockStatus', ''))
        in_stock = any(k in status for k in ('充足', '有货', '现货', '较少'))
        code = vo.get('productCode')
        code = code if isinstance(code, str) and code.startswith('C') else None
        if exact and in_stock:
            return INSTOCK, code
        if not in_stock:
            return UNKNOWN, code if exact else None
        return ALT, None

    def check_part(self, part_number: str) -> str:
        cal = self._ensure_calibration()
        result = self._validated_call(cal.search_tool,
                                     {'keyword': part_number, 'page_size': 5})
        info = self._extract_first(result)
        products = self._products(info)
        if products:
            status, code = self._classify(products, part_number)
        else:
            # 兼容旧的扁平商品结构（stock/inventory/eol/discontinued）
            status = self._status_from_product(info)
            code = info.get('productCode') if isinstance(info, dict) else None
            code = code if isinstance(code, str) and code.startswith('C') else None
        if status == UNKNOWN and cal.alternative_tool and code:
            # 线上 find_alternatives 必填 product_code（C 开头），不是 keyword
            alt = self._validated_call(cal.alternative_tool,
                                       {'product_code': code, 'limit': 5})
            alt_info = self._extract_first(alt)
            res = alt_info.get('result') or {} if isinstance(alt_info, dict) else {}
            if any(res.get(k) for k in ('domestic', 'internation', 'sameBrand')):
                return ALT
        return status

    @staticmethod
    def _extract_first(result):
        if not result:
            return {}
        if isinstance(result, dict):
            structured = result.get('structuredContent')
            if structured:
                return structured
            content = result.get('content')
            if isinstance(content, list) and content:
                text = content[0].get('text', '')
                try:
                    import json
                    return json.loads(text)
                except (ValueError, TypeError):
                    return {'raw': text}
            return result
        return {}

    def build_supply_map(self, ir) -> dict:
        """对工程中每个有编号的器件查状态，返回 {ref: status}。"""
        if not self.available():
            return {}
        mapping = {}
        for comp in ir.components:
            key = comp.lcsc or comp.value or comp.ref
            try:
                mapping[comp.ref] = self.check_part(key)
            except MCPError as exc:
                # 不再静默 continue（C9）：记录诊断，该器件不进映射
                self.diagnostics.record(
                    'LCSC_PART_QUERY_FAILED',
                    f'器件查询失败: {exc}', context=key)
            except (ArgumentValidationError, ToolNotFoundError) as exc:
                self.diagnostics.record(
                    'LCSC_GOVERNANCE_REJECTED',
                    f'调用被治理/校验拦截: {exc}', context=key)
        return mapping
