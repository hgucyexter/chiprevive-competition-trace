"""ChipRevive 真复刻：把旧工程按网表在嘉立创EDA（lceda-pro）里重新造一块板。

做四件事（全部真实，经官方 CLI / 编辑器 API）：
  1. 读源工程（ChipRevive eprj3 reader）取网表与器件；
  2. 新建嘉立创EDA 工程 → 从系统库按立创编号取真实器件放置 →
     画真实导线（带网络名 VCC/SIG/GND）→ 编辑器网表与原工程逐引脚比对；
  3. 原理图导入 PCB → 画板框 → 自动布局 → 自动布线 → DRC；
  4. 关闭工程 → 对编辑器保存产物做 schema 补齐（官方校验器版本口径差）
     → 官方 format validate → 重开工程复核网表/DRC → 写报告。

用法：
  python scripts/repro_board.py --source data/samples/demo_sensor.eprj3 \
      --spec data/samples/demo_sensor.repro.json \
      --name "ChipRevive Repro Demo" --report /tmp/repro_report.json \
      [--copy-to D:/path/evidence] [--no-window]

前置：本机装有 lceda-pro（--lceda 或环境变量 LCEDA_CLI，或默认安装路径）。
注意：脚本会独占编辑器会话——开始时关闭现有 lceda-pro 会话，结束时保留
新复刻工程窗口供人工查看（--no-window 则用 headless）。
"""
import argparse
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from readers import read  # noqa: E402
import repro  # noqa: E402

DEFAULT_LCEDA = r"C:\Program Files\lceda-pro\lceda-pro.exe"


class Lceda:
    def __init__(self, exe: str):
        self.exe = exe
        self.tmp = tempfile.mkdtemp(prefix="cr_repro_")

    # ---------------- CLI -----------------
    def cli(self, *args, timeout=120):
        p = subprocess.run([self.exe, *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        for line in reversed(p.stdout.strip().splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    return json.loads(line)
                except ValueError:
                    pass
        return {"ok": False, "raw": p.stdout[-800:], "err": p.stderr[-500:]}

    def invoke(self, session: str, code: str, args=None, timeout=120000,
               background=False):
        fd, path = tempfile.mkstemp(suffix=".js", dir=self.tmp)
        os.close(fd)
        with open(path, "w", encoding="utf-8") as f:
            f.write(code)
        cmd = [self.exe, "invoke", "--session", session, "--code-file", path,
               "--timeout", str(timeout)]
        if args is not None:
            cmd += ["--args", json.dumps(args, ensure_ascii=False)]
        if background:
            return subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True,
                                    encoding="utf-8", errors="replace")
        p = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=timeout / 1000 + 30)
        self.last_raw = (p.stdout or "")[-4000:]
        self.last_err = (p.stderr or "")[-1500:]
        for line in reversed(p.stdout.strip().splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    return json.loads(line)
                except ValueError:
                    pass
        return {"ok": False, "raw": p.stdout[-800:], "err": p.stderr[-500:]}

    def value(self, session, code, args=None, timeout=120000):
        r = self.invoke(session, code, args, timeout)
        if not r.get("ok"):
            raise RuntimeError(f"invoke 失败：{json.dumps(r, ensure_ascii=False)[:500]}")
        return r.get("value")

    def sessions(self):
        return self.cli("session", "list").get("value") or []

    def close_all(self):
        for s in self.sessions():
            if s.get("status") == "alive":
                self.cli("session", "close", "--session", s["sessionId"], "--destroy")


# ---------------- Windows 对话框兜底（层未开启提示） ----------------
def _focus_window(word: str):
    """把 lceda-pro 编辑器窗口置前（后台窗口可能不激活工程文档）。"""
    try:
        u = ctypes.windll.user32
        found = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def cb(h, lp):
            if u.IsWindowVisible(h):
                n = u.GetWindowTextLengthW(h)
                if n:
                    b = ctypes.create_unicode_buffer(n + 1)
                    u.GetWindowTextW(h, b, n + 1)
                    if word in b.value:
                        found.append(h)
            return True

        u.EnumWindows(cb, 0)
        if found:
            u.ShowWindow(found[0], 3)
            u.SetForegroundWindow(found[0])
            return True
    except Exception:
        pass
    return False



class RECT(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long),
                ('r', ctypes.c_long), ('b', ctypes.c_long)]



def _win_click_confirm(project_word: str):
    """点掉 lceda-pro 的模态层警告弹窗（gdigrab+PIL 定位 + 点击后验证）。

    经验教训（实测）：
      - GetPixel 在 gdi32 且逐像素过慢；BitBlt 对 Electron GPU 合成窗口抓不全；
      - 弹窗是 Electron 内渲染（不是独立 Win32 窗口），主窗口 TOPMOST 会盖住它；
      - 注入点击对管理员进程受 UIPI 限制的说法不成立，真正原因是抓图通道。
    gdigrab 与 ffmpeg 截帧一致，配合 PIL 是可靠通道；点击后二次抓帧验证。
    """
    try:
        u = ctypes.windll.user32
        u.SetProcessDPIAware()
    except Exception:
        return False

    def enum(title_match):
        out = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def cb(h, lp):
            if u.IsWindowVisible(h):
                n = u.GetWindowTextLengthW(h)
                if n:
                    b = ctypes.create_unicode_buffer(n + 1)
                    u.GetWindowTextW(h, b, n + 1)
                    if title_match(b.value):
                        out.append(h)
            return True

        u.EnumWindows(cb, 0)
        return out

    mains = enum(lambda t: project_word in t)
    if not mains:
        return False
    h = mains[0]
    tmpdir = tempfile.mkdtemp(prefix='cr_confirm_')
    png = os.path.join(tmpdir, 'frame.png')
    try:
        # 关键：整个点击/验证期间保持 TOPMOST（否则其他应用窗口会盖住弹窗，
        # gdigrab 抓到的就是别的应用画面）；结束后才还原。
        u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x43)
        time.sleep(0.6)
        for _attempt in range(3):
            r = RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            box = (max(0, r.l + 300), max(0, r.t + 250),
                   max(0, r.l + 1650), max(0, r.t + 900))
            hit = None
            try:
                subprocess.run(
                    ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
                     '-f', 'gdigrab', '-draw_mouse', '0', '-i', 'desktop',
                     '-frames:v', '1', png],
                    capture_output=True, timeout=30)
                hit = _shot_center_blue_button(png, box)
            except Exception:
                hit = None
            if not hit:
                return False  # 屏幕上已无弹窗按钮
            x, y = hit
            u.SetCursorPos(int(x), int(y))
            time.sleep(0.2)
            u.mouse_event(0x0002, 0, 0, 0, 0)
            u.mouse_event(0x0004, 0, 0, 0, 0)
            time.sleep(1.5)
            # 验证：再抓一帧，按钮应已消失
            try:
                subprocess.run(
                    ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
                     '-f', 'gdigrab', '-draw_mouse', '0', '-i', 'desktop',
                     '-frames:v', '1', png],
                    capture_output=True, timeout=30)
                gone = _shot_center_blue_button(png, box) is None
            except Exception:
                gone = False
            if gone:
                return True
        return False
    finally:
        try:
            u.SetWindowPos(h, -2, 0, 0, 0, 0, 0x43)  # 还原非置顶
        except Exception:
            pass
        shutil.rmtree(tmpdir, ignore_errors=True)


