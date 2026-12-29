"""list_tools 校准：用真实工具名替换猜测常量，移除 names[0] 兜底。

拿到 token 后拉取 list_tools，按用途的别名/关键词匹配真实工具名；
未命中显式抛 ToolNotFoundError，绝不静默取第一个工具。校准结果可缓存，
并记录校准版本（工具数量），便于本机核对。
"""
from dataclasses import dataclass
from typing import List, Optional, Sequence


class ToolNotFoundError(RuntimeError):
    pass


@dataclass(frozen=True)
class ToolCalibration:
    search_tool: str
    alternative_tool: Optional[str]
    n_tools: int


def _match(tools: Sequence[str], exact: Optional[str],
           aliases: Sequence[str], keywords: Sequence[str]) -> Optional[str]:
    # 1) 精确名命中
    if exact and exact in tools:
        return exact
    # 2) 别名精确命中
    for alias in aliases:
        if alias in tools:
            return alias
    # 3) 关键词包含命中（小写匹配，确定性顺序）
    for name in tools:
        low = name.lower()
        if all(k in low for k in keywords):
            return name
    return None


def calibrate(tools: Sequence[dict],
              search_exact: Optional[str] = None,
              search_aliases: Sequence[str] = (),
              search_keywords: Sequence[str] = ("search", "product"),
              alternative_exact: Optional[str] = None,
              alternative_aliases: Sequence[str] = (),
              alternative_keywords: Sequence[str] = ("altern",)) -> ToolCalibration:
    """根据 list_tools 校准查询/替代工具名。"""
    names = [t.get("name") for t in tools if t.get("name")]
    search_tool = _match(names, search_exact, search_aliases, search_keywords)
    if search_tool is None:
        raise ToolNotFoundError(
            f"list_tools 中未找到商品查询工具（候选关键词 {search_keywords}），"
            f"实际工具：{names}；不得用 names[0] 兜底")
    alternative_tool = _match(names, alternative_exact, alternative_aliases,
                              alternative_keywords)
    return ToolCalibration(search_tool=search_tool,
                           alternative_tool=alternative_tool,
                           n_tools=len(names))
