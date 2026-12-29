"""eprj3 格式层异常。

所有异常都继承 Eprj3Error，便于上层统一捕获；解析层不静默吞掉
结构性错误，也不把"无法解析"伪装成成功。
"""


class Eprj3Error(Exception):
    """eprj3 相关错误的基类。"""


class Eprj3FormatError(Eprj3Error):
    """记录流/单行不符合线格式（无法确定性解析）。

    :param line_no: 出错行号（从 1 起），无法定位时为 0。
    :param detail: 具体原因。
    """

    def __init__(self, detail: str, line_no: int = 0):
        self.line_no = line_no
        self.detail = detail
        prefix = f"第 {line_no} 行: " if line_no else ""
        super().__init__(prefix + detail)


class Eprj3ProjectError(Eprj3Error):
    """工程目录结构不合法（缺索引、扩展名未知、根目录不存在等）。"""