def _wait_popen_with_dialog(proc, project_word, timeout=180):
    """等后台 invoke 结束；超过 8s 仍未结束则点一次层提示的确认按钮（最多 3 次）。"""
    t0 = time.time()
    clicks = 0
    while proc.poll() is None:
        el = time.time() - t0
        if el > timeout:
            proc.kill()
            return False
        if el > 8 + clicks * 8 and clicks < 3:
            _win_click_confirm(project_word)
            clicks += 1
            time.sleep(1.0)
        time.sleep(0.4)
    return True


def _poll_pcb_components(sid, lc, project_word, budget=90):
    """CLI invoke 回执不可信时，以编辑器真实状态为准：轮询 PCB 器件数。

    背景（v36 实测 2026-12-31）：importChanges 的层警告弹窗被点掉后，JS 在
    render 里继续完成导入（实测 PCB 器件数=3），但 CLI invoke 等待循环在
    120s 预算耗尽后放弃回执（REQUEST_TIMEOUT / "result will be discarded"）。
    因此判定导入是否完成不能依赖 CLI 回执，必须直接查询编辑器真实状态。
    返回器件数（>0 即导入成功），0 表示超时未完成。
    """
    t0 = time.time()
    js = ("const ids = await eda.pcb_PrimitiveComponent.getAllPrimitiveId(); "
          "return {count: (ids || []).length};")
    while time.time() - t0 < budget:
        try:
            r = lc.invoke(sid, js, timeout=30000)
            c = ((r.get("value") or {}).get("count")) or 0
            if c:
                return int(c)
        except Exception:
            pass
        _win_click_confirm(project_word)  # 兜底：弹窗可能再次出现
        time.sleep(4)
    return 0


# ---------------- JS 片段 ----------------
JS_ENSURE = r'''
const info = await eda.dmt_Project.getCurrentProjectInfo();
let data = info.data || [];
if (!data.some(b => b.schematic)) {
  await eda.dmt_Board.createBoard();
  await new Promise(r => setTimeout(r, 1500));
  data = (await eda.dmt_Project.getCurrentProjectInfo()).data || [];
}
const board = data.find(b => b.schematic);
const sch = board.schematic;
const page = (sch.page || [])[0];
const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
return {projectId: info.uuid, schematicName: sch.name, pageName: page.name,
        pageUuid: page.uuid, pcbs: pcbs.map(p => ({name: p.name, uuid: p.uuid}))};
'''

