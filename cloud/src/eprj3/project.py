"""eprj3 工程文件夹发现（确定性、仅标准库）。

官方目录结构（CLI 指南）：
    MyBoard/
    ├── MyBoard.eprj3        # 工程索引与元数据
    ├── sch/<name>/<page>.esch2, <name>.ecfg, <name>.evar
    ├── pcb/<name>.epcb2
    └── panel/<name>.epan2
本模块只负责"找到并分类文件"，不解析内容。
"""
import os
from dataclasses import dataclass, field
from typing import List, Optional

from .errors import Eprj3ProjectError

# 扩展名 -> 文件种类
EXT_KIND = {
    ".eprj3": "index",
    ".epcb2": "pcb",
    ".esch2": "sch",
    ".ecfg": "config",
    ".evar": "var",
    ".epan2": "panel",
}


@dataclass
class ProjectFile:
    kind: str
    path: str
    name: str


@dataclass
class Eprj3Project:
    root: str
    name: str
    index_file: Optional[ProjectFile] = None
    pcb_files: List[ProjectFile] = field(default_factory=list)
    sch_files: List[ProjectFile] = field(default_factory=list)
    config_files: List[ProjectFile] = field(default_factory=list)
    var_files: List[ProjectFile] = field(default_factory=list)
    panel_files: List[ProjectFile] = field(default_factory=list)
    other_files: List[ProjectFile] = field(default_factory=list)

    def all_design_files(self) -> List[ProjectFile]:
        """需要解析记录流的文件（PCB + 原理图 + 面板）。"""
        return self.pcb_files + self.sch_files + self.panel_files


def discover(root: str) -> Eprj3Project:
    """发现并校验 .eprj3 工程目录。

    根目录名通常以 .eprj3 结尾；也接受普通目录（内含 *.eprj3 索引）。
    """
    if not os.path.isdir(root):
        raise Eprj3ProjectError(f"工程根目录不存在或不是目录: {root}")

    name = os.path.basename(root.rstrip(os.sep))
    project = Eprj3Project(root=os.path.abspath(root), name=name)

    for dirpath, _dirs, files in os.walk(root):
        for fname in sorted(files):
            ext = os.path.splitext(fname)[1].lower()
            full = os.path.join(dirpath, fname)
            kind = EXT_KIND.get(ext)
            pf = ProjectFile(kind=kind or "other", path=full,
                             name=os.path.splitext(fname)[0])
            if kind == "index":
                if project.index_file is not None:
                    raise Eprj3ProjectError(
                        f"存在多个 .eprj3 索引文件: {project.index_file.path}, {full}")
                project.index_file = pf
            elif kind == "pcb":
                project.pcb_files.append(pf)
            elif kind == "sch":
                project.sch_files.append(pf)
            elif kind == "config":
                project.config_files.append(pf)
            elif kind == "var":
                project.var_files.append(pf)
            elif kind == "panel":
                project.panel_files.append(pf)
            else:
                project.other_files.append(pf)

    if project.index_file is None and not root.endswith(".eprj3"):
        raise Eprj3ProjectError(
            f"目录中找不到 *.eprj3 工程索引文件: {root}")
    return project
