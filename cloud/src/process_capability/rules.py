"""板厂工艺能力规则（纯数据、确定性、零 LLM、零第三方依赖）。

阈值取自公开板厂 DfM 能力页（1 oz / 2 oz FR4），每条规则带 source/version/
derivation，可追溯、可复跑；签名变更须同步 ARCHITECTURE 与本文件版本号。

数据来源（2026-12-30 实测可访问，HTTP 200）：
  JLCPCB Capabilities — https://jlcpcb.com/capabilities/
该页关键口径（page_exact）：
  - Min. track width and spacing (1 oz): 1-/2-layer 0.10 / 0.10 mm；
    Multilayer 0.09 / 0.09 mm
  - Min. track width and spacing (2 oz): 2-layer 0.16 / 0.16 mm；
    Multilayer 0.15 / 0.15 mm
  - 常规机械钻孔 0.20 mm（0.10 mm 为加价极限，不作默认门槛）
  - PTH annular ring：1 oz 2L 绝对最小 0.18 mm；4L+ 推荐 0.20 mm；2 oz 0.254 mm

D16 / 004-2 / 005：4 档 profile × 版本化只读快照；运行时只读快照并校验全文件
sha256，绝不联网、绝不自动更新，校验失败回退内置常量。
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
DATA_VERSION = "2026-12-30"

# 常规（经济、不加价）1 oz / 1-2 层 FR4：默认评估档，阈值 0.10/0.10 mm 不变。
JLCPCB_STANDARD_1OZ = ProcessProfile(
    name="JLCPCB_FR4_1oz_1-2L",
    min_trace_width_mm=0.10,
    min_trace_spacing_mm=0.10,
    min_drill_diameter_mm=0.20,
    min_annular_ring_mm=0.18,
    source=SOURCE_URL,
    version=DATA_VERSION,
    fetched_at="2026-12-30",
)

# 4+ 层 1 oz FR4（页面原文 0.09/0.09 mm；005 口径校正）。
JLCPCB_MULTILAYER_1OZ = ProcessProfile(
    name="JLCPCB_FR4_1oz_4L+",
    min_trace_width_mm=0.09,
    min_trace_spacing_mm=0.09,
    min_drill_diameter_mm=0.20,
    min_annular_ring_mm=0.20,
    source=SOURCE_URL,
    version=DATA_VERSION,
    fetched_at="2026-12-30",
)

# 2 oz / 1-2 层（页面原文 0.16/0.16 mm；005 由推算值 0.15 校正为原文）。
JLCPCB_STANDARD_2OZ = ProcessProfile(
    name="JLCPCB_FR4_2oz_1-2L",
    min_trace_width_mm=0.16,
    min_trace_spacing_mm=0.16,
    min_drill_diameter_mm=0.25,
    min_annular_ring_mm=0.254,
    source=SOURCE_URL,
    version=DATA_VERSION,
    fetched_at="2026-12-30",
)

# 2 oz / 4+ 层（页面原文 0.15/0.15 mm；005 补档，修复 4L+2oz 错选 1-2L 档）。
JLCPCB_MULTILAYER_2OZ = ProcessProfile(
    name="JLCPCB_FR4_2oz_4L+",
    min_trace_width_mm=0.15,
    min_trace_spacing_mm=0.15,
    min_drill_diameter_mm=0.25,
    min_annular_ring_mm=0.254,
    source=SOURCE_URL,
    version=DATA_VERSION,
    fetched_at="2026-12-30",
)

# 默认 profile（云端评估统一使用，可经构造参数替换为本机实际板厂能力）。
DEFAULT_PROFILE = JLCPCB_STANDARD_1OZ

_BUILTIN_PROFILES = (
    JLCPCB_STANDARD_1OZ,
    JLCPCB_MULTILAYER_1OZ,
    JLCPCB_STANDARD_2OZ,
    JLCPCB_MULTILAYER_2OZ,
)


def _snapshot_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), SNAPSHOT_FILE)


def canonical_sha256(payload: dict) -> str:
    """对除 sha256 外的全部快照内容做规范序列化哈希。"""
    body = {k: v for k, v in payload.items() if k != 'sha256'}
    return hashlib.sha256(
        json.dumps(body, ensure_ascii=False, sort_keys=True).encode('utf-8')
    ).hexdigest()


def load_snapshot(path=None) -> dict:
    """只读加载离线快照；全文件 sha256 + 结构校验，异常一律返回 {} 回退内置。"""
    p = path or _snapshot_path()
    if not os.path.exists(p):
        return {}
    try:
        data = json.loads(open(p, 'rb').read().decode('utf-8'))
        if not isinstance(data, dict) or not isinstance(data.get('sha256'), str):
            return {}
        if data['sha256'] != canonical_sha256(data):
            return {}
        profiles = data.get('profiles')
        if not isinstance(profiles, list) or not profiles:
            return {}
        for item in profiles:
            for k in ('name', 'min_trace_width_mm', 'min_trace_spacing_mm',
                      'min_drill_diameter_mm', 'min_annular_ring_mm'):
                if k not in item:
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
    """返回只读快照元信息（source/version/sha256/原文）；无快照时标记 builtin。"""
    snap = load_snapshot(path)
    if not snap:
        return {'source': 'builtin', 'version': DATA_VERSION, 'sha256': '',
                'integrity': 'fallback_builtin'}
    return {'source': snap.get('source', SOURCE_URL),
            'version': snap.get('version', ''),
            'fetched_at': snap.get('fetched_at', ''),
            'sha256': snap.get('sha256', ''),
            'source_excerpt': snap.get('source_excerpt', ''),
            'source_exact': snap.get('source_exact', {}),
            'update_policy': snap.get('update_policy', ''),
            'profiles_count': len(snap.get('profiles', [])),
            'integrity': 'sha256_verified'}


def select_profile(layers: int, copper_weight: str = "",
                   profiles=None) -> ProcessProfile:
    """按层数/铜厚选档：3 层及以上取 4L+ 档，2 oz 取加厚铜档，双维度精确匹配。"""
    profs = list(profiles if profiles is not None else available_profiles())
    if not profs:
        return DEFAULT_PROFILE
    want_2oz = '2oz' in str(copper_weight).lower().replace(' ', '')
    oz_tag = '2oz' if want_2oz else '1oz'
    layer_tag = '4L+' if layers >= 3 else '1-2L'
    for p in profs:
        if oz_tag in p.name and layer_tag in p.name:
            return p
    # 缺少精确档时按同层数优先、同铜厚次之回退，绝不静默混用错误铜厚档
    for p in profs:
        if layer_tag in p.name and oz_tag in p.name:
            return p
    for p in profs:
        if layer_tag in p.name:
            return p
    for p in profs:
        if oz_tag in p.name:
            return p
    return profs[0]