JS_PLACE = r'''
const base = {projectId: __CLI__.args.projectId, schematicName: __CLI__.args.schematicName, pageName: __CLI__.args.pageName};
const out = {parts: [], wires: []};
for (const p of __CLI__.args.placements) {
  const r = {ref: p.ref, lcsc: p.lcsc};
  try {
    const d = await eda.lib_Device.getByLcscIds(p.lcsc);
    const item = Array.isArray(d) ? d[0] : d;
    if (!item) { r.error = 'LCSC_NOT_IN_LIBRARY'; out.parts.push(r); continue; }
    r.device = item.name; r.libraryUuid = item.libraryUuid;
    r.manufacturer = item.manufacturer || '';
    r.description = (item.description || '').slice(0, 40);
    const a = await eda.sch_SourcePrimitiveComponent.add({...base, libraryUuid: item.libraryUuid, name: item.name,
      x: p.x, y: p.y, designator: p.ref, rotation: p.rotation || 0, mirror: false});
    r.ok = a.ok; r.primitiveId = a.ok ? a.value.primitiveId : null; r.error = a.ok ? null : a.error;
  } catch (e) { r.ok = false; r.error = String(e); }
  out.parts.push(r);
}
if (__CLI__.args.autoWire === true) {
  // 几何求解器：从真实系统库引脚坐标 + 源网表自动综合正交连线，
  // 不依赖 LLM 手画坐标（LLM 只做选型/布局/板框决策）。
  const netlist = __CLI__.args.netlist || {};
  const pinMap = {};
  if (__CLI__.args.pageUuid) {
    const tab = await eda.dmt_EditorControl.openDocument(__CLI__.args.pageUuid);
    try { await eda.dmt_EditorControl.waitForDocumentReady(tab); } catch (e) {}
    await new Promise(r => setTimeout(r, 500));
  }
  let all = [];
  for (let k = 0; k < 5; k++) {
    all = await eda.sch_PrimitiveComponent.getAll();
    if ((all || []).some(c => c.designator && (c.designator in netlist))) break;
    await new Promise(r => setTimeout(r, 1000));
  }
  out.pinCount = (all || []).length;
  for (const c of (all || [])) {
    const ref = c.designator;
    if (!ref || !(ref in netlist)) continue;
    const g = await eda.sch_SourcePin.getGeometry({...base, primitiveId: c.primitiveId});
    const mp = {};
    for (const p of ((g && g.ok && g.value) || [])) mp[String(p.pinNumber)] = {x: p.x, y: p.y};
    pinMap[ref] = mp;
  }
  out.pinMap = pinMap;
  const groups = {};
  for (const [ref, pmap] of Object.entries(netlist)) {
    for (const [pin, net] of Object.entries(pmap)) {
      const pt = (pinMap[ref] || {})[String(pin)];
      if (!pt || !net) continue;
      (groups[net] = groups[net] || []).push({ref, pin, x: pt.x, y: pt.y});
    }
  }
  const nets = Object.keys(groups).sort();
  const allPts = [].concat(...nets.map(n => groups[n]));
  for (let idx = 0; idx < nets.length; idx++) {
    const net = nets[idx];
    const pts = groups[net].sort((a, b) => a.x - b.x || a.y - b.y);
    if (pts.length < 2) return;
    const lines = [];
    const xs = new Set(pts.map(p => p.x));
    if (xs.size === 1) {
      lines.push([[pts[0].x, pts[0].y], [pts[pts.length - 1].x, pts[pts.length - 1].y]]);
    } else {
      const ys = pts.map(p => p.y);
      let busY = (idx % 2 === 0) ? Math.max(...ys) + 10 * (idx + 1)
                                  : Math.min(...ys) - 10 * (idx + 1);
      // 避开其他网络引脚所在的 y 通道
      for (let k = 0; k < 12; k++) {
        const clash = allPts.some(p => groups[net].indexOf(p) < 0 && Math.abs(p.y - busY) < 2);
        if (!clash) break;
        busY += (idx % 2 === 0) ? 10 : -10;
      }
      const first = pts[0], last = pts[pts.length - 1];
      lines.push([[first.x, first.y], [first.x, busY], [last.x, busY], [last.x, last.y]]);
      for (let i = 1; i < pts.length - 1; i++) {
        lines.push([[pts[i].x, pts[i].y], [pts[i].x, busY]]);
      }
    }
    for (const line of lines) {
      const r = {net, line, auto: true};
      try {
        const a = await eda.sch_SourcePrimitiveWire.add({...base, line, net});
        r.ok = a.ok; r.error = a.ok ? null : a.error;
      } catch (e) { r.ok = false; r.error = String(e); }
      out.wires.push(r);
    }
  }
} else {
  for (const w of __CLI__.args.wires) {
    const r = {net: w.net};
    try {
      const a = await eda.sch_SourcePrimitiveWire.add({...base, line: w.line, net: w.net});
      r.ok = a.ok; r.error = a.ok ? null : a.error;
    } catch (e) { r.ok = false; r.error = String(e); }
    out.wires.push(r);
  }
}
return out;
'''

JS_SCH_NET = r'''
const tab = await eda.dmt_EditorControl.openDocument(__CLI__.args.pageUuid);
const ready = await eda.dmt_EditorControl.waitForDocumentReady(tab);
await new Promise(r => setTimeout(r, 1200));
const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
const parts = {};
for (const [k, c] of Object.entries(nl.components || {})) {
  const d = (c.props || {}).Designator;
  const pins = {};
  for (const [pn, pi] of Object.entries(c.pinInfoMap || {})) pins[pn] = pi.net;
  parts[d] = {lcsc: (c.props || {})['Supplier Part'], value: (c.props || {}).Value, pins};
}
return {ready, parts};
'''

JS_PCB_IMPORT = r'''
const tab = await eda.dmt_EditorControl.openDocument(__CLI__.args.pcbUuid);
const ready = await eda.dmt_EditorControl.waitForDocumentReady(tab);
const act = await eda.dmt_EditorControl.activateDocument(tab);
try { await eda.pcb_Layer.setLayerVisible(71, true); } catch (e) {}
const ok = await eda.pcb_Document.importChanges(undefined, true);
await new Promise(r => setTimeout(r, 1000));
const ids = await eda.pcb_PrimitiveComponent.getAllPrimitiveId();
return {ready, act, imported: ok, componentCount: (ids || []).length};
'''

