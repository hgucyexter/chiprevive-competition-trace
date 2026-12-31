"""ChipRevive 桌面版 GUI（tkinter，标准库；仅调用真实后端）。

三栏 IDE 布局：左侧工程树 · 中间预览/日志/查料/RI/EDA 回写 · 右侧报告侧栏。
预览由 app/preview.py 从工程文件真实解析绘制（不用假图）。
"""
import difflib
import json
import os
import queue
import sys
import threading
import time
import webbrowser
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import backend
import preview
import realview
try:
    from PIL import Image, ImageTk
except ImportError:
    Image = ImageTk = None

BG = '#12161f'
PANEL = '#1b2130'
LINE = '#2c3548'
TEXT = '#e6ecf5'
MUTED = '#9aa8bf'
ACCENT = '#3b82f6'
GREEN = '#22c55e'
AMBER = '#f59e0b'
RED = '#ef4444'


class App:
    def __init__(self, root):
        self.root = root
        self.root.title('ChipRevive 桌面版 · 真实 API 生产工作台')
        self.root.geometry('1440x860')
        self.root.configure(bg=BG)
        try:
            self._icon = tk.PhotoImage(file=os.path.join(HERE, 'icon256.png'))
            self.root.iconphoto(True, self._icon)
        except Exception:
            pass
        self.q = queue.Queue()
        self.running = False
        self.last_result = None
        self.pv = None            # preview.load_preview 结果
        self.pv_kind = 'schem'
        self.pv_page = 0
        self.pv_ids = {}          # ref -> [canvas item ids]
        self.pv_hl = None
        self.pv_tf = None         # (scale, ox, oy)
        self.rv = realview.RealView()
        self.pv_real_src = None   # 嘉立创 EDA 真实画布 PNG 路径
        self.pv_real_img = None   # PIL Image
        self.pv_real_photo = None # Tk PhotoImage（防 GC）
        self.pv_real_tf = (1.0, 0, 0)  # (scale, ox, oy)
        self.mirror_on = False
        self._mirror_busy = False
        self._build()
        self.root.protocol('WM_DELETE_WINDOW', self._close)
        self.root.after(120, self._drain)
        threading.Thread(target=self._probe_all, daemon=True).start()
        self._refresh_reports()
        self._load_project(self.path_var.get())

    def _close(self):
        self.mirror_on = False
        self.root.destroy()

    # ---------------------------------------------------------------- 卡片
    def _card(self, parent, title):
        f = tk.Frame(parent, bg=PANEL, highlightbackground=LINE,
                     highlightthickness=1, padx=12, pady=8)
        tk.Label(f, text=title, bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 9, 'bold')).pack(anchor='w')
        v = tk.Label(f, text='检测中…', bg=PANEL, fg=TEXT,
                     font=('Microsoft YaHei UI', 9), justify='left', wraplength=320)
        v.pack(anchor='w', pady=(4, 0))
        return f, v

    def _set_card(self, label, var, info, color=None):
        var.config(text=info.get('label', ''), fg=color or (GREEN if info.get('ready') else AMBER))

    def _probe_all(self):
        backend.load_user_env()
        for fn, var in ((backend.llm_status, self.v_llm),
                        (lambda: backend.lcsc_status(), self.v_lcsc),
                        (backend.eda_status, self.v_eda)):
            try:
                info = fn()
                color = GREEN if info.get('ready') else (AMBER if '未连接' in str(info.get('label')) else RED)
                self.q.put(('card', (var, info, color)))
            except Exception as e:
                self.q.put(('log', ('API 探测失败：' + str(e)[:200], 'err')))

    def _log(self, msg, tag=None):
        self.log.insert('end', msg + '\n', tag or '')
        self.log.see('end')

    # ---------------------------------------------------------------- 布局
    def _build(self):
        style = ttk.Style()
        try:
            style.theme_use('clam')
        except tk.TclError:
            pass
        style.configure('Treeview', background=PANEL, foreground=TEXT,
                        fieldbackground=PANEL, rowheight=24)
        style.configure('Treeview.Heading', background='#243049', foreground=TEXT)
        style.configure('TNotebook', background=BG, borderwidth=0)
        style.configure('TNotebook.Tab', background=PANEL, foreground=MUTED, padding=(14, 6))
        style.map('TNotebook.Tab', background=[('selected', '#243049')],
                  foreground=[('selected', TEXT)])

        top = tk.Frame(self.root, bg=BG)
        top.pack(fill='x', padx=14, pady=(12, 6))
        tk.Label(top, text='ChipRevive 桌面版', bg=BG, fg=TEXT,
                 font=('Microsoft YaHei UI', 16, 'bold')).pack(side='left')
        tk.Label(top, text='  真实 LLM · 真实立创 MCP · 真实 lceda-pro ｜ 无 Mock',
                 bg=BG, fg=MUTED, font=('Microsoft YaHei UI', 9)).pack(side='left', pady=(6, 0))
        ttk.Button(top, text='重新检测 API', command=lambda: threading.Thread(
            target=self._probe_all, daemon=True).start()).pack(side='right')

        cards = tk.Frame(self.root, bg=BG)
        cards.pack(fill='x', padx=14, pady=4)
        self.c_llm, self.v_llm = self._card(cards, '① LLM 接口')
        self.c_lcsc, self.v_lcsc = self._card(cards, '② 立创商城 MCP')
        self.c_eda, self.v_eda = self._card(cards, '③ 嘉立创 EDA CLI')
        for c in (self.c_llm, self.c_lcsc, self.c_eda):
            c.pack(side='left', fill='x', expand=True, padx=(0, 8))

        proj = tk.Frame(self.root, bg=PANEL, highlightbackground=LINE,
                        highlightthickness=1, padx=12, pady=10)
        proj.pack(fill='x', padx=14, pady=(8, 6))
        tk.Label(proj, text='工程文件（.kicad_pcb / .eprj3 目录）', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 9, 'bold')).pack(anchor='w')
        row = tk.Frame(proj, bg=PANEL)
        row.pack(fill='x', pady=(6, 0))
        last = os.path.join(backend.ROOT, 'data', 'last_project.txt')
        default_path = os.path.join(backend.SAMPLES, 'pic_programmer.kicad_pcb')
        if os.path.isfile(last):
            try:
                p = open(last, encoding='utf-8').read().strip()
                if p and os.path.exists(p):
                    default_path = p
            except OSError:
                pass
        self.path_var = tk.StringVar(value=default_path)
        tk.Entry(row, textvariable=self.path_var, bg='#0e131c', fg=TEXT,
                 insertbackground=TEXT, relief='flat').pack(side='left', fill='x', expand=True, ipady=5)
        ttk.Button(row, text='浏览…', command=self._browse).pack(side='left', padx=6)
        ttk.Button(row, text='浏览 .eprj3 工程…', command=self._browse_dir).pack(side='left', padx=(0, 6))
        self.run_btn = ttk.Button(row, text='▶ 运行真实流水线', command=self._start_run)
        self.run_btn.pack(side='left')
        sample = tk.Frame(proj, bg=PANEL)
        sample.pack(fill='x', pady=(6, 0))
        tk.Label(sample, text='内置真实样例：', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        for name in ('pic_programmer.kicad_pcb', 'demo_sensor.eprj3', 'consistency.eprj3'):
            ttk.Button(sample, text=name,
                       command=lambda n=name: (self.path_var.set(
                           os.path.join(backend.SAMPLES, n)),
                           self._load_project(self.path_var.get()))).pack(side='left', padx=4)

        # ---------------- 三栏主区 ----------------
        main = tk.PanedWindow(self.root, orient='horizontal', sashwidth=5,
                              bg=LINE, bd=0)
        main.pack(fill='both', expand=True, padx=14, pady=(0, 6))

        # 左：工程树
        left = tk.Frame(main, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        main.add(left, width=280, minsize=220, stretch='never')
        tk.Label(left, text='工程树', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 9, 'bold')).pack(anchor='w', padx=10, pady=(8, 2))
        self.tree = ttk.Treeview(left, show='tree', selectmode='browse')
        self.tree.tag_configure('comp', foreground='#9ecbff')
        self.tree.tag_configure('net', foreground='#a5f3fc')
        self.tree.tag_configure('doc', foreground='#fbbf24')
        self.tree.tag_configure('rep', foreground='#c4b5fd')
        self.tree.tag_configure('dim', foreground=MUTED)
        self.tree.pack(fill='both', expand=True, padx=6, pady=(2, 4))
        self.tree.bind('<<TreeviewSelect>>', self._on_tree_select)
        self.tree.bind('<Double-1>', self._on_tree_open)
        tk.Label(left, text='单击器件→预览高亮；双击报告/文档→打开；预览内单击器件框→打开立创商城',
                 bg=PANEL, fg=MUTED, font=('Microsoft YaHei UI', 8), wraplength=250,
                 justify='left').pack(anchor='w', padx=10, pady=(0, 8))

        # 中：功能页
        center = tk.Frame(main, bg=BG)
        main.add(center, width=820, minsize=520, stretch='always')
        nb = ttk.Notebook(center)
        nb.pack(fill='both', expand=True)

        # 预览页
        pvf = tk.Frame(nb, bg='#0e131c')
        nb.add(pvf, text='预览')
        pvbar = tk.Frame(pvf, bg=PANEL)
        pvbar.pack(fill='x')
        ttk.Button(pvbar, text='适应窗口', command=self._pv_fit).pack(side='left', padx=8, pady=6)
        ttk.Button(pvbar, text='刷新预览',
                   command=lambda: self._load_project(self.path_var.get())).pack(
            side='left', padx=(0, 8), pady=6)
        self.pv_kind_var = tk.StringVar(value='auto')
        for k, t in (('auto', '自动'), ('schem', '原理图'), ('pcb', 'PCB')):
            tk.Radiobutton(pvbar, text=t, variable=self.pv_kind_var, value=k,
                           command=self._pv_switch, bg=PANEL, fg=TEXT,
                           selectcolor=PANEL, activebackground=PANEL).pack(side='left', padx=4)
        self.pv_page_combo = ttk.Combobox(pvbar, width=16, state='readonly')
        self.pv_page_combo.pack(side='left', padx=8)
        self.pv_page_combo.bind('<<ComboboxSelected>>', lambda e: self._pv_set_page())
        # 器件搜索框：按位号/值/立创编号匹配，Enter 或「定位」循环跳转
        self.search_var = tk.StringVar()
        tk.Label(pvbar, text='搜索器件：', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 8)).pack(side='left', padx=(10, 0))
        se = tk.Entry(pvbar, textvariable=self.search_var, bg='#0e131c', fg=TEXT,
                      insertbackground=TEXT, relief='flat', width=16)
        se.pack(side='left', padx=4, ipady=3)
        se.bind('<Return>', self._search_comp)
        ttk.Button(pvbar, text='定位', command=self._search_comp).pack(side='left', padx=(0, 4))
        self.search_cnt = tk.Label(pvbar, text='', bg=PANEL, fg=MUTED,
                                   font=('Microsoft YaHei UI', 8))
        self.search_cnt.pack(side='left')
        self.pv_info = tk.Label(pvbar, text='未加载工程', bg=PANEL, fg=MUTED,
                                font=('Microsoft YaHei UI', 8), anchor='e')
        self.pv_info.pack(side='right', padx=10)
        # 真实图工具条：直接显示嘉立创 EDA 画布渲染，不用自绘示意
        pvbar2 = tk.Frame(pvf, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        pvbar2.pack(fill='x')
        self.real_var = tk.BooleanVar(value=False)
        tk.Checkbutton(pvbar2, text='嘉立创 EDA 真实图', variable=self.real_var,
                       command=self._real_toggle, bg=PANEL, fg=ACCENT,
                       selectcolor=PANEL, activebackground=PANEL,
                       font=('Microsoft YaHei UI', 9, 'bold')).pack(side='left', padx=(8, 4), pady=4)
        self.real_kind = ttk.Combobox(pvbar2, width=9, state='readonly',
                                      values=('原理图', 'PCB', '当前画布'))
        self.real_kind.set('原理图')
        self.real_kind.pack(side='left', padx=2)
        ttk.Button(pvbar2, text='抓取真实图', command=self._real_grab).pack(side='left', padx=4)
        self.mirror_var = tk.BooleanVar(value=False)
        tk.Checkbutton(pvbar2, text='实时镜像', variable=self.mirror_var,
                       command=self._real_toggle_mirror, bg=PANEL, fg=TEXT,
                       selectcolor=PANEL, activebackground=PANEL).pack(side='left', padx=4)
        ttk.Button(pvbar2, text='在 EDA 中打开', command=self._real_open_eda).pack(side='left', padx=4)
        self.real_info = tk.Label(pvbar2, text='', bg=PANEL, fg=MUTED,
                                  font=('Microsoft YaHei UI', 8), anchor='e')
        self.real_info.pack(side='right', padx=8)
        self.canvas = tk.Canvas(pvf, bg='#0e131c', highlightthickness=0)
        self.canvas.pack(fill='both', expand=True)
        self.canvas.bind('<MouseWheel>', self._pv_zoom)
        self.canvas.bind('<ButtonPress-1>', self._pv_pan_start)
        self.canvas.bind('<B1-Motion>', self._pv_pan_move)
        self.canvas.bind('<ButtonRelease-1>', self._pv_click)

        # 日志页
        logf = tk.Frame(nb, bg=PANEL)
        nb.add(logf, text='实时日志')
        self.log = tk.Text(logf, bg='#0e131c', fg=TEXT, relief='flat',
                           font=('Consolas', 10), wrap='word', padx=10, pady=8)
        self.log.tag_configure('ok', foreground=GREEN)
        self.log.tag_configure('warn', foreground=AMBER)
        self.log.tag_configure('err', foreground=RED)
        self.log.pack(fill='both', expand=True, padx=8, pady=8)

        # 查料页
        supf = tk.Frame(nb, bg=PANEL)
        nb.add(supf, text='立创查料明细')
        self.sup_tree = ttk.Treeview(supf, columns=('ref', 'value', 'status'), show='headings')
        for k, t in (('ref', '位号'), ('value', '器件 / 查询键'), ('status', '真实状态')):
            self.sup_tree.heading(k, text=t)
        self.sup_tree.column('ref', width=90)
        self.sup_tree.column('value', width=420)
        self.sup_tree.column('status', width=160)
        self.sup_tree.pack(fill='both', expand=True, padx=8, pady=8)

        # RI 页
        rif = tk.Frame(nb, bg=PANEL)
        nb.add(rif, text='RI 评分与诊断')
        head = tk.Frame(rif, bg=PANEL)
        head.pack(fill='x', padx=10, pady=(8, 4))
        self.ri_var = tk.StringVar(value='RI：尚未运行')
        tk.Label(head, textvariable=self.ri_var, bg=PANEL, fg=ACCENT,
                 font=('Microsoft YaHei UI', 14, 'bold')).pack(side='left')
        self.ri_tree = ttk.Treeview(rif, columns=('dim', 'score', 'weight'), show='headings', height=5)
        for k, t in (('dim', '维度'), ('score', '得分'), ('weight', '权重')):
            self.ri_tree.heading(k, text=t)
        self.ri_tree.column('dim', width=180)
        self.ri_tree.column('score', width=120)
        self.ri_tree.column('weight', width=120)
        self.ri_tree.pack(fill='x', padx=10, pady=6)
        tk.Label(rif, text='诊断事件（不可删除，含降级与失败）', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 9, 'bold')).pack(anchor='w', padx=10)
        self.diag_txt = tk.Text(rif, bg='#0e131c', fg=TEXT, relief='flat',
                                font=('Consolas', 9), height=8)
        self.diag_txt.pack(fill='both', expand=True, padx=10, pady=6)

        # 真实回写页
        edaf = tk.Frame(nb, bg=PANEL)
        nb.add(edaf, text='真实 EDA 回写（需批准）')
        tk.Label(edaf, text='需先在 lceda-pro 打开工程并建立会话；未勾选批准绝不写入。',
                 bg=PANEL, fg=AMBER, font=('Microsoft YaHei UI', 9)).pack(anchor='w', padx=10, pady=(10, 4))
        form = tk.Frame(edaf, bg=PANEL)
        form.pack(fill='x', padx=10)
        tk.Label(form, text='session_id', bg=PANEL, fg=MUTED).grid(row=0, column=0, sticky='w', pady=4)
        self.sid_var = tk.StringVar()
        tk.Entry(form, textvariable=self.sid_var, bg='#0e131c', fg=TEXT, relief='flat', width=42).grid(
            row=0, column=1, padx=6, pady=4)
        tk.Label(form, text='project_id', bg=PANEL, fg=MUTED).grid(row=1, column=0, sticky='w', pady=4)
        self.pid_var = tk.StringVar()
        tk.Entry(form, textvariable=self.pid_var, bg='#0e131c', fg=TEXT, relief='flat', width=42).grid(
            row=1, column=1, padx=6, pady=4)
        tk.Label(form, text='变更操作 JSON', bg=PANEL, fg=MUTED).grid(row=2, column=0, sticky='nw', pady=4)
        self.op_txt = tk.Text(form, bg='#0e131c', fg=TEXT, relief='flat', height=4, width=52)
        self.op_txt.insert('1.0', '{"dimension": "document", "action": "review_note", "basis": "ChipRevive GUI"}')
        self.op_txt.grid(row=2, column=1, padx=6, pady=4)
        self.approve = tk.BooleanVar(value=False)
        tk.Checkbutton(edaf, text='我确认授权对当前 EDA 工程执行真实写入（HITL 门控）',
                       variable=self.approve, bg=PANEL, fg=TEXT, selectcolor=PANEL,
                       activebackground=PANEL).pack(anchor='w', padx=10, pady=8)
        ttk.Button(edaf, text='执行真实回写', command=self._start_writeback).pack(anchor='w', padx=10)
        self.wb_txt = tk.Text(edaf, bg='#0e131c', fg=TEXT, relief='flat', font=('Consolas', 9))
        self.wb_txt.pack(fill='both', expand=True, padx=10, pady=8)

        # 报告对比页（结构化指标 diff + 原始 JSON unified diff）
        dff = tk.Frame(nb, bg=PANEL)
        nb.add(dff, text='报告对比')
        self.diff_tab = dff

        # 许愿式开发页（芯活内部智能体：愿望 → 规划 → 真库核验 → Critic → HITL → 真建板）
        wf = tk.Frame(nb, bg=PANEL)
        nb.add(wf, text='许愿式开发')
        tk.Label(wf, text='写一句愿望，芯活内部智能体完成：选型 → 真库核验 → 独立 Critic → '
                          '人工批准 → 在嘉立创 EDA 真实建板并验证。',
                 bg=PANEL, fg=MUTED, font=('Microsoft YaHei UI', 9),
                 wraplength=760, justify='left').pack(anchor='w', padx=10, pady=(8, 4))
        self.wish_txt = tk.Text(wf, bg='#0e131c', fg=TEXT, relief='flat', height=3,
                                font=('Microsoft YaHei UI', 10), wrap='word')
        self.wish_txt.insert('1.0', '把 demo_sensor 电压分压小板复刻成可直接打样采购的最小板：'
                                    'R1/R2 用 0603 10kΩ 立创现货电阻，J1 用 2.54mm 1x2 排针，'
                                    '保持 VCC/SIG/GND 三网络不变')
        self.wish_txt.pack(fill='x', padx=10, pady=(0, 6))
        wbar = tk.Frame(wf, bg=PANEL)
        wbar.pack(fill='x', padx=10)
        ttk.Button(wbar, text='① 生成方案（智能体规划 + 真库核验 + Critic）',
                   command=self._wishful_plan).pack(side='left')
        self.wish_approve = tk.BooleanVar(value=False)
        tk.Checkbutton(wbar, text='② 批准真实建板（HITL 门控）',
                       variable=self.wish_approve, bg=PANEL, fg=AMBER,
                       selectcolor=PANEL, activebackground=PANEL).pack(side='left', padx=10)
        self.wish_run_btn = ttk.Button(wbar, text='③ 执行真实建板', state='disabled',
                                       command=self._wishful_run)
        self.wish_run_btn.pack(side='left')
        self.wish_sum = tk.Label(wf, text='尚未生成方案', bg=PANEL, fg=ACCENT,
                                 font=('Microsoft YaHei UI', 9, 'bold'),
                                 wraplength=760, justify='left')
        self.wish_sum.pack(anchor='w', padx=10, pady=(8, 2))
        self.wish_txt_out = tk.Text(wf, bg='#0e131c', fg=TEXT, relief='flat',
                                    font=('Consolas', 9), wrap='word')
        self.wish_txt_out.pack(fill='both', expand=True, padx=10, pady=(2, 8))
        self.wish_tab = wf
        dbar = tk.Frame(dff, bg=PANEL)
        dbar.pack(fill='x', padx=10, pady=(8, 2))
        tk.Label(dbar, text='A（旧）：', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 8)).pack(side='left')
        self.diff_a = ttk.Combobox(dbar, width=30, state='readonly')
        self.diff_a.pack(side='left', padx=4)
        tk.Label(dbar, text='B（新）：', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 8)).pack(side='left', padx=(8, 0))
        self.diff_b = ttk.Combobox(dbar, width=30, state='readonly')
        self.diff_b.pack(side='left', padx=4)
        ttk.Button(dbar, text='对比', command=self._run_diff).pack(side='left', padx=8)
        ttk.Button(dbar, text='刷新列表', command=self._refresh_diff_choices).pack(side='left')
        self.diff_tree = ttk.Treeview(dff, columns=('metric', 'a', 'b', 'delta'),
                                      show='headings', height=7)
        for k, t, w in (('metric', '指标', 130), ('a', 'A', 110),
                        ('b', 'B', 110), ('delta', '变化', 170)):
            self.diff_tree.heading(k, text=t)
            self.diff_tree.column(k, width=w, anchor='w')
        self.diff_tree.pack(fill='x', padx=10, pady=6)
        tk.Label(dff, text='原始 JSON unified diff（+ 新增行 / − 删除行）', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 8, 'bold')).pack(anchor='w', padx=10)
        self.diff_txt = tk.Text(dff, bg='#0e131c', fg=TEXT, relief='flat',
                                font=('Consolas', 9), wrap='none')
        self.diff_txt.tag_configure('add', foreground=GREEN)
        self.diff_txt.tag_configure('del', foreground=RED)
        self.diff_txt.tag_configure('hunk', foreground=AMBER)
        self.diff_txt.tag_configure('head', foreground=MUTED)
        dsb = ttk.Scrollbar(dff, orient='vertical', command=self.diff_txt.yview)
        self.diff_txt.configure(yscrollcommand=dsb.set)
        dsb.pack(side='right', fill='y', padx=(0, 10), pady=(0, 8))
        self.diff_txt.pack(fill='both', expand=True, padx=(10, 0), pady=(0, 8))
        self.nb = nb

        # 右：报告侧栏
        right = tk.Frame(main, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        main.add(right, width=330, minsize=280, stretch='never')
        tk.Label(right, text='报告侧栏', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 9, 'bold')).pack(anchor='w', padx=10, pady=(8, 2))
        self.rp_sum = tk.Label(right, text='尚无报告', bg=PANEL, fg=TEXT, wraplength=300,
                               justify='left', font=('Microsoft YaHei UI', 9))
        self.rp_sum.pack(anchor='w', padx=10, pady=(0, 4))
        self.rp_list = tk.Listbox(right, bg='#0e131c', fg=TEXT, relief='flat',
                                  font=('Consolas', 9), height=7, activestyle='none')
        self.rp_list.pack(fill='x', padx=8, pady=4)
        self.rp_list.bind('<<ListboxSelect>>', self._on_report_select)
        rpbtns = tk.Frame(right, bg=PANEL)
        rpbtns.pack(fill='x', padx=8)
        ttk.Button(rpbtns, text='打开所选', command=self._open_selected_report).pack(side='left', padx=(0, 6))
        ttk.Button(rpbtns, text='打开报告目录', command=lambda: os.startfile(backend.REPORTS)
                   if os.path.isdir(backend.REPORTS) else None).pack(side='left')
        tk.Label(right, text='内容预览', bg=PANEL, fg=MUTED,
                 font=('Microsoft YaHei UI', 8, 'bold')).pack(anchor='w', padx=10, pady=(6, 2))
        self.rp_txt = tk.Text(right, bg='#0e131c', fg=TEXT, relief='flat',
                              font=('Consolas', 9), wrap='word')
        self.rp_txt.pack(fill='both', expand=True, padx=8, pady=(0, 8))

        bar = tk.Frame(self.root, bg='#0e131c')
        bar.pack(fill='x', padx=14, pady=(0, 10))
        self.status = tk.StringVar(value='就绪｜所有状态均来自真实 API 探测')
        tk.Label(bar, textvariable=self.status, bg='#0e131c', fg=MUTED,
                 font=('Microsoft YaHei UI', 9)).pack(side='left', padx=8, pady=5)
        ttk.Button(bar, text='打开最新报告', command=self._open_latest).pack(side='right', padx=(6, 0))
        ttk.Button(bar, text='打开报告目录', command=lambda: os.startfile(backend.REPORTS)
                   if os.path.isdir(backend.REPORTS) else None).pack(side='right', padx=6)

    # ---------------------------------------------------------------- 工程
    def _use_sample(self, name):
        self.path_var.set(os.path.join(backend.SAMPLES, name))
        self._load_project(self.path_var.get())

    def _load_project(self, path):
        path = (path or '').strip()
        if not path or not os.path.exists(path):
            return

        def work():
            try:
                pv = preview.load_preview(path)
                from readers import read
                ir = read(path)
                # 显示层料号富化：只读 sidecar + 已批准审批单（均为真实核对记录），不做网络调用
                sidecar = {}
                try:
                    from partno import load_partno_map, load_partno_approval
                    sidecar = load_partno_map(path) or {}
                    sidecar.update(load_partno_approval(path) or {})
                except Exception:
                    sidecar = {}
                comps = []
                for c in ir.components:
                    rec = sidecar.get(c.ref) or {}
                    pn = c.lcsc or rec.get('product_code') or ''
                    comps.append((c.ref, c.value, pn, c.mount, len(c.pads)))
                nets = [(n.name, len(n.members)) for n in ir.nets]
                meta = {'layers': ir.stackup.layers,
                        'fmt': ir.project.format or '',
                        'diag': len(ir.diagnostics.events)}
                self.q.put(('project_loaded', {'path': path, 'preview': pv,
                                               'comps': comps, 'nets': nets,
                                               'meta': meta}))
            except Exception as e:
                self.q.put(('log', ('预览/工程树解析失败：' + repr(e), 'err')))
        threading.Thread(target=work, daemon=True).start()

    def _on_project_loaded(self, data):
        self.pv = data['preview']
        self.path_var.set(data['path'])
        try:
            os.makedirs(os.path.join(backend.ROOT, 'data'), exist_ok=True)
            with open(os.path.join(backend.ROOT, 'data', 'last_project.txt'),
                      'w', encoding='utf-8') as f:
                f.write(data['path'])
        except OSError:
            pass
        self.comps_raw = data['comps']
        self.comp_lcsc = {ref: pn for ref, _v, pn, _m, _n in data['comps'] if pn}
        self.comp_value = {ref: v for ref, v, _p, _m, _n in data['comps']}
        self._search_hits = []
        self._search_idx = 0
        self.search_cnt.config(text='')
        self._fill_tree(data)
        self._pv_switch()
        meta = data['meta']
        self.pv_info.config(text=f'{meta["fmt"] or "工程"} · {meta["layers"]} 层 · 解析诊断 {meta["diag"]}')
        self.status.set(f'已加载 {data["preview"]["name"]}｜{len(data["comps"])} 器件 / '
                        f'{len(data["nets"])} 网络｜预览来自工程文件真实解析')
        # 切换工程必须清掉上一工程的真实图，绝不用旧图冒充当前工程
        self.pv_real_src = None
        self.pv_real_img = None
        sid = (self.rv.alive_session(data['path'])
               if data['path'].lower().endswith('.eprj3') else None)
        if sid:
            self.real_var.set(True)
            self._real_grab()
        elif self.real_var.get():
            self._pv_redraw()

    def _fill_tree(self, data):
        t = self.tree
        for i in t.get_children():
            t.delete(i)
        name = data['preview']['name']
        meta = data['meta']
        p = t.insert('', 'end', text=f'📂 {name}', open=True)
        t.insert(p, 'end', text=f'路径：{data["path"]}')
        t.insert(p, 'end', text=f'格式：{meta["fmt"] or "未知"} · {meta["layers"]} 层板')
        t.insert(p, 'end', text=f'解析诊断：{meta["diag"]} 条（不可删）')
        cp = t.insert('', 'end', text=f'🧩 器件（{len(data["comps"])}）',
                      open=len(data['comps']) <= 30)
        self.comp_tree_items = {}
        for ref, value, lcsc, mount, npad in data['comps']:
            label = f'{ref}  {value}'
            if lcsc:
                label += f'  [{lcsc}]'
            iid = t.insert(cp, 'end', text=label, tags=('comp',), values=(ref,))
            self.comp_tree_items[ref] = iid
        np_ = t.insert('', 'end', text=f'🕸 网络（{len(data["nets"])}）', open=False)
        for nm, cnt in data['nets']:
            t.insert(np_, 'end', text=f'{nm} · {cnt} 连接点', tags=('net',))
        dp = t.insert('', 'end', text='📄 落盘文档', open=False)
        n_docs = 0
        if self.last_result:
            for pth in self.last_result['report'].get('documents_persisted') or []:
                t.insert(dp, 'end', text=os.path.basename(pth), tags=('doc',), values=(pth,))
                n_docs += 1
        if not n_docs:
            t.insert(dp, 'end', text='（运行真实流水线后生成）', tags=('dim',))
        rp = t.insert('', 'end', text='🧾 报告', open=False)
        for label, path in self._report_entries():
            t.insert(rp, 'end', text=label, tags=('rep',), values=(path,))

    def _report_entries(self):
        d = backend.REPORTS
        if not os.path.isdir(d):
            return []
        out = []
        for f in os.listdir(d):
            fp = os.path.join(d, f)
            if os.path.isfile(fp) and f.endswith(('.md', '.json')):
                out.append((time.strftime('%m-%d %H:%M', time.localtime(
                    os.path.getmtime(fp))) + '  ' + f, fp))
        out.sort(reverse=True)
        return out

    def _on_tree_select(self, _e):
        sel = self.tree.selection()
        if not sel:
            return
        tags = self.tree.item(sel[0], 'tags') or ()
        vals = self.tree.item(sel[0], 'values')
        if 'comp' in tags and vals:
            self._pv_highlight(vals[0])
        elif 'rep' in tags and vals:
            self._show_report(vals[0])
        elif 'doc' in tags and vals:
            self._show_report(vals[0])

    def _on_tree_open(self, _e):
        sel = self.tree.selection()
        if not sel:
            return
        tags = self.tree.item(sel[0], 'tags') or ()
        vals = self.tree.item(sel[0], 'values')
        if ('rep' in tags or 'doc' in tags) and vals:
            try:
                os.startfile(vals[0])
            except OSError as e:
                messagebox.showerror('打开失败', str(e))

    # ---------------------------------------------------------------- 预览
    def _pv_switch(self):
        if not self.pv:
            return
        want = self.pv_kind_var.get()
        if want == 'auto':
            kind = 'schem' if self.pv.get('schem') else ('pcb' if self.pv.get('pcb') else None)
        else:
            kind = want if self.pv.get(want) else None
        self.pv_kind = kind
        pages = []
        if kind == 'schem' and self.pv.get('schem'):
            pages = [p['name'] for p in self.pv['schem']['pages']]
        self.pv_page_combo.config(values=pages)
        self.pv_page = 0
        self.pv_page_combo.set(pages[0] if pages else '')
        self._pv_redraw()

    def _pv_set_page(self):
        pages = list(self.pv_page_combo.cget('values') or ())
        try:
            self.pv_page = pages.index(self.pv_page_combo.get())
        except ValueError:
            self.pv_page = 0
        self._pv_redraw()

    def _pv_transform(self, bbox, w, h):
        minx, miny, maxx, maxy = bbox
        bw = max(1e-6, maxx - minx)
        bh = max(1e-6, maxy - miny)
        scale = min((w - 60) / bw, (h - 60) / bh)
        scale = max(0.02, min(scale, 400))
        ox = (w - bw * scale) / 2 - minx * scale
        oy = (h - bh * scale) / 2 + maxy * scale
        return scale, ox, oy

    def _to_px(self, x, y):
        s, ox, oy = self.pv_tf
        return ox + x * s, oy - y * s

    def _pv_items(self):
        data = self.pv.get(self.pv_kind) if self.pv else None
        if not data:
            return None, None, ''
        if self.pv_kind == 'schem':
            page = data['pages'][min(self.pv_page, len(data['pages']) - 1)]
            return page['items'], page['bbox'], data.get('unit_note', '')
        return data['items'], data['bbox'], data.get('unit_note', '')

    def _pv_redraw(self):
        if self.real_var.get():
            self._pv_show_real()
            return
        c = self.canvas
        c.delete('all')
        self.pv_ids = {}
        self.pv_hl = None
        items, bbox, note = (self._pv_items() if self.pv else (None, None, ''))
        if not items:
            c.create_text(10, 10, anchor='nw', fill=MUTED,
                          text='该工程没有可解析的预览数据（等待加载或选择其他工程）')
            self.pv_info.config(text='无预览数据')
            return
        w = max(c.winfo_width(), 640)
        h = max(c.winfo_height(), 400)
        self.pv_tf = self._pv_transform(bbox, w, h)
        title = ('原理图预览' if self.pv_kind == 'schem' else 'PCB 预览（板框 / 器件 / 焊盘）')
        title += '　|　单击器件框 → 打开立创商城页'
        self._draw_scene(items, bbox, title + ('　|　' + note if note else ''))

    # ------------------------------------------------- 嘉立创 EDA 真实画布图
    def _pv_show_real(self, path=None, reset=True):
        """在预览框显示嘉立创 EDA 真实渲染 PNG（官方 getCurrentRenderedAreaImage）。"""
        if path:
            self.pv_real_src = path
        c = self.canvas
        c.delete('all')
        self.pv_ids = {}
        self.pv_hl = None
        if not self.pv_real_src or Image is None or ImageTk is None:
            c.create_text(12, 12, anchor='nw', fill=MUTED,
                          font=('Microsoft YaHei UI', 10),
                          text='尚无嘉立创 EDA 真实画布图\n'
                               '点「在 EDA 中打开」或「抓取真实图」从真实编辑器获取\n'
                               '（不会用自绘示意图冒充真实图）')
            self.real_info.config(text='等待真实图')
            return
        if (reset or self.pv_real_img is None
                or getattr(self, '_real_img_path', None) != self.pv_real_src):
            self.pv_real_img = Image.open(self.pv_real_src).convert('RGB')
            self._real_img_path = self.pv_real_src
            w = max(c.winfo_width(), 640)
            h = max(c.winfo_height(), 400)
            iw, ih = self.pv_real_img.size
            s = min((w - 20) / iw, (h - 20) / ih)
            self.pv_real_tf = (s, (w - iw * s) / 2, (h - ih * s) / 2)
        s, ox, oy = self.pv_real_tf
        iw, ih = self.pv_real_img.size
        dw, dh = max(1, int(iw * s)), max(1, int(ih * s))
        resized = self.pv_real_img.resize((dw, dh), Image.Resampling.LANCZOS)
        self.pv_real_photo = ImageTk.PhotoImage(resized)
        c.create_image(ox, oy, anchor='nw', image=self.pv_real_photo)
        c.create_rectangle(0, 0, max(c.winfo_width(), 640), 22, fill='#0b1220', outline='')
        c.create_text(10, 3, anchor='nw', fill='#93c5fd',
                      font=('Microsoft YaHei UI', 9),
                      text='嘉立创 EDA 真实渲染画布（getCurrentRenderedAreaImage）'
                           f' · {os.path.basename(self.pv_real_src)} · {iw}×{ih}')
        self.real_info.config(text=f'EDA 真实图 · {os.path.getsize(self.pv_real_src) // 1024} KB')

    def _real_toggle(self):
        if self.real_var.get():
            self._pv_show_real()
            if not self.pv_real_src:
                self._real_grab()
        else:
            self._pv_redraw()

    def _real_kind_code(self):
        return {'原理图': 'sch', 'PCB': 'pcb', '当前画布': 'current'}.get(
            self.real_kind.get(), 'current')

    def _real_grab(self):
        path = self.path_var.get().strip()
        mode = self._real_kind_code()

        def work():
            try:
                sid = self.rv.alive_session(path) if path.lower().endswith('.eprj3') else None
                if not sid:
                    self.q.put(('status', '该工程未在嘉立创 EDA 中打开｜点「在 EDA 中打开」'))
                    return
                png, meta = self.rv.capture(sid, mode=mode)
                self.q.put(('real_img', (png, meta, path)))
                self.q.put(('status', f'已从嘉立创 EDA 抓取真实画布图（{meta["bytes"] // 1024} KB）'))
            except Exception as e:
                self.q.put(('log', ('抓取真实图失败：' + repr(e), 'err')))
                self.q.put(('status', '真实图抓取失败｜详见日志'))
        threading.Thread(target=work, daemon=True).start()

    def _real_open_eda(self):
        path = self.path_var.get().strip()
        if not path.lower().endswith('.eprj3') or not os.path.exists(path):
            messagebox.showinfo('需嘉立创 EDA 工程',
                                '「在 EDA 中打开」只支持 .eprj3 工程目录。\n'
                                '当前工程：' + path)
            return

        def work():
            try:
                sid, msg = self.rv.open_project(path)
                self.q.put(('log', (msg, 'ok')))
                self.q.put(('real_on', None))
                png, meta = self.rv.capture(sid, mode=self._real_kind_code())
                self.q.put(('real_img', (png, meta, path)))
                self.q.put(('status', '嘉立创 EDA 已打开工程并抓到真实画布图'))
            except Exception as e:
                self.q.put(('log', ('EDA 打开/抓图失败：' + repr(e), 'err')))
                self.q.put(('status', 'EDA 打开失败｜详见日志'))
        threading.Thread(target=work, daemon=True).start()

    def _real_toggle_mirror(self):
        self.mirror_on = self.mirror_var.get()
        if self.mirror_on:
            self.real_var.set(True)
            threading.Thread(target=self._real_mirror_loop, daemon=True).start()
        else:
            self.status.set('实时镜像已停止')

    def _real_mirror_loop(self):
        while self.mirror_on:
            if not self._mirror_busy:
                self._mirror_busy = True
                try:
                    path = self.path_var.get().strip()
                    sid = (self.rv.alive_session(path)
                           if path.lower().endswith('.eprj3') else None)
                    if sid:
                        png, meta = self.rv.capture(sid, mode='current')
                        self.q.put(('real_img', (png, meta, path)))
                except Exception as e:
                    self.q.put(('log', ('实时镜像：' + repr(e)[:140], 'warn')))
                finally:
                    self._mirror_busy = False
            for _ in range(6):
                if not self.mirror_on:
                    break
                time.sleep(0.5)

    def _pv_real_zoom(self, e):
        if not self.pv_real_img:
            return
        s, ox, oy = self.pv_real_tf
        f = 1.15 if e.delta > 0 else 1 / 1.15
        s2 = max(0.05, min(s * f, 6))
        wx, wy = (e.x - ox) / s, (e.y - oy) / s
        self.pv_real_tf = (s2, e.x - wx * s2, e.y - wy * s2)
        self._pv_show_real(reset=False)

    def _draw_scene(self, items, bbox, caption):
        c = self.canvas
        s = self.pv_tf[0]
        for it in items:
            if it[0] == 'outline':
                _, ow, oh = it
                minx, miny, maxx, maxy = bbox
                x0, y0 = self._to_px(minx, maxy)
                x1, y1 = self._to_px(minx + ow, maxy - oh)
                c.create_rectangle(x0, y0, x1, y1, outline='#c084fc', width=2)
        for it in items:
            if it[0] == 'wire':
                _, x1, y1, x2, y2, net = it
                px1, py1 = self._to_px(x1, y1)
                px2, py2 = self._to_px(x2, y2)
                c.create_line(px1, py1, px2, py2, fill='#22c55e', width=2)
                if net and s > 0.8:
                    mx, my = (px1 + px2) / 2, (py1 + py2) / 2
                    c.create_text(mx, my - 6, text=net, fill='#93c5fd',
                                  font=('Consolas', max(8, min(11, int(8 + s)))))
        for it in items:
            if it[0] == 'comp':
                _, x, y, w_, h_, ref, val = it
                px, py = self._to_px(x, y)
                half_w, half_h = w_ * s / 2, h_ * s / 2
                box = c.create_rectangle(px - half_w, py - half_h, px + half_w, py + half_h,
                                         outline='#f59e0b', width=2, fill='')
                if ref:
                    c.create_text(px, py - half_h - 8, text=ref, fill=TEXT,
                                  font=('Microsoft YaHei UI', max(8, min(12, int(8 + s)))))
                self.pv_ids.setdefault(ref, []).append(box)
        for it in items:
            if it[0] == 'pad':
                _, x, y, net = it
                px, py = self._to_px(x, y)
                r = max(2, min(4, s))
                c.create_rectangle(px - r, py - r, px + r, py + r,
                                   fill='#38bdf8', outline='')
        c.create_text(10, 8, anchor='nw', fill=MUTED, font=('Microsoft YaHei UI', 9),
                      text=caption)

    def _pv_fit(self):
        if self.real_var.get() and self.pv_real_src:
            self._pv_show_real(reset=True)
        else:
            self._pv_redraw()

    def _pv_zoom(self, e):
        if self.real_var.get() and self.pv_real_img:
            self._pv_real_zoom(e)
            return
        if not self.pv or not self.pv_tf or not self._pv_items()[0]:
            return
        f = 1.15 if e.delta > 0 else 1 / 1.15
        s, ox, oy = self.pv_tf
        wx = (e.x - ox) / s
        wy = (oy - e.y) / s
        s2 = max(0.02, min(s * f, 800))
        self.pv_tf = (s2, e.x - wx * s2, e.y + wy * s2)
        items, bbox, _ = self._pv_items()
        self.canvas.delete('all')
        self.pv_ids = {}
        self._draw_scene(items, bbox, '原理图预览' if self.pv_kind == 'schem' else 'PCB 预览')

    def _pv_pan_start(self, e):
        self._pan = (e.x, e.y)
        self._press = (e.x, e.y)

    def _pv_pan_move(self, e):
        if not hasattr(self, '_pan'):
            return
        if self.real_var.get() and self.pv_real_img:
            s, ox, oy = self.pv_real_tf
            self.pv_real_tf = (s, ox + e.x - self._pan[0], oy + e.y - self._pan[1])
            self._pan = (e.x, e.y)
            self._pv_show_real(reset=False)
            return
        if not self.pv_tf or not self.pv:
            return
        s, ox, oy = self.pv_tf
        dx, dy = e.x - self._pan[0], e.y - self._pan[1]
        self._pan = (e.x, e.y)
        self.pv_tf = (s, ox + dx, oy + dy)
        items, bbox, _ = self._pv_items()
        self.canvas.delete('all')
        self.pv_ids = {}
        self._draw_scene(items, bbox, '原理图预览' if self.pv_kind == 'schem' else 'PCB 预览')

    def _pv_highlight(self, ref):
        c = self.canvas
        if self.pv_hl:
            try:
                c.delete(self.pv_hl)
            except Exception:
                pass
        ids = self.pv_ids.get(ref)
        if not ids:
            return
        try:
            x0, y0, x1, y1 = c.bbox(ids[0])
        except Exception:
            return
        self.pv_hl = c.create_rectangle(x0 - 6, y0 - 6, x1 + 6, y1 + 6,
                                        outline=RED, width=2)
        self.status.set(f'已高亮 {ref}（预览由工程文件真实解析绘制）')

    def _pv_click(self, e):
        """单击（非拖拽）器件框 → 打开其立创商城页；无料号则如实提示。"""
        if self.real_var.get():
            return  # 真实图模式为嘉立创画布截图，器件框点击功能在「示意预览」模式
        press = getattr(self, '_press', None)
        if press and (abs(e.x - press[0]) > 4 or abs(e.y - press[1]) > 4):
            return  # 这次是拖拽平移
        best, bd = None, float('inf')
        for ref, ids in (self.pv_ids or {}).items():
            try:
                x0, y0, x1, y1 = self.canvas.bbox(ids[0])
            except Exception:
                continue
            if x0 - 4 <= e.x <= x1 + 4 and y0 - 4 <= e.y <= y1 + 4:
                d = (e.x - (x0 + x1) / 2) ** 2 + (e.y - (y0 + y1) / 2) ** 2
                if d < bd:
                    best, bd = ref, d
        if best:
            self._pv_highlight(best)
            self._open_lcsc(best)

    def _open_lcsc(self, ref):
        pn = (getattr(self, 'comp_lcsc', None) or {}).get(ref, '')
        if pn:
            url = f'https://so.szlcsc.com/global.html?k={pn}'
            webbrowser.open(url)
            self.status.set(f'{ref} → 已打开立创商城搜索页（{pn}）')
        else:
            val = (getattr(self, 'comp_value', None) or {}).get(ref, '')
            self.status.set(f'{ref} 无已解析立创编号，无法跳转'
                            + (f'（值：{val}；可运行真实流水线核对料号）' if val else ''))

    def _search_comp(self, _e=None):
        """器件搜索：匹配位号 / 值 / 立创编号，定位按钮循环跳转。"""
        q = self.search_var.get().strip().lower()
        if not q:
            self.search_cnt.config(text='')
            return
        if not getattr(self, '_search_q', None) or self._search_q != q:
            hits = []
            for ref, val, pn, _m, _n in getattr(self, 'comps_raw', []):
                hay = f'{ref} {val} {pn}'.lower()
                if q in hay:
                    hits.append(ref)
            self._search_q = q
            self._search_hits = hits
            self._search_idx = 0
        if not self._search_hits:
            self.search_cnt.config(text='0 匹配', fg=AMBER)
            self.status.set(f'无匹配「{self.search_var.get().strip()}」的器件')
            return
        ref = self._search_hits[self._search_idx % len(self._search_hits)]
        self._search_idx += 1
        self.search_cnt.config(
            text=f'{self._search_idx}/{len(self._search_hits)} 匹配', fg=GREEN)
        self._goto_comp(ref)

    def _goto_comp(self, ref):
        """预览高亮 + 工程树定位；当前预览类型没有该器件时自动切换类型。"""
        if self.pv and ref not in (self.pv_ids or {}):
            other = 'pcb' if self.pv_kind == 'schem' else 'schem'
            if self.pv.get(other):
                self.pv_kind_var.set(other)
                self._pv_switch()
        self._pv_highlight(ref)
        iid = (getattr(self, 'comp_tree_items', {}) or {}).get(ref)
        if iid:
            self.tree.selection_set(iid)
            self.tree.see(iid)

    # ---------------------------------------------------------------- 报告
    def _refresh_reports(self):
        self.rp_list.delete(0, 'end')
        entries = self._report_entries()
        for label, path in entries:
            self.rp_list.insert('end', label)
        newest = next((p for _l, p in entries if p.endswith('.json')), None)
        if newest:
            try:
                d = json.load(open(newest, encoding='utf-8'))
                rep = d.get('final') or {}
                sub = rep.get('sub') or {}
                supply = d.get('supply_map') or {}
                instock = sum(1 for v in supply.values() if v == 'instock')
                docs = len(d.get('documents_persisted') or [])
                ra = d.get('real_api') or {}
                self.rp_sum.config(text=(
                    f"最新：{os.path.basename(newest)}\n"
                    f"RI {d.get('initial', {}).get('ri')} → {rep.get('ri')}（{rep.get('grade', '')}）\n"
                    f"D {sub.get('D', {}).get('score')} / S {sub.get('S', {}).get('score')} / "
                    f"M {sub.get('M', {}).get('score')} / C {sub.get('C', {}).get('score')}\n"
                    f"查料 {instock}/{len(supply)} 现货 · 落盘文档 {docs} · "
                    f"LLM {'真实' if ra.get('llm') else '降级'} / MCP {'真实' if ra.get('lcsc') else '降级'}"))
            except Exception:
                self.rp_sum.config(text=os.path.basename(newest))
        if entries:
            self.rp_list.selection_clear(0, 'end')
            self.rp_list.selection_set(0)
            self._show_report(entries[0][1])
        self._refresh_diff_choices()

    def _on_report_select(self, _e=None):
        sel = self.rp_list.curselection()
        entries = self._report_entries()
        if sel and sel[0] < len(entries):
            self._show_report(entries[sel[0]][1])

    def _show_report(self, path):
        try:
            s = open(path, encoding='utf-8', errors='replace').read()
        except OSError as e:
            s = '读取失败：' + str(e)
        self.rp_txt.delete('1.0', 'end')
        self.rp_txt.insert('1.0', s[:12000])

    # ---------------------------------------------------------- 报告对比
    def _rep_metrics(self, path):
        """从报告 JSON 提取结构化对比指标（全部来自真实报告字段）。"""
        d = json.load(open(path, encoding='utf-8'))
        fin = d.get('final') or {}
        ini = d.get('initial') or {}
        sub = fin.get('sub') or {}
        supply = d.get('supply_map') or {}
        ra = d.get('real_api') or {}
        src = d.get('project') or d.get('source') or d.get('project_path') or ''
        return {
            'RI initial': ini.get('ri'),
            'RI final': fin.get('ri'),
            '等级': fin.get('grade', ''),
            'D 分': (sub.get('D') or {}).get('score'),
            'S 分': (sub.get('S') or {}).get('score'),
            'M 分': (sub.get('M') or {}).get('score'),
            'C 分': (sub.get('C') or {}).get('score'),
            '查料条目': len(supply) if supply else None,
            '现货数': sum(1 for v in supply.values() if v == 'instock') if supply else None,
            '落盘文档': len(d.get('documents_persisted') or []) or None,
            '诊断事件': len(d.get('diagnostics') or []) or None,
            'LLM': '真实' if ra.get('llm') else '降级',
            'MCP': '真实' if ra.get('lcsc') else '降级',
            '工程': str(src)[:28],
        }

    def _refresh_diff_choices(self):
        labels = [lbl for lbl, p in self._report_entries() if p.endswith('.json')]
        for cb in (self.diff_a, self.diff_b):
            cur = cb.get()
            cb.config(values=labels)
            if cur in labels:
                cb.set(cur)
            elif labels:
                cb.set(labels[0])
        if len(labels) >= 2:
            self.diff_b.set(labels[1])

    def _run_diff(self):
        entries = {lbl: p for lbl, p in self._report_entries()}
        la, lb = self.diff_a.get(), self.diff_b.get()
        if la not in entries or lb not in entries:
            messagebox.showinfo('报告对比', '请选择两份报告（.json）')
            return
        pa, pb = entries[la], entries[lb]
        try:
            ma, mb = self._rep_metrics(pa), self._rep_metrics(pb)
        except Exception as e:
            messagebox.showerror('读取失败', repr(e))
            return
        t = self.diff_tree
        for i in t.get_children():
            t.delete(i)
        for k in ma:
            a, b = ma[k], mb.get(k)
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                delta = f'{b - a:+.1f}'.replace('.0', '.0')
                if float(a).is_integer() and float(b).is_integer():
                    delta = f'{b - a:+.0f}'
            elif a == b:
                delta = '一致'
            else:
                delta = f'{a} → {b}' if a not in (None, '') else f'（无）→ {b}'
            t.insert('', 'end', values=(k, '' if a is None else a,
                                        '' if b is None else b, delta))
        # 原始 JSON unified diff
        try:
            ja = json.load(open(pa, encoding='utf-8'))
            jb = json.load(open(pb, encoding='utf-8'))
            al = json.dumps(ja, ensure_ascii=False, sort_keys=True, indent=1).splitlines()
            bl = json.dumps(jb, ensure_ascii=False, sort_keys=True, indent=1).splitlines()
            diff = list(difflib.unified_diff(al, bl,
                                             fromfile=os.path.basename(pa),
                                             tofile=os.path.basename(pb), lineterm=''))
        except Exception as e:
            diff = ['JSON diff 失败：' + repr(e)]
        cap = 6000
        self.diff_txt.delete('1.0', 'end')
        for ln in diff[:cap]:
            if ln.startswith('+++') or ln.startswith('---'):
                tag = 'head'
            elif ln.startswith('@@'):
                tag = 'hunk'
            elif ln.startswith('+'):
                tag = 'add'
            elif ln.startswith('-'):
                tag = 'del'
            else:
                tag = ''
            self.diff_txt.insert('end', ln + '\n', tag or ())
        if len(diff) > cap:
            self.diff_txt.insert('end', f'\n…（diff 共 {len(diff)} 行，已截断显示前 {cap} 行）\n', 'head')
        if not diff:
            self.diff_txt.insert('end', '两份报告 JSON 完全一致。\n', 'head')
        self.nb.select(self.diff_tab)

    def _open_selected_report(self):
        sel = self.rp_list.curselection()
        entries = self._report_entries()
        if sel and sel[0] < len(entries):
            try:
                os.startfile(entries[sel[0]][1])
            except OSError as e:
                messagebox.showerror('打开失败', str(e))

    def _open_latest(self):
        entries = self._report_entries()
        if entries:
            try:
                os.startfile(entries[0][1])
            except OSError as e:
                messagebox.showerror('打开失败', str(e))
        else:
            messagebox.showinfo('暂无报告', '还没有生成过报告，先运行一次真实流水线。')

    # ---------------------------------------------------------------- 交互
    def _browse(self):
        p = filedialog.askopenfilename(filetypes=[('工程文件', '*.kicad_pcb'), ('所有文件', '*.*')])
        if p:
            self.path_var.set(p)
            self._load_project(p)

    def _browse_dir(self):
        p = filedialog.askdirectory(title='选择 .eprj3 工程目录（文件夹内含同名 .eprj3 文件）')
        if not p:
            return
        has = any(f.endswith('.eprj3') for f in os.listdir(p)
                  if os.path.isfile(os.path.join(p, f)))
        if not has and not messagebox.askyesno(
                '确认', '该目录下没有 .eprj3 工程文件，仍要使用它吗？'):
            return
        self.path_var.set(p)
        self._load_project(p)

    def _start_run(self):
        if self.running:
            return
        path = self.path_var.get().strip()
        if not os.path.exists(path):
            messagebox.showerror('工程不存在', path)
            return
        self.running = True
        self.run_btn.config(state='disabled')
        for tree in (self.sup_tree, self.ri_tree):
            for i in tree.get_children():
                tree.delete(i)
        self.status.set('运行中｜正在调用真实 API…')
        threading.Thread(target=self._worker, args=(path,), daemon=True).start()

    def _worker(self, path):
        t0 = time.time()
        try:
            res = backend.run_project(path, log=lambda m: self.q.put(('log', (m, None))))
            self.last_result = res
            rep = res['report']
            self.q.put(('result', res))
            self.q.put(('log', (f"真实链路完成，总耗时 {int((time.time()-t0)*1000)} ms", 'ok')))
            self.q.put(('status', f"完成｜RI {rep['initial']['ri']} → {rep['final']['ri']}（{rep['final']['grade']}）｜"
                                  f"报告 {res['json_path']}"))
        except Exception as e:
            self.q.put(('log', ('运行失败：' + repr(e), 'err')))
            self.q.put(('status', '运行失败｜详见日志'))
        finally:
            self.running = False
            self.q.put(('enable_run', None))

    # ------------------------------------------------- 许愿式硬件开发
    def _wishful_plan(self):
        wish = self.wish_txt.get('1.0', 'end').strip()
        path = self.path_var.get().strip()
        if not wish:
            messagebox.showinfo('许愿式开发', '请先写一句愿望')
            return
        if not path.lower().endswith('.eprj3') or not os.path.exists(path):
            messagebox.showinfo('许愿式开发', '许愿式建板当前仅支持 .eprj3 工程（嘉立创 EDA）。\n当前工程：' + path)
            return
        self.wish_sum.config(text='智能体规划中：选型 → 真库核验 → 系统库封装核验 → 独立 Critic…')
        self.wish_run_btn.config(state='disabled')

        def work():
            try:
                from wishful_repro import WishfulReproAgent
                from lcsc import LCSCSupply
                token = backend.lcsc_token()
                supply = LCSCSupply(token=token) if token else None
                agent = WishfulReproAgent(supply=supply)
                plan = agent.plan(wish, path)
                self._wishful_agent = agent
                self._wishful_plan_obj = plan
                self.q.put(('wishful_plan', plan.to_dict()))
            except Exception as e:
                self.q.put(('log', ('许愿规划失败：' + repr(e), 'err')))
                self.q.put(('status', '许愿规划失败｜详见日志'))
        threading.Thread(target=work, daemon=True).start()

    def _on_wishful_plan(self, d):
        ok = d['approved']
        critic = d.get('critic') or {}
        self.wish_sum.config(text=(
            f"方案{'已通过（可批准执行）' if ok else '未通过（不可执行）'}｜"
            f"规划 {d['planner_label']}｜{d['rounds']} 轮｜"
            f"真库核验 {d['verified_parts']}｜独立 Critic："
            f"{'批准' if critic.get('approved') else '否决'}"
            + (f"｜问题 {len(d['issues'])}" if d['issues'] else '')))
        self.wish_txt_out.delete('1.0', 'end')
        self.wish_txt_out.insert('1.0', json.dumps(d, ensure_ascii=False, indent=2)[:14000])
        self.wish_run_btn.config(state='normal' if ok else 'disabled')

    def _wishful_run(self):
        plan = getattr(self, '_wishful_plan_obj', None)
        agent = getattr(self, '_wishful_agent', None)
        if not plan or not agent or not getattr(plan, 'approved', False):
            messagebox.showinfo('许愿式开发', '请先生成并通过方案（①）')
            return
        if not self.wish_approve.get():
            messagebox.showwarning('HITL 门控', '未批准绝不写入 EDA：请勾选「批准真实建板」。')
            return
        path = self.path_var.get().strip()
        self.wish_sum.config(text='真实建板执行中：新建 EDA 工程 → 放件 → 自动连线 → '
                                  '导入 PCB → 布局布线 → DRC/官方校验（约 2-4 分钟）…')
        self.wish_run_btn.config(state='disabled')
        name = 'ChipRevive 许愿式复刻板 ' + time.strftime('%m%d_%H%M%S')

        def work():
            try:
                res = agent.execute(plan, path, name=name, hitl=lambda _s: True)
                self.q.put(('wishful_result', res))
                if res.get('status') == 'REPRO_OK':
                    proj, sid = None, None
                    for s in self.rv.sessions():
                        p = (s.get('path') or '').replace('\\', '/')
                        if s.get('status') == 'alive' and '许愿式' in p:
                            proj, sid = s.get('path'), s['sessionId']
                            break
                    if proj and sid:
                        self.q.put(('wishful_project', proj))
                        png, meta = self.rv.capture(sid, mode='sch')
                        self.q.put(('real_img', (png, meta, proj)))
            except Exception as e:
                self.q.put(('log', ('真实建板失败：' + repr(e), 'err')))
                self.q.put(('status', '真实建板失败｜详见日志'))
            finally:
                self.q.put(('wishful_done', None))
        threading.Thread(target=work, daemon=True).start()

    def _on_wishful_result(self, res):
        status = res.get('status')
        rep = res.get('report') or {}
        if status == 'REPRO_OK':
            diff = (rep.get('schematic') or {}).get('diff') or {}
            drc = ((rep.get('reopen') or {}).get('pcb') or {}).get('drc')
            self.wish_sum.config(text=(
                f"REPRO_OK｜网表 {diff.get('pins', '?')} 引脚、"
                f"差异 {len(diff.get('diffs', []))} 条｜DRC {drc}｜真实图已抓取"))
        else:
            self.wish_sum.config(text=f'执行结果：{status}（详见下方报告）')
        out = json.dumps({k: v for k, v in res.items() if k != 'plan'},
                         ensure_ascii=False, indent=2, default=str)
        self.wish_txt_out.delete('1.0', 'end')
        self.wish_txt_out.insert('1.0', out[:14000])

    def _start_writeback(self):
        if not self.approve.get():
            messagebox.showwarning('未批准', '请先勾选批准真实写入')
            return
        try:
            op = json.loads(self.op_txt.get('1.0', 'end'))
        except ValueError as e:
            messagebox.showerror('JSON 无效', str(e))
            return
        sid, pid = self.sid_var.get().strip(), self.pid_var.get().strip()
        if not sid or not pid:
            messagebox.showerror('缺少参数', '需要真实 session_id 与 project_id')
            return

        def work():
            try:
                r = backend.real_eda_writeback(sid, pid, op, approved=True,
                                               log=lambda m: self.q.put(('wb', m)))
                self.q.put(('wb', json.dumps(r, ensure_ascii=False, indent=2)))
            except Exception as e:
                self.q.put(('wb', '真实回写失败：' + repr(e)))
        threading.Thread(target=work, daemon=True).start()

    def _refresh_doc_nodes(self, rep):
        t = self.tree
        docs = [os.path.basename(p) for p in rep.get('documents_persisted') or []]
        for node in t.get_children():
            if str(t.item(node, 'text')).startswith('📄'):
                for ch in t.get_children(node):
                    t.delete(ch)
                if docs:
                    for d_ in docs:
                        t.insert(node, 'end', text=d_, tags=('doc',))
                else:
                    t.insert(node, 'end', text='（本次运行未落盘文档）', tags=('dim',))

    def _drain(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == 'log':
                    msg, tag = val
                    self._log(msg, tag)
                elif kind == 'card':
                    var, info, color = val
                    var.config(text=info.get('label', ''), fg=color)
                elif kind == 'status':
                    self.status.set(val)
                elif kind == 'enable_run':
                    self.run_btn.config(state='normal')
                elif kind == 'wb':
                    self.wb_txt.insert('end', val + '\n')
                    self.wb_txt.see('end')
                elif kind == 'project_loaded':
                    self._on_project_loaded(val)
                elif kind == 'real_on':
                    self.real_var.set(True)
                elif kind == 'real_img':
                    png, meta, proj = val
                    if proj and proj != self.path_var.get().strip():
                        continue  # 工程已切换：丢弃过期真实图，防止张冠李戴
                    self.real_var.set(True)
                    self._pv_show_real(png, reset=True)
                elif kind == 'wishful_plan':
                    self._on_wishful_plan(val)
                elif kind == 'wishful_result':
                    self._on_wishful_result(val)
                elif kind == 'wishful_project':
                    self.path_var.set(val)
                elif kind == 'wishful_done':
                    self.wish_run_btn.config(state='normal')
                elif kind == 'result':
                    res = val
                    rep = res['report']
                    self.ri_var.set(f"RI：{rep['initial']['ri']} → {rep['final']['ri']}（{rep['final']['grade']}）"
                                    f"｜LLM {'真实' if res['real_flags']['llm'] else '降级'}"
                                    f"｜立创 {'真实' if res['real_flags']['lcsc'] else '降级'}")
                    for k, v in rep['final']['sub'].items():
                        self.ri_tree.insert('', 'end', values=(k, v['score'], v['weight']))
                    for line in res['supply_lines']:
                        cells = [c.strip() for c in line.strip('|').split('|')]
                        if len(cells) == 3:
                            self.sup_tree.insert('', 'end', values=cells)
                    self.diag_txt.delete('1.0', 'end')
                    for e in rep.get('diagnostics') or []:
                        self.diag_txt.insert('end', f"{e['code']}: {e['message']}\n")
                    if not rep.get('diagnostics'):
                        self.diag_txt.insert('end', '无诊断事件\n')
                    self._refresh_doc_nodes(rep)
                    self._refresh_reports()
        except queue.Empty:
            pass
        self.root.after(120, self._drain)


if __name__ == '__main__':
    backend.load_user_env()
    root = tk.Tk()
    App(root)
    root.mainloop()
