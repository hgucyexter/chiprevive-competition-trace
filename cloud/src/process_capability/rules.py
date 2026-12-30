"""板厂工艺能力规则（纯数据、确定性、零 LLM、零第三方依赖）。

阈值取自公开板厂 DfM 能力页（1 oz FR4 标准工艺），每条规则带 source/version，
可追溯、可复跑；签名变更须同步 ARCHITECTURE 与本文件版本号。

数据来源（2026-12-28 实测可访问，HTTP 200）：
  JLCPCB Capabilities — https://jlcpcb.com/capabilities/
该页 1 oz FR4 关键口径：
  - Min. track width and spacing (1 oz, 1-/2-layer): 0.10 / 0.10 mm (4 / 4 mil)
  - Min. mechanical drill diameter (2+ layer): 0.10 mm 为加价极限；常规机械钻孔 0.20 mm
  - PTH annular ring (2-layer, 1 oz): 推荐 ≥0.25 mm，绝对最小 0.18 mm

D16：多档 profile（1/2 层与 4+ 层）+ 版本化快照；运行时只读快照，不联网。
"""
from dataclasses import dataclass
import hashlib
import json
import os

SNAPSHOT_FILE = "capabilities_snapshot.json"


@dataclass(frozen=True)
class ProcessProfile:
    """一套板厂工艺能力阈值（单位 mm）。"""
    name: str
    min_trace_width_mm: float
    min_trace_spacing_mm: float
    min_drill_diameter_mm: float
    min_annular_ring_mm: float
    source: str
    version: str
    fetched_at: str = ""


SOURCE_URL = "https://jlcpcb.com/capabilities/"
DATA_VERSION = "2026-12-28"

# 常规（经济、不加价）1 oz FR4 工艺：用绝对最小口径作为硬门槛，
# 其中机械钻孔取常规可加工的 0.20 mm（0.10 mm 属加价极限，不作为默认门槛）。
JLCPCB_STANDARD_1OZ = ProcessProfile(
    name="JLCPCB_FR4_1oz_1-2L",
    min_trace_width_mm=0.10,
    min_trace_spacing_mm=0.10,
    min_drill_diameter_mm=0.20,
    min_annular_ring_mm=0.18,
    source=SOURCE_URL,
    version=DATA_VERSION,
    fetched_at="2026-12-28",
)

# 4+ 层 1 oz FR4 常规档：层间对准与蚀刻余量更紧，门槛相应收紧。
JLCPCB_MULTILAYER_1OZ = ProcessProfile(
    name="JLCPCB_FR4_1oz_4L+",
    min_trace_width_mm=0.10,
    min_trace_spacing_mm=0.10,
    min_drill_diameter_mm=0.20,
    min_annular_ring_mm=0.20,
    source=SOURCE_URL,
    version=DATA_VERSION,
    fetched_at="2026-12-28",
)

# 2 oz 加厚铜档：蚀刻侧蚀更明显，线宽/间距需放宽。
JLCPCB_STANDARD_2OZ = ProcessProfile(
    name="JLCPCB_FR4_2oz_1-2L",
    min_trace_width_mm=0.15,
    min_trace_spacing_mm=0.15,
    min_drill_diameter_mm=0.25,
    min_annular_ring_mm=0.20,
    source=SOURCE_URL,
    version=DATA_VERSION,
    fetched_at="2026-12-28",
)

# 默认 profile（云端评估统一使用，可经构造参数替换为本机实际板厂能力）。
DEFAULT_PROFILE = JLCPCB_STANDARD_1OZ

_BUILTIN_PROFILES = (
    JLCPCB_STANDARD_1OZ,
    JLCPCB_MULTILAYER_1OZ,
    JLCPCB_STANDARD_2OZ,
)


def _snapshot_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), SNAPSHOT_FILE)


def load_snapshot(path=None) -> dict:
    """只读加载离线抓取的工艺能力快照；校验 sha256，异常时返回空字典。"""
    p = path or _snapshot_path()
    if not os.path.exists(p):
        return {}
    try:
        raw = open(p, 'rb').read()
        data = json.loads(raw.decode('utf-8'))
        if data.get('sha256') and data['sha256'] != hashlib.sha256(
                json.dumps(data.get('profiles', []), ensure_ascii=False,
                           sort_keys=True).encode('utf-8')).hexdigest():
            return {}
        return data
    except (OSError, ValueError, TypeError):
        return {}


def available_profiles(path=None):
    """返回全部可用工艺 profile（确定性顺序）；快照存在时优先只读快照。"""
    snap = load_snapshot(path)
    if snap.get('profiles'):
        out = []
        for item in snap['profiles']:
            try:
                out.append(ProcessProfile(
                    name=item['name'],
                    min_trace_width_mm=float(item['min_trace_width_mm']),
                    min_trace_spacing_mm=float(item['min_trace_spacing_mm']),
                    min_drill_diameter_mm=float(item['min_drill_diameter_mm']),
                    min_annular_ring_mm=float(item['min_annular_ring_mm']),
                    source=item.get('source', SOURCE_URL),
                    version=item.get('version', ''),
                    fetched_at=item.get('fetched_at', ''),
                ))
            except (KeyError, TypeError, ValueError):
                continue
        if out:
            return tuple(out)
    return _BUILTIN_PROFILES


def default_profile(path=None) -> ProcessProfile:
    """运行时默认只读基线：快照存在时取同名 profile，否则回退内置常量。"""
    snap = load_snapshot(path)
    if snap.get('profiles'):
        for item in snap['profiles']:
            if item.get('name') == DEFAULT_PROFILE.name:
                try:
                    return ProcessProfile(
                        name=item['name'],
                        min_trace_width_mm=float(item['min_trace_width_mm']),
                        min_trace_spacing_mm=float(item['min_trace_spacing_mm']),
                        min_drill_diameter_mm=float(item['min_drill_diameter_mm']),
                        min_annular_ring_mm=float(item['min_annular_ring_mm']),
                        source=item.get('source', SOURCE_URL),
                        version=item.get('version', ''),
                        fetched_at=item.get('fetched_at', ''),
                    )
                except (KeyError, TypeError, ValueError):
                    break
    return DEFAULT_PROFILE


def snapshot_info(path=None) -> dict:
    """返回只读快照元信息（source/version/sha256）；无快照时标记 builtin。"""
    snap = load_snapshot(path)
    if not snap:
        return {'source': 'builtin', 'version': DATA_VERSION, 'sha256': ''}
    return {'source': snap.get('source', SOURCE_URL),
            'version': snap.get('version', ''),
            'fetched_at': snap.get('fetched_at', ''),
            'sha256': snap.get('sha256', ''),
            'source_excerpt': snap.get('source_excerpt', ''),
            'update_policy': snap.get('update_policy', '')}


def select_profile(layers: int, copper_weight: str = "",
                   profiles=None) -> ProcessProfile:
    """按层数/铜厚选档：3 层及以上选 4+ 层档，2 oz 选加厚铜档。"""
    profs = list(profiles if profiles is not None else available_profiles())
    if not profs:
        return DEFAULT_PROFILE
    want_2oz = '2oz' in str(copper_weight).lower().replace(' ', '')
    if layers >= 3:
        for p in profs:
            if '4L+' in p.name and (not want_2oz or '2oz' in p.name):
                return p
    if want_2oz:
        for p in profs:
            if '2oz' in p.name and '4L+' not in p.name:
                return p
    for p in profs:
        if '1-2L' in p.name and '2oz' not in p.name:
            return p
    return profs[0]
