"""eprj3 几何与单位换算（确定性、仅标准库）。

官方口径（reference/format_skill/）：
  - PCB 域坐标/长度单位为 mil；原理图域为 0.01 inch。
  - 单多边形 path 是扁平数组：起点 x,y 后接 ``L/ARC/CARC/C`` 指令序列，
    也可整体为 ``["R", x,y,w,h,rot,cornerRadius]`` 或
    ``["CIRCLE", cx, cy, r]``。
BoardIR 统一使用毫米（mm），故这里负责 mil -> mm 与路径顶点提取。
"""
from typing import List, Sequence, Tuple

# 1 mil = 0.0254 mm
MIL_TO_MM = 0.0254
# 原理图 1 单位 = 0.01 inch
SCH_UNIT_TO_MM = 0.254


def mil_to_mm(value: float) -> float:
    return round(float(value) * MIL_TO_MM, 6)


def sch_unit_to_mm(value: float) -> float:
    """原理图坐标（0.01 inch）-> mm。"""
    return round(float(value) * SCH_UNIT_TO_MM, 6)


# 路径中出现的指令名
_LINE_CMDS = {"L"}
_ARC_CMDS = {"ARC", "CARC"}
_BEZIER_CMDS = {"C"}


def polygon_points(path: Sequence) -> List[Tuple[float, float]]:
    """提取单多边形 path 的全部顶点（mil），用于包围盒/板框。

    仅依赖指令名与参数位置，不做曲线离散化：
      - 直线 L：顺序取点；
      - 圆弧 ARC/CARC：取弧段终点（起点已在前文）；
      - 贝塞尔 C：取每段终点（包围盒可能略保守，不影响确定性）；
      - R / CIRCLE 形态：展开为包围盒四角/圆的极值点。
    无法识别的指令抛 ValueError，由上层转成格式错误，不静默忽略。
    """
    if not isinstance(path, (list, tuple)) or len(path) < 2:
        return []

    # 独立形态：矩形 / 圆
    if path and isinstance(path[0], str):
        kind = path[0]
        if kind == "R" and len(path) >= 5:
            x, y, w, h = (float(path[1]), float(path[2]),
                          float(path[3]), float(path[4]))
            return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        if kind == "CIRCLE" and len(path) >= 4:
            cx, cy, r = float(path[1]), float(path[2]), float(path[3])
            return [(cx - r, cy - r), (cx + r, cy - r),
                    (cx + r, cy + r), (cx - r, cy + r)]
        raise ValueError(f"未知的多边形独立形态: {kind}")

    points: List[Tuple[float, float]] = []
    try:
        points.append((float(path[0]), float(path[1])))
    except (TypeError, ValueError):
        raise ValueError("多边形起点必须是两个数字")

    i = 2
    n = len(path)
    while i < n:
        token = path[i]
        if not isinstance(token, str):
            raise ValueError(f"路径第 {i} 位应为指令名，实际为 {token!r}")
        cmd = token.upper()
        if cmd in _LINE_CMDS:
            i += 1
            # 收集到下一个指令名之前的所有 x,y 点
            while i < n and not isinstance(path[i], str):
                if i + 1 >= n:
                    raise ValueError("L 指令的坐标不成对")
                points.append((float(path[i]), float(path[i + 1])))
                i += 2
        elif cmd in _ARC_CMDS:
            # startX startY ARC angle endX endY
            if i + 3 >= n:
                raise ValueError("ARC/CARC 指令参数不足（需 angle,endX,endY）")
            points.append((float(path[i + 2]), float(path[i + 3])))
            i += 4
        elif cmd in _BEZIER_CMDS:
            # x1 y1 C x2 y2 x3 y3 x4 y4
            if i + 6 >= n:
                raise ValueError("C 指令参数不足（需 3 个控制点共 6 个数）")
            points.append((float(path[i + 6]), float(path[i + 7])))
            i += 8
        else:
            raise ValueError(f"未知的多边形路径指令: {token}")
    return points


def bbox_mm(path: Sequence) -> Tuple[float, float]:
    """由多边形路径计算板框宽高（mm）。

    返回 (width_mm, height_mm)；无法解析或无顶点时返回 (0.0, 0.0)。
    """
    pts = polygon_points(path)
    if not pts:
        return 0.0, 0.0
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    width = mil_to_mm(max(xs) - min(xs))
    height = mil_to_mm(max(ys) - min(ys))
    return width, height