JS_PCB_BUILD = r'''
const out = {};
try {
  const polygon = eda.pcb_MathPolygon.createPolygon(__CLI__.args.outlinePoints);
  const pl = await eda.pcb_PrimitivePolyline.create('', __CLI__.args.outlineLayer, polygon, __CLI__.args.outlineWidth, false);
  out.outlineId = pl && pl.getState_PrimitiveId ? pl.getState_PrimitiveId() : null;
  out.outlineLayer = pl && pl.getState_Layer ? pl.getState_Layer() : null;
} catch (e) { out.outlineErr = String(e); }
try {
  const t0 = Date.now();
  out.layout = await eda.pcb_Document.autoLayout();
  out.layoutMs = Date.now() - t0;
} catch (e) { out.layoutErr = String(e); }
try {
  const t0 = Date.now();
  out.route = await eda.pcb_Document.autoRouting({layers: __CLI__.args.routeLayers, optimization: 1});
  out.routeMs = Date.now() - t0;
} catch (e) { out.routeErr = String(e); }
await new Promise(r => setTimeout(r, 600));
try { out.saved = await eda.pcb_Document.save(); } catch (e) { out.saveErr = String(e); }
// DRC 门禁：不通过则清空布线，以“完整度优先”重布（默认档可能留未连通的短线头）
const drcRound = async () => {
  const pass = await eda.pcb_Drc.check(true, false, false);
  await new Promise(r => setTimeout(r, 700));
  const res = await eda.pcb_Drc.getDrcResult();
  return {pass, state: res && res.state, totalCount: res && res.totalCount};
};
try {
  out.drc = await drcRound();
  out.retried = false;
  if (out.drc.state !== 'passed') {
    out.retried = true;
    await eda.pcb_Document.clearRouting('all');
    await new Promise(r => setTimeout(r, 500));
    out.route2 = await eda.pcb_Document.autoRouting({layers: __CLI__.args.routeLayers, optimization: 1});
    await new Promise(r => setTimeout(r, 500));
    out.saved = await eda.pcb_Document.save();
    out.drc = await drcRound();
  }
} catch (e) { out.drcErr = String(e); }
return out;
'''

JS_PCB_VERIFY = r'''
const out = {};
const ids = await eda.pcb_PrimitiveComponent.getAllPrimitiveId();
const comps = await eda.pcb_PrimitiveComponent.get(ids);
out.components = (comps || []).map(c => ({ref: c.getState_Designator(), x: Math.round(c.getState_X()),
  y: Math.round(c.getState_Y()), rotation: c.getState_Rotation(), layer: c.getState_Layer()}));
try {
  const lines = await eda.pcb_PrimitiveLine.getAll();
  out.tracks = (lines || []).map(l => ({net: l.getState_Net(), layer: l.getState_Layer(), width_mil: l.getState_LineWidth()}));
} catch (e) { out.tracksErr = String(e); }
try {
  const pass = await eda.pcb_Drc.check(true, false, false);
  await new Promise(r => setTimeout(r, 800));
  const res = await eda.pcb_Drc.getDrcResult();
  out.drc = {pass, state: res && res.state, totalCount: res && res.totalCount, failedItems: res && res.failedItems};
} catch (e) { out.drcErr = String(e); }
try { await eda.pcb_Document.zoomToBoardOutline(); } catch (e) {}
return out;
'''

JS_REOPEN_VERIFY = r'''
const out = {};
const info = await eda.dmt_Project.getCurrentProjectInfo();
let pageUuid = null, pcbUuid = null;
for (const b of (info.data || [])) {
  if (b.schematic && (b.schematic.page || [])[0]) pageUuid = b.schematic.page[0].uuid;
}
const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
for (const p of pcbs) if (p.name === 'PCB1') pcbUuid = p.uuid;
const tab = await eda.dmt_EditorControl.openDocument(pageUuid);
out.schReady = await eda.dmt_EditorControl.waitForDocumentReady(tab);
await new Promise(r => setTimeout(r, 1200));
const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
out.parts = {};
for (const [k, c] of Object.entries(nl.components || {})) {
  const d = (c.props || {}).Designator;
  const pins = {};
  for (const [pn, pi] of Object.entries(c.pinInfoMap || {})) pins[pn] = pi.net;
  out.parts[d] = {lcsc: (c.props || {})['Supplier Part'], value: (c.props || {}).Value, pins};
}
const tab2 = await eda.dmt_EditorControl.openDocument(pcbUuid);
out.pcbReady = await eda.dmt_EditorControl.waitForDocumentReady(tab2);
out.activated = await eda.dmt_EditorControl.activateDocument(tab2);
await new Promise(r => setTimeout(r, 800));
const ids = await eda.pcb_PrimitiveComponent.getAllPrimitiveId();
out.pcbComponentCount = (ids || []).length;
try {
  const pass = await eda.pcb_Drc.check(true, false, false);
  await new Promise(r => setTimeout(r, 800));
  const res = await eda.pcb_Drc.getDrcResult();
  out.drc = {pass, state: res && res.state, totalCount: res && res.totalCount, failedItems: res && res.failedItems};
} catch (e) { out.drcErr = String(e); }
try {
  const lines = await eda.pcb_PrimitiveLine.getAll();
  out.tracks = (lines || []).map(l => ({net: l.getState_Net(), layer: l.getState_Layer(), width_mil: l.getState_LineWidth()}));
} catch (e) {}
try { await eda.pcb_Document.zoomToBoardOutline(); } catch (e) {}
return out;
'''


