"""reader 工厂：按工程路径/格式选择对应 reader。"""
import os

from . import kicad_reader, eprj3_reader


def read(path) -> "BoardIR":
    if os.path.isdir(path) and path.endswith('.eprj3'):
        return eprj3_reader.read(path)
    if path.endswith('.kicad_pcb'):
        return kicad_reader.read(path)
    raise ValueError(f'暂不支持的工程格式: {path}')