def _window_shot(word: str, png: str):
    """把含 word 的 lceda 窗口置前并截取整屏（证据/视频素材用）。"""
    try:
        u = ctypes.windll.user32
        u.SetProcessDPIAware()
    except Exception:
        return False
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, lp):
        if u.IsWindowVisible(h):
            n = u.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(h, b, n + 1)
                if word in b.value:
                    found.append(h)
        return True

    u.EnumWindows(cb, 0)
    if not found:
        return False
    h = found[0]
    try:
        u.ShowWindow(h, 3)
        u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x43)
        k32 = ctypes.windll.kernel32
        fg = u.GetForegroundWindow()
        cur = k32.GetCurrentThreadId()
        fg_tid = u.GetWindowThreadProcessId(fg, None) if fg else 0
        tgt_tid = u.GetWindowThreadProcessId(h, None)
        if fg_tid and fg_tid != cur:
            u.AttachThreadInput(cur, fg_tid, True)
        if tgt_tid and tgt_tid != cur:
            u.AttachThreadInput(cur, tgt_tid, True)
        u.BringWindowToTop(h)
        u.SetForegroundWindow(h)
        u.SwitchToThisWindow(h, True)
        if tgt_tid and tgt_tid != cur:
            u.AttachThreadInput(cur, tgt_tid, False)
        if fg_tid and fg_tid != cur:
            u.AttachThreadInput(cur, fg_tid, False)
        time.sleep(1.0)
        os.makedirs(os.path.dirname(os.path.abspath(png)), exist_ok=True)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                        "-f", "gdigrab", "-draw_mouse", "0", "-i", "desktop",
                        "-frames:v", "1", png], timeout=30)
        u.SetWindowPos(h, -2, 0, 0, 0, 0, 0x43)
        return os.path.isfile(png)
    except Exception:
        return False


def _wait_project(lc: "Lceda", sid: str, timeout: float = 30.0):
    """尽力等待工程树加载；超时不阻断（实测 getCurrentProjectInfo 可能长期为
    undefined，但 createProject/网表等后续 API 均正常，不应据此中断）。"""
    code = ("try { const i = await eda.dmt_Project.getCurrentProjectInfo();"
            " return i ? {uuid: i.uuid, root: i.teamUuid, name: i.friendlyName} : null; }"
            " catch (e) { return {err: String(e)}; }")
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            v = lc.value(sid, code, timeout=20000)
        except Exception:
            v = None
        if isinstance(v, dict) and v.get("uuid"):
            return v
        time.sleep(0.8)
    return None


def validate_file(lc: Lceda, path: str):
    r = lc.cli("format", "validate", "--file", path, timeout=60)
    v = r.get("value", {}) if isinstance(r, dict) else {}
    problems = v.get("problems") or []
    errs = [p for p in problems if p.get("severity") == "error"]
    return {"ok": bool(v.get("ok")), "summary": v.get("summary", {}),
            "errors": [f"{p.get('field')}: {p.get('message')}" for p in errs][:12]}


def _project_folder(root, friendly):
    p = os.path.join(root, friendly)
    if os.path.isdir(p):
        return p
    cands = [os.path.join(root, d) for d in os.listdir(root)
             if d.startswith(friendly)]
    return max(cands, key=os.path.getmtime) if cands else None


def run(args):
    lc = Lceda(args.lceda)
    spec = json.load(open(args.spec, encoding="utf-8"))
    src_ir = read(args.source)
    expected = repro.netlist_of(src_ir)
    log = {"source": os.path.abspath(args.source), "spec": os.path.abspath(args.spec),
           "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    say = lambda s: print(time.strftime('[%H:%M:%S] ') + s, flush=True)

    say("== ChipRevive 真复刻：%s -> 嘉立创EDA ==============" % os.path.basename(args.source))
    say("[1/9] 读源工程（ChipRevive eprj3 reader）")
    say("      器件 %d、有网络的引脚 %d、网络 %d（布局前，源工程无文档/无料号）" % (
        len(expected), sum(len(v) for v in expected.values()),
        len({n for v in expected.values() for n in v.values()})))

    # ---------- 新建工程 ----------
    say("[2/9] 新建嘉立创EDA工程：%s" % args.name)
    # 先从当前会话推出工程根目录（lceda-pro 的 projects 根），并保留一个已有工程
    # 作为“辅助会话”——createProject 需要在有当前工程的会话里调用。
    helper_path = args.helper_project or ""
    # 显式 helper 时 root 直接取其父目录（sessions 里可能残留相对 path 的会话）
    root = args.projects_root or (
        os.path.dirname(os.path.abspath(helper_path)) if helper_path else "")
    for s in lc.sessions():
        p = s.get("path") or ""
        if p and os.path.isdir(p):
            ap = os.path.abspath(p)  # 会话 path 可能是相对路径（CLI 相对 cwd）
            helper_path = helper_path or ap
            root = root or os.path.dirname(ap)
            break
    # root 必须真的是 projects 根（含 .eprj3 子目录），否则回落默认候选
    if root and not any(d.endswith(".eprj3") for d in os.listdir(root)
                        if os.path.isdir(os.path.join(root, d))):
        root = ""
    if not root:
        for cand in (os.path.join(os.path.expanduser("~"), "Documents",
                                  "LCEDA-Pro", "projects"),
                     r"D:\迁移\文档\LCEDA-Pro\projects"):
            if os.path.isdir(cand):
                root = cand
                break
    if not helper_path and os.path.isdir(root or ""):
        cands = [os.path.join(root, d) for d in os.listdir(root)
                 if d.endswith(".eprj3")]
        # 跳过许愿式建板的中间残骸工程（导入中断时可能未就绪）
        healthy = [c for c in cands if "许愿式复刻板" not in os.path.basename(c)]
        cands = healthy or cands
        if cands:
            helper_path = max(cands, key=os.path.getmtime)
    if not root or not helper_path:
        raise RuntimeError("找不到 lceda-pro 工程根目录/辅助工程，请用 --projects-root/--helper-project 指定")
    # 冷启动 EDA 服务：温启动下新建工程的目录落盘可能延迟数分钟（实测），
    # taskkill/stop 后的首次 createProject 则在 ~10s 内落盘
    pre = set(os.listdir(root))  # 必须在 open 之前采样：工程目录常随 open 落盘
    say("      projects 根：%s" % root)
    try:
        lc.cli("stop", timeout=30)
        time.sleep(3)
    except Exception:
        pass
    lc.close_all()
    time.sleep(0.8)
    r = lc.cli("open", "--path", helper_path,
               *(["--headless"] if args.no_window else ["--no-headless"]),
               timeout=90)
    if not r.get("ok"):
        raise RuntimeError("无法打开辅助会话：%s" % json.dumps(r)[:300])
    # Electron 后台窗口会被节流（写盘/渲染挂起）：把 EDA 窗口拉到前台再继续
    _focus_window('嘉立创EDA')
    helper = r["value"]["sessionId"]
    _wait_project(lc, helper)
    # 注意：工程目录常在 open/wait 期间就已落盘（=工程树加载完成时刻），
    # 因此 pre 必须在 open helper 之前采样（见下方），且先检查"已存在"再创建。
    pre_check = [d for d in os.listdir(root)
                 if d not in pre and d.startswith(args.name.split(" ")[0])]
    folder = None
    if pre_check:
        folder = os.path.join(root, pre_check[0])
        say("      工程目录已随会话打开落盘：%s" % os.path.basename(folder))
    if not folder:
        created = lc.value(helper, """
const name = __CLI__.args.friendly;
const pid = await eda.dmt_Project.createProject(name, __CLI__.args.pname, undefined, undefined, __CLI__.args.desc);
return {pid};
""", {"friendly": args.name, "pname": args.project_name,
      "desc": "ChipRevive 真复刻：由旧工程按网表重建（自动生成，勿手改）"})
    time.sleep(1.5)
    exact = os.path.join(root, args.name)
    exact_eprj3 = os.path.join(root, args.name + '.eprj3')
    for k in range(240):
        if folder:
            break
        if os.path.isdir(exact):
            folder = exact
            break
        if os.path.isdir(exact_eprj3):
            folder = exact_eprj3
            break
        new = [d for d in os.listdir(root) if d not in pre]
        if new:
            folder = os.path.join(root, new[0])
            break
        if k % 10 == 9:
            _focus_window('嘉立创EDA')  # 防后台节流挂起
            say('      等待工程目录落盘… %ds' % int(k / 2))
        time.sleep(0.5)
    if not folder:
        folder = _project_folder(root, args.name)
    if not folder:
        # 目录可能延迟落盘且不带 .eprj3 后缀：再宽限一轮并按前缀匹配
        for _ in range(30):
            new = [d for d in os.listdir(root)
                   if d not in pre and d.startswith(args.name.split(" ")[0])]
            if new:
                folder = os.path.join(root, new[0])
                break
            time.sleep(0.5)
    if not folder:
        raise RuntimeError("找不到新建的工程目录：%s" % args.name)
    lc.cli("session", "close", "--session", helper, "--destroy")
    time.sleep(1.0)
    if not folder.endswith(".eprj3"):
        target = folder + ".eprj3"
        os.rename(folder, target)
        folder = target
    log["project_dir"] = folder
    say("      工程目录 %s" % folder)

    # ---------- 打开新工程 ----------
    say("[3/9] 打开工程并确认图页/PCB 文档")
    r = lc.cli("open", "--path", folder,
               *( ["--headless"] if args.no_window else ["--no-headless"] ), timeout=90)
    if not r.get("ok"):
        raise RuntimeError("打开新工程失败：%s" % json.dumps(r)[:300])
    sid = r["value"]["sessionId"]
    _wait_project(lc, sid)
    time.sleep(1.0)
    # JS_ENSURE 加重试（v37 教训 2026-12-31）：冷启动后打开刚落盘的工程时
    # render 偶发未就绪，同步 invoke 可能 120s 超时（UNKNOWN_OR_STILL_RUNNING）。
    # 缩短单次预算快速失败，重试期间点弹窗兜底；JS 在 render 里若已完成挂起
    # 队列会自动恢复，后续重试通常秒回。
    meta = None
    for attempt in range(4):
        try:
            meta = lc.value(sid, JS_ENSURE, timeout=60000)
            break
        except RuntimeError as e:
            say("      ensure 第 %d 次未获回执（%s）-> 弹窗兜底 + 重试"
                % (attempt + 1, str(e)[:90]))
            _win_click_confirm(args.name)
            time.sleep(5)
    if not meta:
        raise RuntimeError("工程图页/PCB 文档确认失败（JS_ENSURE 多次超时）")
    say("      原理图 %s / 图页 %s；PCB %s" % (
        meta["schematicName"], meta["pageName"],
        ", ".join(p["name"] for p in meta["pcbs"])))
    pcb = next((p for p in meta["pcbs"] if p["name"] == "PCB1"), meta["pcbs"][0])

    # ---------- 选真实器件 + 画导线 ----------
    say("[4/9] 从系统库按立创编号选真实器件并放置 + 画导线")
    auto_wire = bool(spec["schematic"].get("auto_wire"))
    placed = lc.value(sid, JS_PLACE, {
        "projectId": meta["projectId"], "schematicName": meta["schematicName"],
        "pageName": meta["pageName"], "placements": spec["schematic"]["placements"],
        "wires": spec["schematic"].get("wires") or [],
        "autoWire": auto_wire, "netlist": expected,
        "pageUuid": meta["pageUuid"]}, timeout=180000)
    log["placed"] = placed
    if not isinstance(placed, dict) or "parts" not in placed:
        raise RuntimeError("JS_PLACE 返回异常：%s" % str(
            getattr(lc, "last_raw", "") + " | ERR " + str(getattr(lc, "last_err", "")))[:600])
    for p in placed["parts"]:
        say("      %-3s %-9s %-18s %s  %s" % (
            p["ref"], p.get("lcsc", ""), p.get("device", "?"),
            "OK" if p.get("ok") else "FAIL", (p.get("description") or "")[:30]))
    for w in placed["wires"]:
        say("      导线 %-4s %s" % (w["net"], "OK" if w.get("ok") else "FAIL " + str(w.get("error"))))
    if not all(p.get("ok") for p in placed["parts"]) or not all(w.get("ok") for w in placed["wires"]):
        raise RuntimeError("器件放置或导线创建失败，见报告")

    # ---------- 网表比对 ----------
    say("[5/9] 编辑器网表 vs 源工程网表（逐引脚）")
    sch = lc.value(sid, JS_SCH_NET, {"pageUuid": meta["pageUuid"]}, timeout=60000)
    actual = {d: v["pins"] for d, v in sch["parts"].items()}
    diff = repro.netlist_diff(expected, actual)
    log["schematic"] = {"expected": expected, "actual": actual,
                        "lcsc": {d: v.get("lcsc") for d, v in sch["parts"].items()},
                        "diff": diff}
    say("      器件 %d/%d、引脚 %d/%d、网络 %d/%d；差异 %d 条 -> %s" % (
        len(set(expected) & set(actual)), len(expected), diff["pins"],
        sum(len(v) for v in expected.values()), diff["nets"], diff["nets"],
        len(diff["diffs"]), "一致" if diff["equal"] else "不一致"))
    if not diff["equal"]:
        say("      差异明细：%s" % diff["diffs"])
        raise RuntimeError("网表不等价，复刻中止")
    if args.snapshot:
        try:
            lc.value(sid, "const r = await eda.dmt_EditorControl.zoomToAllPrimitives(); "
                          "await new Promise(x => setTimeout(x, 700)); return true;", timeout=20000)
        except Exception:
            pass
        _window_shot(args.name, os.path.join(args.snapshot, "01_schematic.png"));

    # ---------- PCB ----------
    say("[6/9] PCB：原理图导入 -> 板框 -> 自动布局 -> 自动布线 -> 保存")
    # CLI invoke 的等待预算降到 45s：弹窗点击（8/16/24s）后 JS 继续在 render
    # 里执行导入；CLI 放弃回执不影响导入本身，完成与否由 _poll_pcb_components
    # 以编辑器真实器件数判定（v36 教训：120s 回执预算必然超时但导入实际完成）。
    proc = lc.invoke(sid, JS_PCB_IMPORT, {"pcbUuid": pcb["uuid"]}, timeout=45000,
                     background=True)
    ok = _wait_popen_with_dialog(proc, args.name, timeout=60)
    out, err = proc.communicate()
    imp = None
    for line in reversed((out or "").strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                imp = json.loads(line)
                break
            except ValueError:
                pass
    if not imp or not imp.get("ok"):
        polled = _poll_pcb_components(sid, lc, args.name, budget=90)
        if not polled:
            raise RuntimeError("原理图导入 PCB 未完成/超时：%s" % str(imp or out or err)[:300])
        say("      CLI 回执超时 -> 以编辑器真实状态为准：PCB 器件 %d 个" % polled)
        imp = {"ok": True, "value": {"imported": True, "componentCount": polled,
                                     "receipt": "editor_state_polled",
                                     "note": "CLI invoke 回执超时（上游已知问题），"
                                             "以编辑器 PCB 真实器件数为准"}}
    imp = imp["value"]
    log["pcb_import"] = imp
    say("      导入完成：PCB 器件 %d 个" % imp.get("componentCount", 0))
    if not imp.get("componentCount"):
        raise RuntimeError("PCB 导入后器件数为 0")
    built = lc.value(sid, JS_PCB_BUILD, {
        "outlinePoints": spec["pcb"]["outline_points"],
        "outlineLayer": spec["pcb"]["outline_layer"],
        "outlineWidth": spec["pcb"]["outline_width"],
        "routeLayers": spec["pcb"]["route_layers"]}, timeout=420000)
    log["pcb_build"] = built
    lay = built.get("layout") or {}
    rou = built.get("route") or {}
    say("      板框 %s；自动布局 %s/%s；自动布线 %s/%s 网络；保存 %s" % (
        "OK" if built.get("outlineId") else "FAIL",
        lay.get("successComponentsCount", "?"), lay.get("totalComponentsCount", "?"),
        rou.get("successNetsCount", "?"), rou.get("totalNetsCount", "?"),
        built.get("saved")))
    if args.snapshot:
        try:
            lc.value(sid, "const r = await eda.pcb_Document.zoomToBoardOutline(); "
                          "await new Promise(x => setTimeout(x, 700)); return r;", timeout=20000)
        except Exception:
            pass
        _window_shot(args.name, os.path.join(args.snapshot, "02_pcb_routed.png"))

    # ---------- 关闭并做 schema 补齐 + 官方校验 ----------
    say("[7/9] 关闭工程 -> schema 补齐（编辑器保存产物缺官方校验器要求的字段）-> format validate")
    lc.cli("session", "close", "--session", sid, "--destroy")
    time.sleep(1.2)
    fixes = {}
    targets = []
    for sub in ("sch", "pcb"):
        for r_, _d, fs in os.walk(os.path.join(folder, sub)):
            for f in fs:
                if f.endswith((".esch2", ".epcb2", ".epan2")):
                    targets.append(os.path.join(r_, f))
    for p in targets:
        txt = open(p, encoding="utf-8").read()
        new, stats = repro.normalize_generated_source(txt)
        if stats:
            shutil.copy2(p, p + ".raw_editor_saved")
            with open(p, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(new)
        fixes[os.path.relpath(p, folder).replace("\\", "/")] = stats
    log["schema_fix"] = fixes
    schfile = None
    pcbfile = None
    for r_, _d, fs in os.walk(os.path.join(folder, "sch")):
        for f in fs:
            if f.endswith(".esch2") and (schfile is None):
                schfile = os.path.join(r_, f)
    for r_, _d, fs in os.walk(os.path.join(folder, "pcb")):
        for f in fs:
            if f == "PCB1.epcb2":
                pcbfile = os.path.join(r_, f)
    val = {"sch": validate_file(lc, schfile), "pcb": validate_file(lc, pcbfile)}
    log["validate"] = val
    say("      schema 补齐 %d 个文件；官方校验 SCH error=%s / PCB error=%s" % (
        sum(1 for v in fixes.values() if v),
        val["sch"]["summary"].get("error"), val["pcb"]["summary"].get("error")))

    # ---------- 重开并复核 ----------
    say("[8/9] 重开工程复核：网表 + PCB + DRC（严格模式）")
    r = lc.cli("open", "--path", folder,
               *( ["--headless"] if args.no_window else ["--no-headless"] ), timeout=90)
    sid2 = r["value"]["sessionId"]
    _wait_project(lc, sid2)
    time.sleep(1.2)
    vv = lc.value(sid2, JS_REOPEN_VERIFY, timeout=90000)
    actual2 = {d: v["pins"] for d, v in vv["parts"].items()}
    diff2 = repro.netlist_diff(expected, actual2)
    log["reopen"] = {"netlist_diff": diff2, "parts": vv["parts"],
                     "pcb": {"components": vv.get("components"), "tracks": vv.get("tracks"),
                             "componentCount": vv.get("pcbComponentCount"),
                             "drc": vv.get("drc")}}
    say("      复核网表：%s；PCB 器件 %s；走线 %d 段；DRC %s（违规 %s）" % (
        "一致" if diff2["equal"] else "不一致",
        vv.get("pcbComponentCount"),
        len(vv.get("tracks") or []),
        (vv.get("drc") or {}).get("state"),
        (vv.get("drc") or {}).get("totalCount")))

    ok_all = bool(diff["equal"] and diff2["equal"]
                  and (lay.get("successComponentsCount") == lay.get("totalComponentsCount"))
                  and (rou.get("successNetsCount") == rou.get("totalNetsCount"))
                  and (vv.get("drc") or {}).get("state") == "passed"
                  and val["sch"]["summary"].get("error") == 0
                  and val["pcb"]["summary"].get("error") == 0)
    log["result"] = "REPRO_OK" if ok_all else "REPRO_FAILED"
    log["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")

    # ---------- 归档 ----------
    say("[9/9] 写报告与归档")
    if args.copy_to:
        dst = os.path.join(args.copy_to, os.path.basename(folder.rstrip("\\/")))
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        shutil.copytree(folder, dst)
        log["copied_to"] = dst
    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump(log, fh, ensure_ascii=False, indent=2)
        say("      报告 %s" % os.path.abspath(args.report))
    say("结果：%s（网表 %s，DRC %s）" % (
        log["result"], "100% 等价" if (diff["equal"] and diff2["equal"]) else "不等价",
        (vv.get("drc") or {}).get("state")))
    return 0 if ok_all else 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--name", default="ChipRevive Repro " + time.strftime("%m%d_%H%M%S"))
    ap.add_argument("--project-name", default="")
    ap.add_argument("--report", default="")
    ap.add_argument("--copy-to", default="")
    ap.add_argument("--snapshot", default="", help="截图目录：原理图/复刻 PCB（运行中窗口实拍）")
    ap.add_argument("--lceda", default=os.environ.get("LCEDA_CLI", DEFAULT_LCEDA))
    ap.add_argument("--projects-root", default="")
    ap.add_argument("--helper-project", default="")
    ap.add_argument("--no-window", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
