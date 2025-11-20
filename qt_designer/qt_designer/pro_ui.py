# -*- coding: utf-8 -*-
"""专业化 UI 主实现与样式集合。

包含：
- 随机数据源 `RandomSource`（演示/联调用）；
- 卡片容器 `Card`；
- 主窗口 `ProWindow` 及菜单/工具栏/数据源接入与更新逻辑；
- 多套样式常量与部分备份实现片段（文件较长，便于比对演进）。
"""

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt, QObject, pyqtSignal, QThread, QTimer, QSettings
from PyQt5.QtGui import QPalette, QColor, QFont, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QFrame, QTableWidget, QTableWidgetItem, QProgressBar, QPushButton,
    QFormLayout, QGroupBox, QToolBar, QAction, QFileDialog, QTabWidget,
    QStyle, QLineEdit, QInputDialog, QSplitter, QSizePolicy
)
from typing import Optional, List, Dict, Any, Callable
import html
import json
import os
import csv
from datetime import datetime

try:
    from mutil_gen import (
        get_enemy_info, get_ally_info, get_self_info, get_warning_text,
        get_comm_status, get_memory_usage, get_cpu_usage
    )
except ImportError:
    # 如果mutil_gen模块不可用，定义空函数作为fallback
    def get_enemy_info(): return []
    def get_ally_info(): return []
    def get_self_info(): return {}
    def get_warning_text(): return ""
    def get_comm_status(): return ""
    def get_memory_usage(): return 0
    def get_cpu_usage(): return 0


def apply_fusion_dark(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(38, 38, 43))
    palette.setColor(QPalette.WindowText, Qt.white)
    palette.setColor(QPalette.Base, QColor(28, 28, 32))
    palette.setColor(QPalette.Text, Qt.white)
    palette.setColor(QPalette.Button, QColor(38, 38, 43))
    palette.setColor(QPalette.ButtonText, Qt.white)
    palette.setColor(QPalette.Highlight, QColor(42, 130, 218))
    palette.setColor(QPalette.HighlightedText, Qt.black)
    app.setPalette(palette)


APP_QSS = """
QMainWindow { background-color: #26262b; }
QFrame#card { background:#2f3036; border:1px solid #3b3c44; border-radius:12px; }
QLabel[variant="title"] { color:#cfe6ff; font-size:18px; font-weight:700; border-left:4px solid #2a82da; padding-left:8px; }
QProgressBar { border:1px solid #3b3c44; border-radius:8px; background:#1d1e22; color:#dfe7ef; text-align:center; }
QProgressBar::chunk { border-radius:8px; background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #2a82da, stop:1 #6fb1ff); }
QHeaderView::section { background:#2a2d31; color:#cfd8e3; padding:6px 8px; border:0px; border-bottom:1px solid #3a3d42; }
QTableWidget { gridline-color:#3a3d42; selection-background-color:rgba(42,130,218,0.35); selection-color:#ffffff; }
"""


class RandomSource(QObject):
    """基于 QTimer 的轻量随机数据源，用于演示与联调。"""
    dataReady = pyqtSignal(dict)
    runningChanged = pyqtSignal(bool)

    def __init__(self, interval_ms: int = 1000, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._interval_ms = interval_ms
        self._timer: Optional[QTimer] = None
        self._running = False

    @QtCore.pyqtSlot()
    def start(self):
        """启动内部定时器并定期发出随机数据。"""
        if self._running:
            return
        if self._timer is None:
            self._timer = QTimer(self)
            self._timer.setInterval(self._interval_ms)
            self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._running = True
        self.runningChanged.emit(True)

    @QtCore.pyqtSlot()
    def stop(self):
        """停止定时器并广播运行状态变化。"""
        if not self._running:
            return
        if self._timer is not None:
            self._timer.stop()
        self._running = False
        self.runningChanged.emit(False)

    @QtCore.pyqtSlot()
    def _tick(self):
        """定时采样并通过 dataReady 发出一帧数据。"""
        try:
            d = {
                "enemy_info": get_enemy_info(),
                "ally_info": get_ally_info(),
                "self_info": get_self_info(),
                "string_1": get_warning_text(),
                "string_2": get_comm_status(),
                "memory_usage": get_memory_usage(),
                "cpu_usage": get_cpu_usage(),
            }
            self.dataReady.emit(d)
        except Exception as e:
            print("随机源异常:", e)


class Card(QFrame):
    """统一卡片容器：可选标题 + 内容区布局。"""

    def __init__(self, title: Optional[str] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)
        if title:
            t = QLabel(title)
            t.setProperty("variant", "title")
            lay.addWidget(t)
        self.body_layout = QVBoxLayout()
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(self.body_layout)


class ProWindow(QMainWindow):
    """卡片化信息展示窗口：包含表格、进度条、状态栏与数据源接入。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("信息展示面板")
        # 使用新的专业化界面初始化
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        # 使用 QSplitter 支持上下拖拽三部分的高度占比
        self._main_layout = QVBoxLayout(self.central_widget)
        self._main_layout.setContentsMargins(12, 12, 12, 12)
        self._main_layout.setSpacing(12)

        # 顶部：按照之前布局（敌方信息×2列、系统资源、实时告警）
        self.card_enemy = Card("敌方信息")
        self.tbl_enemy = QTableWidget(0, 6)
        self.tbl_enemy.setHorizontalHeaderLabels(["Name", "Lon", "Lat", "Alt", "Speed", "Dir"])
        self.tbl_enemy.verticalHeader().setVisible(False)
        self.tbl_enemy.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_enemy.horizontalHeader().setStretchLastSection(True)
        self.card_enemy.body_layout.addWidget(self.tbl_enemy)

        self.card_system = Card("系统资源")
        sys_v = QVBoxLayout()
        self.progress_mem = QProgressBar()
        self.progress_mem.setFormat("内存占用率：%p%")
        self.progress_cpu = QProgressBar()
        self.progress_cpu.setFormat("CPU占用率：%p%")
        sys_v.addWidget(self.progress_mem)
        sys_v.addWidget(self.progress_cpu)
        self.card_system.body_layout.addLayout(sys_v)

        self.card_alert = Card("实时告警")
        self.lbl_alert = QLabel("-")
        self.lbl_alert.setWordWrap(True)
        self.card_alert.body_layout.addWidget(self.lbl_alert)

        # 中部：图片（按 pic.jpg 显示风格，作为中部视觉主体）
        self.card_center = Card("中部展示")
        self.lbl_center = QLabel()
        self.lbl_center.setAlignment(Qt.AlignCenter)
        self.lbl_center.setMinimumHeight(260)
        self.card_center.body_layout.addWidget(self.lbl_center)
        # 默认以艺术字展示标题
        self.set_center_title("智能空战火力打击小助手")

        # 底部：自身信息、通信状态、友方信息×跨两列（与之前布局一致）
        self.card_self = Card("自身信息")
        form = QFormLayout()
        self.lbl_lon = QLabel("-")
        self.lbl_lat = QLabel("-")
        self.lbl_alt = QLabel("-")
        self.lbl_spd = QLabel("-")
        self.lbl_dir = QLabel("-")
        form.addRow("Longitude:", self.lbl_lon)
        form.addRow("Latitude:", self.lbl_lat)
        form.addRow("Altitude:", self.lbl_alt)
        form.addRow("Speed:", self.lbl_spd)
        form.addRow("Direction:", self.lbl_dir)
        self.card_self.body_layout.addLayout(form)

        # 通信状态（string_2）
        self.card_status = Card("通信状态")
        self.lbl_status = QLabel("-")
        self.lbl_status.setWordWrap(True)
        self.card_status.body_layout.addWidget(self.lbl_status)

        # 友方表
        self.card_ally = Card("友方信息")
        self.tbl_ally = QTableWidget(0, 6)
        self.tbl_ally.setHorizontalHeaderLabels(["Name", "Lon", "Lat", "Alt", "Speed", "Dir"])
        self.tbl_ally.verticalHeader().setVisible(False)
        self.tbl_ally.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_ally.horizontalHeader().setStretchLastSection(True)
        self.card_ally.body_layout.addWidget(self.tbl_ally)

        # 顶部容器（保留原三卡片的网格布局）
        top_widget = QWidget()
        top_grid = QGridLayout(top_widget)
        top_grid.setContentsMargins(0, 0, 0, 0)
        top_grid.setHorizontalSpacing(12)
        top_grid.setVerticalSpacing(12)
        top_grid.addWidget(self.card_enemy, 0, 0, 1, 2)
        top_grid.addWidget(self.card_system, 0, 2, 1, 1)
        top_grid.addWidget(self.card_alert, 0, 3, 1, 1)
        top_grid.setColumnStretch(0, 3)
        top_grid.setColumnStretch(1, 2)
        top_grid.setColumnStretch(2, 2)
        top_grid.setColumnStretch(3, 2)

        # 底部容器（保留原三卡片的网格布局）
        bottom_widget = QWidget()
        bottom_grid = QGridLayout(bottom_widget)
        bottom_grid.setContentsMargins(0, 0, 0, 0)
        bottom_grid.setHorizontalSpacing(12)
        bottom_grid.setVerticalSpacing(12)
        bottom_grid.addWidget(self.card_self, 0, 0, 1, 1)
        bottom_grid.addWidget(self.card_status, 0, 1, 1, 1)
        bottom_grid.addWidget(self.card_ally, 0, 2, 1, 2)
        bottom_grid.setColumnStretch(0, 1)
        bottom_grid.setColumnStretch(1, 1)
        bottom_grid.setColumnStretch(2, 2)
        bottom_grid.setColumnStretch(3, 2)

        # 创建垂直分割器，加入 顶部/中部/底部 三部分
        self._splitter = QSplitter(Qt.Vertical)
        self._splitter.setHandleWidth(12)
        self._splitter.setChildrenCollapsible(False)
        self._splitter.setOpaqueResize(True)
        # 明确设置可扩展的尺寸策略，确保可拖拽后能按比例分配
        top_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.card_center.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        bottom_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._splitter.addWidget(top_widget)
        self._splitter.addWidget(self.card_center)
        self._splitter.addWidget(bottom_widget)
        # 设置伸缩权重与初始尺寸（根据窗口大小动态分配）
        self._splitter.setStretchFactor(0, 3)
        self._splitter.setStretchFactor(1, 4)
        self._splitter.setStretchFactor(2, 3)
        self._splitter.setSizes([300, 360, 300])

        self._main_layout.addWidget(self._splitter)
        # 恢复上次分隔比例
        self._restore_splitter_sizes()

        # 构建菜单栏与工具栏
        self._build_menubar()
        self._build_toolbar()
        # 恢复用户偏好（主题/密度）
        self._restore_preferences()

        # 底部加载指示
        self._spinner = QLabel()
        self._spinner_chars = ['⠋','⠙','⠚','⠞','⠖','⠦','⠴','⠲','⠳','⠓']
        self._spinner_idx = 0
        self._spin_timer = QTimer(self)
        self._spin_timer.timeout.connect(self._advance_spinner)
        self._spin_timer.start(120)
        if super().statusBar() is None:
            self.setStatusBar(QtWidgets.QStatusBar(self))
        super().statusBar().addPermanentWidget(self._spinner)

        # 默认接入：TCP客户端模式（连接到服务器）
        self._tcp_thread = QThread(self)
        try:
            from qt_designer.tcp_source import TcpClientWorker
        except Exception:
            from tcp_source import TcpClientWorker
        import os
        listen_flag = os.environ.get("UI_LISTEN") == "1"
        host = os.environ.get("UI_HOST", "127.0.0.1")
        try:
            port = int(os.environ.get("UI_PORT", "9001"))
        except Exception:
            port = 9001
        self._tcp_worker = TcpClientWorker(host=host, port=port, listen_mode=listen_flag, reconnect_sec=3.0)
        self._tcp_worker.moveToThread(self._tcp_thread)
        self._tcp_thread.started.connect(self._tcp_worker.start)
        self._tcp_worker.dataReady.connect(self._on_data)
        self._tcp_worker.statusChanged.connect(lambda msg, ok: self._spinner.setText(f"TCP: {msg}"))
        self._tcp_thread.start()

    # 对外接口：设置中部图片
    def set_center_image(self, image_path: str, width: Optional[int]) -> None:
        """在中部卡片显示图片；若未指定宽度则按卡片宽度自适应。"""
        pix = QPixmap(image_path)
        if pix.isNull():
            self.lbl_center.setText("图片加载失败")
            return
        if width:
            pix = pix.scaledToWidth(width, Qt.SmoothTransformation)
        else:
            card_w = max(200, self.card_center.width() - 24)
            pix = pix.scaledToWidth(card_w, Qt.SmoothTransformation)
        self.lbl_center.setPixmap(pix)

    # 对外接口：以艺术字方式展示标题
    def set_center_title(self, title: str) -> None:
        """在中部卡片以富文本艺术字展示标题。"""
        # 若之前显示了图片，先清空，避免叠加
        self.lbl_center.setPixmap(QPixmap())
        t = html.escape(title)
        # 使用半透明深色背景条 + 高亮字体（青色）+ 多层投影，显著提升对比度
        html_text = f"""
        <div style="display:flex;align-items:center;justify-content:center;height:100%;text-align:center;">
            <div style="
                display:inline-block;
                padding: 14px 22px;
                background: transparent;
                border: none;
                border-radius: 14px;
            ">
                <div style="
                    font-family:'Microsoft YaHei UI','Segoe UI','PingFang SC','Hiragino Sans GB',sans-serif;
                    font-size: 54px;
                    font-weight: 700;
                    letter-spacing: 2px;
                    color: #0ea5e9;
                ">{t}</div>
            </div>
        </div>
        """
        self.lbl_center.setTextFormat(Qt.RichText)
        self.lbl_center.setText(html_text)

    # 对外接口：直接注入一条数据（来自任意传输通道）
    @QtCore.pyqtSlot(dict)
    def ingest_data(self, data: Dict[str, Any]) -> None:
        """外部调用：将一条数据送入 UI 刷新逻辑。"""
        self._on_data(data)

    # 对外接口：连接一个外部数据源（需发出 dataReady(dict) 信号）
    def connect_data_source(self, worker: QObject, thread: Optional[QThread] = None) -> None:
        """连接带有 `dataReady(dict)` 信号的 worker 到窗口，并在独立线程运行。"""
        if thread is None:
            thread = QThread(self)
        worker.moveToThread(thread)
        if hasattr(worker, 'start'):
            thread.started.connect(getattr(worker, 'start'))
        if hasattr(worker, 'dataReady'):
            getattr(worker, 'dataReady').connect(self._on_data)
        thread.start()

    # 数据刷新
    @QtCore.pyqtSlot(dict)
    def _on_data(self, data: Dict[str, Any]) -> None:
        """统一数据入口：解析字段并更新表格/文本/进度条。"""
        try:
            enemy = data.get("enemy_info", []) or []
            ally = data.get("ally_info", []) or []
            self_info = data.get("self_info", {}) or {}
            # 实时告警优先展示 missle 字段（str），无则回退 string_1
            string_1 = str(data.get("missle", data.get("string_1", "")))
            string_2 = str(data.get("act_explain", data.get("string_2", "")))
            # CPU和内存使用率现在由硬件监控模块提供，不再从TCP数据中获取
            # mem = int(data.get("memory_usage", 0) or 0)
            # cpu = int(data.get("cpu_usage", 0) or 0)

            self._fill_table(self.tbl_enemy, enemy)
            self._fill_table(self.tbl_ally, ally)
            self._update_self(self_info)
            self.lbl_alert.setText(string_1 or "-")
            self.lbl_status.setText(string_2 or "-")
            # self.progress_mem.setValue(max(0, min(mem, 100)))
            # self.progress_cpu.setValue(max(0, min(cpu, 100)))
        except Exception as e:
            print("UI 更新异常:", e)

    def _fill_table(self, table: QTableWidget, rows: List[Dict[str, Any]]) -> None:
        """按固定列头将 `rows` 渲染到 `table`。"""
        headers = ["name", "longitude", "latitude", "altitude", "speed", "direction"]
        table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, key in enumerate(headers):
                item = QTableWidgetItem(str(row.get(key, "")))
                item.setTextAlignment(Qt.AlignCenter)
                table.setItem(r, c, item)

    def _update_self(self, info: Dict[str, Any]) -> None:
        """更新底部自身信息标签。"""
        self.lbl_lon.setText(str(info.get("longitude", "-")))
        self.lbl_lat.setText(str(info.get("latitude", "-")))
        self.lbl_alt.setText(str(info.get("altitude", "-")))
        self.lbl_spd.setText(str(info.get("speed", "-")))
        self.lbl_dir.setText(str(info.get("direction", "-")))

    def _advance_spinner(self) -> None:
        """驱动状态栏字符旋转动画。"""
        self._spinner_idx = (self._spinner_idx + 1) % len(self._spinner_chars)
        self._spinner.setText(f"{self._spinner_chars[self._spinner_idx]} 刷新中")

    # ---------- 分隔比例 持久化 ----------
    def _restore_splitter_sizes(self) -> None:
        try:
            st = QSettings('TCCS', 'UI')
            sizes_str = st.value('splitter/sizes')
            if sizes_str and hasattr(self, '_splitter') and self._splitter:
                # QSettings 可能返回 QByteArray 或 list，统一转换为 list[int]
                if isinstance(sizes_str, (list, tuple)):
                    sizes = [int(x) for x in sizes_str]
                else:
                    # 兼容字符串形式，如 "300,360,300"
                    sizes = [int(x) for x in str(sizes_str).split(',') if str(x).strip().isdigit()]
                if sizes and all(x > 0 for x in sizes):
                    self._splitter.setSizes(sizes)
        except Exception:
            pass

    # ---------- 偏好：主题/密度 ----------
    def _restore_preferences(self) -> None:
        try:
            st = QSettings('TCCS', 'UI')
            theme = st.value('prefs/theme', 'light')
            density = st.value('prefs/density', 'standard')
            self.apply_theme(theme if isinstance(theme, str) else 'light')
            self.apply_density(density if isinstance(density, str) else 'standard')
        except Exception:
            pass

    def apply_theme(self, name: str) -> None:
        app = QApplication.instance()
        if not app:
            return
        name = (name or 'light').lower()
        if name in ('dark', 'mil', 'red'):
            app.setStyleSheet(APP_STYLESHEET)
        else:
            # 默认亮色
            app.setStyleSheet(APP_STYLESHEET_LIGHT)
            name = 'light'
        try:
            st = QSettings('TCCS', 'UI')
            st.setValue('prefs/theme', name)
        except Exception:
            pass

    def apply_density(self, mode: str):
        app = QApplication.instance()
        if not app:
            return
        size_map = {'compact': 9, 'standard': 10, 'spacious': 11}
        app.setFont(QFont('Microsoft YaHei UI', size_map.get((mode or 'standard'), 10)))
        try:
            st = QSettings('TCCS', 'UI')
            st.setValue('prefs/density', mode or 'standard')
        except Exception:
            pass

    # ---------- 菜单/工具栏 ----------
    def _build_menubar(self) -> None:
        mb = self.menuBar()
        # 文件
        m_file = mb.addMenu('文件(&F)')
        act_open = QAction('打开数据文件...', self)
        act_open.triggered.connect(self._open_data_file)
        m_file.addAction(act_open)

        act_export_enemy = QAction('导出敌方CSV', self)
        act_export_enemy.triggered.connect(lambda: self._export_table_csv(self.tbl_enemy, 'enemy'))
        m_file.addAction(act_export_enemy)

        act_export_ally = QAction('导出友方CSV', self)
        act_export_ally.triggered.connect(lambda: self._export_table_csv(self.tbl_ally, 'ally'))
        m_file.addAction(act_export_ally)

        m_file.addSeparator()
        act_shot = QAction('界面截图', self)
        act_shot.setShortcut('Ctrl+S')
        act_shot.triggered.connect(self._take_screenshot)
        m_file.addAction(act_shot)

        m_file.addSeparator()
        act_exit = QAction('退出(&Q)', self)
        act_exit.setShortcut('Ctrl+Q')
        act_exit.triggered.connect(self.close)
        m_file.addAction(act_exit)

        # 视图
        m_view = mb.addMenu('视图(&V)')
        act_full = QAction('全屏切换 (F11)', self)
        act_full.setShortcut('F11')
        act_full.triggered.connect(self._toggle_fullscreen)
        m_view.addAction(act_full)

        act_reset = QAction('重置布局', self)
        act_reset.triggered.connect(self._reset_layout)
        m_view.addAction(act_reset)

        # 工具
        m_tools = mb.addMenu('工具(&T)')
        m_theme = m_tools.addMenu('主题')
        for key, text in (('light','亮色'), ('dark','暗色')):
            a = QAction(text, self)
            a.triggered.connect(lambda _, k=key: self.apply_theme(k))
            m_theme.addAction(a)

        m_density = m_tools.addMenu('界面密度')
        for key, text in (('compact','紧凑'), ('standard','标准'), ('spacious','宽松')):
            a = QAction(text, self)
            a.triggered.connect(lambda _, k=key: self.apply_density(k))
            m_density.addAction(a)

        # 帮助
        m_help = mb.addMenu('帮助(&H)')
        act_about = QAction('关于', self)
        act_about.triggered.connect(self._show_about)
        m_help.addAction(act_about)

    def _build_toolbar(self) -> None:
        tb = self.addToolBar('主工具栏')
        tb.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        tb.setIconSize(QtCore.QSize(20, 20))

        act_toggle = tb.addAction('暂停/继续', self._on_toggle)
        act_toggle.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_MediaPlay))

        act_refresh = tb.addAction('刷新', lambda: None)
        act_refresh.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_BrowserReload))

        tb.addSeparator()
        act_shot = tb.addAction('截图', self._take_screenshot)
        act_shot.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_DialogSaveButton))

    # ---------- 菜单动作实现 ----------
    def _open_data_file(self):
        path, _ = QFileDialog.getOpenFileName(self, '选择数据文件', '', 'JSON Files (*.json);;All Files (*.*)')
        if not path:
            return
        # 切换到文件数据源（沿用已有 FileWorker 格式）
        try:
            with open(path, 'r', encoding='utf-8') as f:
                d = json.load(f)
            self.ingest_data(d)
            # 记住最近使用文件
            st = QSettings('TCCS', 'UI')
            st.setValue('prefs/last_file', path)
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, '读取失败', f'无法读取文件:\n{e}')

    def _export_table_csv(self, table: QTableWidget, prefix: str):
        try:
            os.makedirs('exports', exist_ok=True)
            now = datetime.now().strftime('%Y%m%d_%H%M%S')
            path = os.path.join('exports', f'{prefix}_{now}.csv')
            with open(path, 'w', newline='', encoding='utf-8-sig') as f:
                w = csv.writer(f)
                # headers
                headers = [table.horizontalHeaderItem(i).text() for i in range(table.columnCount())]
                w.writerow(headers)
                for r in range(table.rowCount()):
                    row = []
                    for c in range(table.columnCount()):
                        it = table.item(r, c)
                        row.append(it.text() if it else '')
                    w.writerow(row)
            QtWidgets.QMessageBox.information(self, '导出成功', f'CSV 已保存至:\n{os.path.abspath(path)}')
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, '导出失败', f'导出出错:\n{e}')

    def _take_screenshot(self):
        try:
            os.makedirs('exports', exist_ok=True)
            pix = self.centralWidget().grab()
            path = os.path.join('exports', f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            pix.save(path)
            QtWidgets.QMessageBox.information(self, '截图成功', f'图片已保存至:\n{os.path.abspath(path)}')
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, '截图失败', f'截图出错:\n{e}')

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _reset_layout(self):
        try:
            self._splitter.setSizes([300, 360, 300])
            self._save_splitter_sizes()
        except Exception:
            pass

    def _show_about(self):
        QtWidgets.QMessageBox.information(self, '关于', '智能空战火力打击小助手\nTactical Command & Control System')
    def _save_splitter_sizes(self) -> None:
        try:
            if hasattr(self, '_splitter') and self._splitter:
                sizes = self._splitter.sizes()
                st = QSettings('TCCS', 'UI')
                st.setValue('splitter/sizes', sizes)
        except Exception:
            pass

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        try:
            # 停止所有可能的线程/定时器（避免跨线程停止定时器）
            try:
                if hasattr(self, '_rand_worker'):
                    QtCore.QMetaObject.invokeMethod(self._rand_worker, 'stop', QtCore.Qt.QueuedConnection)
            except Exception:
                pass
            try:
                if hasattr(self, '_rand_thread'):
                    self._rand_thread.quit()
                    self._rand_thread.wait(1000)
            except Exception:
                pass
            try:
                if hasattr(self, 'tcpWorker'):
                    QtCore.QMetaObject.invokeMethod(self.tcpWorker, 'stop', QtCore.Qt.QueuedConnection)
            except Exception:
                pass
            try:
                if hasattr(self, 'fileWorker'):
                    QtCore.QMetaObject.invokeMethod(self.fileWorker, 'stop', QtCore.Qt.QueuedConnection)
            except Exception:
                pass
            try:
                if hasattr(self, '_worker'):
                    QtCore.QMetaObject.invokeMethod(self._worker, 'stop', QtCore.Qt.QueuedConnection)
            except Exception:
                pass
            try:
                if hasattr(self, 'tcpThread'):
                    self.tcpThread.quit()
                    self.tcpThread.wait(1500)
            except Exception:
                pass
            try:
                if hasattr(self, 'fileThread'):
                    self.fileThread.quit()
                    self.fileThread.wait(1500)
            except Exception:
                pass
            try:
                self._thread.quit()
                self._thread.wait(1500)
            except Exception:
                pass
        finally:
            try:
                if hasattr(self, '_save_window_layout'):
                    self._save_window_layout()
            except Exception:
                pass
            try:
                if hasattr(self, '_save_splitter_sizes'):
                    self._save_splitter_sizes()
            except Exception:
                pass
            return super().closeEvent(event)


def main() -> None:
    """应用入口：设置样式后创建并显示主窗口。"""
    import sys
    # 高DPI支持
    try:
        from PyQt5 import QtCore as _QtCore
        _QtCore.QCoreApplication.setAttribute(_QtCore.Qt.AA_EnableHighDpiScaling, True)
        _QtCore.QCoreApplication.setAttribute(_QtCore.Qt.AA_UseHighDpiPixmaps, True)
    except Exception:
        pass
    app = QApplication(sys.argv)
    # 默认亮色主题
    app.setStyleSheet(APP_STYLESHEET_LIGHT)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    win = ProWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    # 延迟入口：实际入口在文件末尾，确保样式常量与类已定义
    pass

# -*- coding: utf-8 -*-

from PyQt5 import QtCore, QtGui, QtWidgets
from PyQt5.QtCore import Qt, QObject, pyqtSignal, QThread, QTimer
from PyQt5.QtGui import QPalette, QColor, QFont, QPixmap
from PyQt5.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QFrame,
    QTableWidget,
    QTableWidgetItem,
    QProgressBar,
    QPushButton,
    QGroupBox,
    QFormLayout,
    QToolBar,
    QAction,
    QFileDialog,
    QTabWidget,
    QStyle,
    QLineEdit,
    QSplitter,
    QSizePolicy,
)
from typing import Optional, List, Dict, Any, Callable
import html
import json
import os

# 随机自测源：依赖 mutil_gen，仅用于"随机源（函数）"自测
# 注意：这些函数已经在文件开头导入，这里不需要重复导入

def fetch_all():
    return {
        "enemy_info": get_enemy_info(),
        "ally_info": get_ally_info(),
        "self_info": get_self_info(),
        "string_1": get_warning_text(),
        "string_2": get_comm_status(),
        "memory_usage": get_memory_usage(),
        "cpu_usage": get_cpu_usage(),
    }


class DataWorker(QObject):
    dataReady = pyqtSignal(dict)
    runningChanged = pyqtSignal(bool)

    def __init__(self, interval_ms: int = 1000, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._interval_ms = interval_ms
        self._timer: Optional[QTimer] = None
        self._running = False

    @QtCore.pyqtSlot()
    def start(self):
        if not self._running:
            if self._timer is None:
                self._timer = QTimer(self)
                self._timer.setInterval(self._interval_ms)
                self._timer.timeout.connect(self._on_timeout)
            self._timer.start()
            self._running = True
            self.runningChanged.emit(True)

    @QtCore.pyqtSlot()
    def stop(self):
        if self._running:
            if self._timer is not None:
                self._timer.stop()
            self._running = False
            self.runningChanged.emit(False)

    def toggle(self):
        if self._running:
            self.stop()
        else:
            self.start()

    @QtCore.pyqtSlot()
    def _on_timeout(self):
        try:
            data = fetch_all() if callable(fetch_all) else {}
            self.dataReady.emit(data)
        except Exception as exc:
            # 失败时不抛出，避免线程中断
            print("数据抓取异常:", exc)


class FileWorker(QObject):
    dataReady = pyqtSignal(dict)
    runningChanged = pyqtSignal(bool)

    def __init__(self, file_path: str = "data.json", interval_ms: int = 1000, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._file_path = file_path
        self._interval_ms = interval_ms
        self._timer: Optional[QTimer] = None
        self._running = False

    @QtCore.pyqtSlot()
    def start(self):
        if not self._running:
            if self._timer is None:
                self._timer = QTimer(self)
                self._timer.setInterval(self._interval_ms)
                self._timer.timeout.connect(self._on_timeout)
            self._timer.start()
            self._running = True
            self.runningChanged.emit(True)

    @QtCore.pyqtSlot()
    def stop(self):
        if self._running:
            if self._timer is not None:
                self._timer.stop()
            self._running = False
            self.runningChanged.emit(False)

    @QtCore.pyqtSlot()
    def _on_timeout(self):
        try:
            with open(self._file_path, "r", encoding="utf-8") as f:
                d = json.load(f)
            data = {
                "enemy_info": d.get("enemy_info", []),
                "ally_info": d.get("ally_info", []),
                "self_info": d.get("self_info", {}),
                "string_1": d.get("string_1", ""),
                "string_2": d.get("string_2", ""),
                "memory_usage": int(d.get("memory_usage", 0)),
                "cpu_usage": int(d.get("cpu_usage", 0)),
            }
            self.dataReady.emit(data)
        except Exception as exc:
            print("读取文件失败:", exc)

def apply_fusion_dark(app: QApplication):
    app.setStyle("Fusion")
    dark_palette = QPalette()
    dark_color = QColor(45, 45, 45)
    disabled_color = QColor(127, 127, 127)
    highlight_color = QColor(42, 130, 218)

    dark_palette.setColor(QPalette.Window, dark_color)
    dark_palette.setColor(QPalette.WindowText, Qt.white)
    dark_palette.setColor(QPalette.Base, QColor(30, 30, 30))
    dark_palette.setColor(QPalette.AlternateBase, dark_color)
    dark_palette.setColor(QPalette.ToolTipBase, Qt.white)
    dark_palette.setColor(QPalette.ToolTipText, Qt.white)
    dark_palette.setColor(QPalette.Text, Qt.white)
    dark_palette.setColor(QPalette.Disabled, QPalette.Text, disabled_color)
    dark_palette.setColor(QPalette.Button, dark_color)
    dark_palette.setColor(QPalette.ButtonText, Qt.white)
    dark_palette.setColor(QPalette.Disabled, QPalette.ButtonText, disabled_color)
    dark_palette.setColor(QPalette.BrightText, Qt.red)
    dark_palette.setColor(QPalette.Highlight, highlight_color)
    dark_palette.setColor(QPalette.HighlightedText, Qt.black)

    app.setPalette(dark_palette)


# 默认暗色主题样式
APP_STYLESHEET = """
QMainWindow {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #1a1d23, stop:0.5 #0f1419, stop:1 #0a0d12);
    color: #e8eaed;
}

QMenuBar {
    background: #1a1d23;
    color: #dfe3e8;
    padding: 6px 10px;
}
QMenuBar::item {
    padding: 6px 12px;
    background: transparent;
}
QMenuBar::item:selected {
    background: rgba(66,133,244,0.15);
    border-radius: 8px;
}
QMenu {
    background: #22262d;
    border: 1px solid #3d4147;
    padding: 6px;
}
QMenu::item {
    padding: 8px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background: rgba(66,133,244,0.20);
}

QToolBar {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2a2d33, stop:1 #1f2228);
    spacing: 12px;
    padding: 8px 16px;
    border: none;
    border-bottom: 2px solid #3d4147;
}
QToolBar QToolButton {
    color: #e8eaed;
    padding: 10px 16px;
    border-radius: 10px;
    font-weight: 600;
    font-size: 13px;
    border: 1px solid transparent;
    background: rgba(255,255,255,0.05);
}
QToolBar QToolButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4285f4, stop:1 #1a73e8);
    border: 1px solid rgba(66,133,244,0.3);
}
QToolBar QToolButton:pressed {
    background: #1557b0;
    transform: translateY(1px);
}

QStatusBar {
    background: #161a1f;
    border-top: 1px solid #2a2d33;
}

QFrame#card {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #2a2d33, stop:1 #1f242b);
    border: 1px solid rgba(61,65,71,0.6);
    border-radius: 18px;
}

QFrame#card:hover {
    border: 1px solid rgba(66,133,244,0.4);
    transform: translateY(-2px);
}

QDockWidget {
    titlebar-close-icon: url(none);
    titlebar-normal-icon: url(none);
    background: #1b2026;
    border: 1px solid #2f353d;
}
QDockWidget::title {
    text-align: left;
    padding: 6px 10px;
    background: #22262d;
    border-bottom: 1px solid #2f353d;
}

QGroupBox {
    font-weight: bold;
    border: 1px solid #3d3d3d;
    border-radius: 10px;
    margin-top: 12px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 3px 0 3px;
}

QLabel[variant="title"] {
    font-size: 22px;
    font-weight: 700;
    color: #ffffff;
    border-left: 4px solid #4285f4;
    padding: 12px 0px 12px 16px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, 
        stop:0 rgba(66,133,244,0.15), 
        stop:0.5 rgba(66,133,244,0.08), 
        stop:1 transparent);
    border-radius: 12px;
    margin-bottom: 12px;
    letter-spacing: 0.5px;
}

QLabel[role="chip"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4285f4, stop:1 #1a73e8);
    color: #ffffff;
    border: 1px solid rgba(66,133,244,0.6);
    border-radius: 18px;
    padding: 8px 16px;
    font-weight: 600;
    font-size: 12px;
}

QProgressBar {
    border: 2px solid rgba(61,65,71,0.8);
    border-radius: 16px;
    text-align: center;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, 
        stop:0 #1a1d23, stop:1 #0f1419);
    color: #ffffff;
    font-weight: 600;
    font-size: 14px;
    height: 32px;
    padding: 2px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #4285f4, stop:0.5 #1a73e8, stop:1 #0ea5e9);
    border-radius: 14px;
}

QHeaderView::section {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #3d4147, stop:1 #2a2d33);
    color: #ffffff;
    padding: 12px 16px;
    border: none;
    border-bottom: 2px solid #4285f4;
    font-weight: 700;
    font-size: 13px;
}
QTableWidget {
    gridline-color: rgba(61,65,71,0.4);
    selection-background-color: rgba(66,133,244,0.3);
    selection-color: #ffffff;
    alternate-background-color: rgba(255,255,255,0.02);
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, 
        stop:0 #1f242b, stop:1 #1a1d23);
    border: 1px solid rgba(61,65,71,0.6);
    border-radius: 14px;
}
QTableWidget::item {
    padding: 12px 14px;
    border-bottom: 1px solid rgba(61,65,71,0.2);
    font-size: 13px;
    font-weight: 500;
}
QTableWidget::item:hover {
    background: rgba(66,133,244,0.08);
    border-radius: 6px;
}
QTableWidget::item:selected {
    background: rgba(66,133,244,0.25);
    border-radius: 6px;
}

QScrollBar:vertical {
    background: #222;
    width: 10px;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: #3d3d3d;
    min-height: 40px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: #4b4b4b;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px; /* 隐藏上下按钮 */
}

QScrollBar:horizontal {
    background: #222;
    height: 10px;
    margin: 0px;
}
QScrollBar::handle:horizontal {
    background: #3d3d3d;
    min-width: 40px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal:hover {
    background: #4b4b4b;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

QLineEdit {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #252932, stop:1 #1f242b);
    border: 2px solid #3d4147;
    border-radius: 10px;
    padding: 12px 16px;
    color: #ffffff;
    font-size: 14px;
    font-weight: 500;
}
QLineEdit:focus {
    border: 2px solid #4285f4;
    background: #1f242b;
}
QLineEdit::placeholder {
    color: #9aa0a6;
    font-style: italic;
}

QComboBox {
    background: #1f242b;
    border: 1px solid #3d4147;
    border-radius: 10px;
    padding: 8px 12px;
    color: #e8eaed;
}
QComboBox QListView { background:#1f242b; border:1px solid #3d4147; }
/* 分隔条（暗色主题） */
QSplitter::handle {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 rgba(66,133,244,0.15), stop:1 rgba(14,165,233,0.15));
    border: 1px solid rgba(66,133,244,0.3);
    border-radius: 6px;
}
QSplitter::handle:vertical {
    height: 12px;
    margin: 6px 0;
}
QSplitter::handle:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 rgba(66,133,244,0.25), stop:1 rgba(14,165,233,0.25));
    border: 1px solid rgba(66,133,244,0.5);
}
"""

# 亮色主题样式
APP_STYLESHEET_LIGHT = """
QMainWindow {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #f2f5f9, stop:1 #e8edf5);
}

QMenuBar { background:#ffffff; color:#243b53; padding:6px 10px; }
QMenuBar::item { padding:6px 12px; }
QMenuBar::item:selected { background: rgba(42,130,218,0.12); border-radius:8px; }
QMenu { background:#ffffff; border:1px solid #e1e7ef; padding:6px; }
QMenu::item { padding:8px 14px; border-radius:6px; }
QMenu::item:selected { background: rgba(42,130,218,0.12); }

QToolBar {
    background: #ffffff;
    spacing: 8px;
    padding: 6px 10px;
    border-bottom: 1px solid #dfe7ef;
}
QToolBar QToolButton {
    color: #2a3b4c;
    padding: 6px 10px;
    border-radius: 8px;
}
QToolBar QToolButton:hover {
    background: rgba(42,130,218,0.10);
}
QToolBar QToolButton:pressed {
    background: rgba(42,130,218,0.18);
}

QFrame#card {
    background: #ffffff;
    border: 1px solid #e1e7ef;
    border-radius: 12px;
}

QLCDNumber, QLabel[variant="title"] {
    font-size: 18px;
    font-weight: 700;
    color: #243b53;
    border-left: 4px solid #2a82da;
    padding-left: 8px;
}

QLabel[role="chip"] {
    background: rgba(42,130,218,0.10);
    color: #2a3b4c;
    border: 1px solid rgba(42,130,218,0.30);
    border-radius: 14px;
    padding: 6px 10px;
}

QProgressBar {
    border: 1px solid #dfe7ef;
    border-radius: 8px;
    text-align: center;
    background: #f5f8fb;
    color: #2a3b4c;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #2a82da, stop:1 #6fb1ff);
    border-radius: 8px;
}

QHeaderView::section {
    background: #f6f8fb;
    color: #334e68;
    padding: 6px 8px;
    border: 0px;
    border-bottom: 1px solid #e1e7ef;
}
QTableWidget {
    gridline-color: #e1e7ef;
    selection-background-color: rgba(42,130,218,0.20);
    selection-color: #102a43;
    alternate-background-color: #fafcff;
    background: #ffffff;
    border: 1px solid #e1e7ef;
    border-radius: 10px;
}
QTableWidget::item {
    padding: 4px 6px;
}

QScrollBar:vertical {
    background: #f0f4f8;
    width: 10px;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: #d9e2ec;
    min-height: 40px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: #bcccdc;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background: #f0f4f8;
    height: 10px;
    margin: 0px;
}
QScrollBar::handle:horizontal {
    background: #d9e2ec;
    min-width: 40px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal:hover {
    background: #bcccdc;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

QComboBox { background:#ffffff; border:1px solid #e1e7ef; border-radius:10px; padding:8px 12px; color:#243b53; }
QComboBox QListView { background:#ffffff; border:1px solid #e1e7ef; }
/* 分隔条（亮色主题） */
QSplitter::handle {
    background: rgba(0, 136, 204, 0.08);
    border: 1px solid rgba(0, 136, 204, 0.18);
}
QSplitter::handle:vertical {
    height: 8px;
    margin: 4px 0;
    border-radius: 4px;
}
QSplitter::handle:hover {
    background: rgba(0, 136, 204, 0.16);
}
QCheckBox, QRadioButton { color:#243b53; }
QCheckBox::indicator, QRadioButton::indicator { width:16px; height:16px; border:1px solid #dfe7ef; border-radius:4px; background:#ffffff; }
QCheckBox::indicator:checked { background:#2a82da; border-color:#2a82da; }
QRadioButton::indicator:checked { background:#2a82da; border-color:#2a82da; border-radius:8px; }

QToolTip { background-color:#ffffff; color:#243b53; border:1px solid #e1e7ef; padding:6px 8px; border-radius:6px; }
"""

# 军事绿色霓虹主题
APP_STYLESHEET_MIL_GREEN = """
QMainWindow { background: #0b1d0f; }
QToolBar { background: #0f2b16; border-bottom: 1px solid #174d2a; }
QToolBar QToolButton { color: #e2ffe7; }
QToolBar QToolButton:hover { background: rgba(51, 217, 178, 0.18); }
QFrame#card { background: #0e2615; border: 1px solid #194d2b; border-radius: 12px; }
QLabel[variant="title"] { color: #b8ffca; border-left: 4px solid #33d9b2; }
QLabel[role="chip"] { background: rgba(51,217,178,0.12); color:#d8ffe5; border:1px solid rgba(51,217,178,0.4); }
QProgressBar { background:#08150c; color:#d8ffe5; border:1px solid #1e5a33; }
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #33d9b2, stop:1 #80ffcc); }
QHeaderView::section { background:#0e2615; color:#c8f5d7; border-bottom:1px solid #1e5a33; }
QTableWidget { gridline-color:#1e5a33; selection-background-color:rgba(51,217,178,0.25); selection-color:#ffffff; }
QScrollBar::handle:vertical { background:#1a3d28; }
QScrollBar::handle:vertical:hover { background:#215136; }
QScrollBar::handle:horizontal { background:#1a3d28; }
QScrollBar::handle:horizontal:hover { background:#215136; }
QMenuBar { background:#0f2b16; color:#e2ffe7; }
QMenu { background:#102a18; border:1px solid #194d2b; }
QDockWidget { background:#0e2615; border:1px solid #194d2b; }
QToolTip { background:#0e2615; color:#e2ffe7; border:1px solid #194d2b; }
"""

# 警戒红主题
APP_STYLESHEET_ALERT_RED = """
QMainWindow { background: #1e0b0b; }
QToolBar { background: #2a0f0f; border-bottom: 1px solid #3d1616; }
QToolBar QToolButton { color: #ffe2e2; }
QToolBar QToolButton:hover { background: rgba(232, 93, 117, 0.18); }
QFrame#card { background: #260e0e; border: 1px solid #3d1616; border-radius: 12px; }
QLabel[variant="title"] { color: #ffd2d2; border-left: 4px solid #e85d75; }
QLabel[role="chip"] { background: rgba(232,93,117,0.12); color:#ffe5e5; border:1px solid rgba(232,93,117,0.4); }
QProgressBar { background:#140808; color:#ffe5e5; border:1px solid #4d1b1b; }
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #e85d75, stop:1 #ff9aa2); }
QHeaderView::section { background:#260e0e; color:#ffd7d7; border-bottom:1px solid #4d1b1b; }
QTableWidget { gridline-color:#4d1b1b; selection-background-color:rgba(232,93,117,0.25); selection-color:#ffffff; }
QScrollBar::handle:vertical { background:#3d1a1a; }
QScrollBar::handle:vertical:hover { background:#4b1f1f; }
QScrollBar::handle:horizontal { background:#3d1a1a; }
QScrollBar::handle:horizontal:hover { background:#4b1f1f; }
QMenuBar { background:#2a0f0f; color:#ffe2e2; }
QMenu { background:#260e0e; border:1px solid #3d1616; }
QDockWidget { background:#260e0e; border:1px solid #3d1616; }
QToolTip { background:#260e0e; color:#ffe2e2; border:1px solid #3d1616; }
"""


class Card(QFrame):
    def __init__(self, title: Optional[str] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setFrameStyle(QFrame.StyledPanel | QFrame.Raised)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        if title:
            title_label = QLabel(title)
            title_label.setProperty("variant", "title")
            layout.addWidget(title_label)

        self.body_layout = QVBoxLayout()
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(8)
        layout.addLayout(self.body_layout)


class ProWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("智能空战火力打击小助手 v2.1.0 - Tactical Command & Control System")
        self.setWindowIcon(self.style().standardIcon(self.style().SP_ComputerIcon))
        self.resize(1400, 900)
        self.setMinimumSize(1200, 800)
        
        # 初始化硬件监控模块
        self._init_hardware_monitor()

        # 简洁主界面：参照 pic.jpg 的三行布局
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self._main_layout = QVBoxLayout(self.central_widget)
        self._main_layout.setContentsMargins(12, 12, 12, 12)
        self._main_layout.setSpacing(12)

        # 顶部三块：敌方、系统资源、字符串1（实时告警）
        self.card_enemy = Card("敌方信息")
        self.tbl_enemy = QTableWidget(0, 6)
        self.tbl_enemy.setHorizontalHeaderLabels(["Name", "Lon", "Lat", "Alt", "Speed", "Dir"])
        self.tbl_enemy.verticalHeader().setVisible(False)
        self.tbl_enemy.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_enemy.horizontalHeader().setStretchLastSection(True)
        self.card_enemy.body_layout.addWidget(self.tbl_enemy)

        self.card_system = Card("系统资源")
        sys_v = QVBoxLayout()
        self.progress_mem = QProgressBar()
        self.progress_mem.setFormat("内存占用率：%p%")
        self.progress_cpu = QProgressBar()
        self.progress_cpu.setFormat("CPU占用率：%p%")
        sys_v.addWidget(self.progress_mem)
        sys_v.addWidget(self.progress_cpu)
        self.card_system.body_layout.addLayout(sys_v)

        self.card_alert = Card("实时告警")
        self.lbl_alert = QLabel("-")
        self.lbl_alert.setWordWrap(True)
        self.card_alert.body_layout.addWidget(self.lbl_alert)

        # 中部：标题 + 图片展示区域
        self.card_center = Card()  # 移除标题
        center_layout = QVBoxLayout()
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(4)
        
        # 添加标题
        self.lbl_title = QLabel("智能空战火力打击小助手")
        self.lbl_title.setAlignment(Qt.AlignCenter)
        self.lbl_title.setStyleSheet("""
            QLabel {
                font-family: 'Microsoft YaHei UI', 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', sans-serif;
                font-size: 18px;
                font-weight: 600;
                color: #4285f4;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(66,133,244,0.12), 
                    stop:0.5 rgba(14,165,233,0.15), 
                    stop:1 rgba(59,130,246,0.12));
                border: 1px solid rgba(66,133,244,0.25);
                border-radius: 8px;
                padding: 8px 16px;
                margin: 4px 12px 2px 12px;
                letter-spacing: 0.5px;
            }
        """)
        center_layout.addWidget(self.lbl_title)
        
        # 图片展示区域
        self.lbl_center = QLabel()
        self.lbl_center.setAlignment(Qt.AlignCenter)
        self.lbl_center.setMinimumHeight(300)
        self.lbl_center.setStyleSheet("""
            QLabel {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 rgba(42,130,218,0.08), 
                    stop:0.3 rgba(14,165,233,0.12), 
                    stop:0.7 rgba(59,130,246,0.08), 
                    stop:1 rgba(42,130,218,0.05));
                border: 3px solid qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(66,133,244,0.3), 
                    stop:0.5 rgba(14,165,233,0.4), 
                    stop:1 rgba(59,130,246,0.3));
                border-radius: 20px;
                margin: 8px 12px 12px 12px;
                padding: 16px;
            }
            QLabel:hover {
                border: 3px solid qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(66,133,244,0.5), 
                    stop:0.5 rgba(14,165,233,0.6), 
                    stop:1 rgba(59,130,246,0.5));
            }
        """)
        center_layout.addWidget(self.lbl_center)
        
        self.card_center.body_layout.addLayout(center_layout)
        # 默认展示图片
        self.set_center_image("./qt_designer/assets/2.png", 800)

        # 底部三块：自身信息、字符串2（通信状态）、友方
        self.card_self = Card("自身信息")
        form = QFormLayout()
        self.lbl_lon = QLabel("-")
        self.lbl_lat = QLabel("-")
        self.lbl_alt = QLabel("-")
        self.lbl_spd = QLabel("-")
        self.lbl_dir = QLabel("-")
        form.addRow("Longitude:", self.lbl_lon)
        form.addRow("Latitude:", self.lbl_lat)
        form.addRow("Altitude:", self.lbl_alt)
        form.addRow("Speed:", self.lbl_spd)
        form.addRow("Direction:", self.lbl_dir)
        self.card_self.body_layout.addLayout(form)

        self.card_status = Card("通信状态")
        self.lbl_status = QLabel("-")
        self.lbl_status.setWordWrap(True)
        self.card_status.body_layout.addWidget(self.lbl_status)

        self.card_ally = Card("友方信息")
        self.tbl_ally = QTableWidget(0, 6)
        self.tbl_ally.setHorizontalHeaderLabels(["Name", "Lon", "Lat", "Alt", "Speed", "Dir"])
        self.tbl_ally.verticalHeader().setVisible(False)
        self.tbl_ally.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_ally.horizontalHeader().setStretchLastSection(True)
        self.card_ally.body_layout.addWidget(self.tbl_ally)

        # 将顶部/中部/底部放入 QSplitter 以支持上下拖拽
        top_widget = QWidget()
        top_grid = QGridLayout(top_widget)
        top_grid.setContentsMargins(0, 0, 0, 0)
        top_grid.setHorizontalSpacing(12)
        top_grid.setVerticalSpacing(12)
        top_grid.addWidget(self.card_enemy, 0, 0, 1, 1)
        top_grid.addWidget(self.card_system, 0, 1, 1, 1)
        top_grid.addWidget(self.card_alert, 0, 2, 1, 1)
        for i in range(3):
            top_grid.setColumnStretch(i, 1)

        bottom_widget = QWidget()
        bottom_grid = QGridLayout(bottom_widget)
        bottom_grid.setContentsMargins(0, 0, 0, 0)
        bottom_grid.setHorizontalSpacing(12)
        bottom_grid.setVerticalSpacing(12)
        bottom_grid.addWidget(self.card_self, 0, 0, 1, 1)
        bottom_grid.addWidget(self.card_status, 0, 1, 1, 1)
        bottom_grid.addWidget(self.card_ally, 0, 2, 1, 1)
        for i in range(3):
            bottom_grid.setColumnStretch(i, 1)

        self._splitter = QSplitter(Qt.Vertical)
        self._splitter.setHandleWidth(12)
        self._splitter.setChildrenCollapsible(False)
        self._splitter.setOpaqueResize(True)
        top_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.card_center.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        bottom_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._splitter.addWidget(top_widget)
        self._splitter.addWidget(self.card_center)
        self._splitter.addWidget(bottom_widget)
        self._splitter.setStretchFactor(0, 3)
        self._splitter.setStretchFactor(1, 4)
        self._splitter.setStretchFactor(2, 3)
        self._splitter.setSizes([300, 360, 300])
        self._main_layout.addWidget(self._splitter)
        # 恢复上次分隔比例（与前一个 ProWindow 保持一致行为）
        self._restore_splitter_sizes() if hasattr(self, '_restore_splitter_sizes') else None

        # 轻量“数据源”工具条（不改变中央布局）
        ds_toolbar = self.addToolBar('数据源')
        ds_toolbar.setMovable(False)
        ds_toolbar.addWidget(QLabel('数据源: '))
        self.ds_combo = QtWidgets.QComboBox()
        self.ds_combo.addItems(['TCP', '文件', '随机'])
        ds_toolbar.addWidget(self.ds_combo)
        ds_toolbar.addSeparator()
        ds_toolbar.addWidget(QLabel('状态: '))
        self.ds_status_label = QLabel('运行中')
        ds_toolbar.addWidget(self.ds_status_label)

        # 状态栏与轻量“加载动画”
        self._spinner_label = QLabel()
        self._spinner_chars = ['⠋','⠙','⠚','⠞','⠖','⠦','⠴','⠲','⠳','⠓']
        self._spinner_idx = 0
        self._spinner_timer = QTimer(self)
        self._spinner_timer.timeout.connect(self._advance_spinner)
        self._spinner_timer.start(120)
        sb = super().statusBar()
        if sb is None:
            self.setStatusBar(QtWidgets.QStatusBar(self))
            sb = super().statusBar()
        sb.addPermanentWidget(self._spinner_label)

        # 默认接入：TCP监听模式
        self._rand_thread = None
        self._rand_worker = None
        self._file_thread = None
        self._file_worker = None
        self._tcp_thread = QThread(self)
        try:
            from qt_designer.tcp_source import TcpClientWorker
        except Exception:
            from tcp_source import TcpClientWorker
        import os
        listen_flag = os.environ.get("UI_LISTEN") == "1"
        host = os.environ.get("UI_HOST", "127.0.0.1")
        try:
            port = int(os.environ.get("UI_PORT", "9001"))
        except Exception:
            port = 9001
        self._tcp_worker = TcpClientWorker(host=host, port=port, listen_mode=listen_flag)
        self._tcp_worker.moveToThread(self._tcp_thread)
        self._tcp_thread.started.connect(self._tcp_worker.start)
        self._tcp_worker.dataReady.connect(self._on_data)
        self._tcp_worker.statusChanged.connect(lambda msg, ok: self.ds_status_label.setText(msg))
        self._tcp_thread.start()
        self._last_ds_name = 'TCP'
        self.ds_combo.currentTextChanged.connect(self._on_ds_changed)

    # -------- 数据源切换逻辑（轻量实现） --------
    def _stop_thread(self, thread: Optional[QThread], worker: Optional[QObject]):
        try:
            if worker and hasattr(worker, 'stop'):
                worker.stop()
        except Exception:
            pass
        try:
            if thread and thread.isRunning():
                thread.quit()
                thread.wait(1500)
        except Exception:
            pass

    def _stop_all_sources(self):
        self._stop_thread(self._tcp_thread, self._tcp_worker)
        self._tcp_thread = None
        self._tcp_worker = None
        self._stop_thread(self._file_thread, self._file_worker)
        self._file_thread = None
        self._file_worker = None
        # 随机源单独控制，由调用方决定是否重启

    def _start_random(self):
        if not self._rand_thread.isRunning():
            self._rand_thread.start()
        self.ds_status_label.setText('随机源运行')

    def _start_file(self, path: str):
        from PyQt5.QtCore import QThread
        self._stop_thread(self._file_thread, self._file_worker)
        self._file_thread = QThread(self)
        try:
            from qt_designer.qt_designer.pro_ui import FileWorker as _FW  # wrong path fallback guard
        except Exception:
            _FW = FileWorker
        self._file_worker = _FW(file_path=path, interval_ms=1000)
        self._file_worker.moveToThread(self._file_thread)
        self._file_thread.started.connect(self._file_worker.start)
        self._file_worker.dataReady.connect(self._on_data)
        self._file_thread.start()
        self.ds_status_label.setText(f'文件源 {os.path.basename(path)}')

    def _start_tcp(self, host: str, port: int):
        from PyQt5.QtCore import QThread
        self._stop_thread(self._tcp_thread, self._tcp_worker)
        try:
            from qt_designer.tcp_source import TcpClientWorker
        except Exception:
            from tcp_source import TcpClientWorker
        self._tcp_thread = QThread(self)
        self._tcp_worker = TcpClientWorker(host=host, port=port, listen_mode=True)
        self._tcp_worker.moveToThread(self._tcp_thread)
        self._tcp_thread.started.connect(self._tcp_worker.start)
        self._tcp_worker.dataReady.connect(self._on_data)
        self._tcp_worker.statusChanged.connect(lambda msg, ok: self.ds_status_label.setText(msg))
        self._tcp_thread.start()
        self.ds_status_label.setText(f'TCP {host}:{port}')

    def _on_ds_changed(self, name: str):
        # 恢复选择失败时回退
        if name == 'TCP':
            text, ok = QInputDialog.getText(self, 'TCP 连接', '输入 host:port', text='127.0.0.1:9001')
            if not ok or not text.strip():
                # 回退
                self.ds_combo.blockSignals(True)
                self.ds_combo.setCurrentText(self._last_ds_name)
                self.ds_combo.blockSignals(False)
                return
            host = '127.0.0.1'; port = 9001
            try:
                if ':' in text:
                    host, p = text.split(':', 1)
                    port = int(p)
                else:
                    host = text.strip()
            except Exception:
                pass
            # 切到TCP：停掉随机和文件
            self._stop_thread(self._rand_thread, self._rand_worker)
            self._stop_thread(self._file_thread, self._file_worker)
            self._start_tcp(host.strip(), port)
            self._last_ds_name = 'TCP'
            return
        if name == '文件':
            path, _ = QFileDialog.getOpenFileName(self, '选择数据文件', '', 'JSON Files (*.json);;All Files (*.*)')
            if not path:
                # 回退
                self.ds_combo.blockSignals(True)
                self.ds_combo.setCurrentText(self._last_ds_name)
                self.ds_combo.blockSignals(False)
                return
            # 切到文件：停掉随机和TCP
            self._stop_thread(self._rand_thread, self._rand_worker)
            self._stop_thread(self._tcp_thread, self._tcp_worker)
            self._start_file(path)
            self._last_ds_name = '文件'
            return
        if name == '随机':
            # 关闭文件/TCP，只保留随机
            self._stop_thread(self._file_thread, self._file_worker)
            self._file_thread = None
            self._file_worker = None
            self._stop_thread(self._tcp_thread, self._tcp_worker)
            self._tcp_thread = None
            self._tcp_worker = None
            self._start_random()
            self._last_ds_name = '随机'
            return

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        try:
            # 停止所有可能的线程/定时器（避免跨线程停止定时器）
            try:
                if hasattr(self, '_rand_worker'):
                    QtCore.QMetaObject.invokeMethod(self._rand_worker, 'stop', QtCore.Qt.QueuedConnection)
            except Exception:
                pass
            try:
                if hasattr(self, '_rand_thread'):
                    self._rand_thread.quit()
                    self._rand_thread.wait(1000)
            except Exception:
                pass
            try:
                if hasattr(self, 'tcpWorker'):
                    QtCore.QMetaObject.invokeMethod(self.tcpWorker, 'stop', QtCore.Qt.QueuedConnection)
            except Exception:
                pass
            try:
                if hasattr(self, 'fileWorker'):
                    QtCore.QMetaObject.invokeMethod(self.fileWorker, 'stop', QtCore.Qt.QueuedConnection)
            except Exception:
                pass
            try:
                if hasattr(self, '_worker'):
                    QtCore.QMetaObject.invokeMethod(self._worker, 'stop', QtCore.Qt.QueuedConnection)
            except Exception:
                pass
            try:
                if hasattr(self, 'tcpThread'):
                    self.tcpThread.quit()
                    self.tcpThread.wait(1500)
            except Exception:
                pass
            try:
                if hasattr(self, 'fileThread'):
                    self.fileThread.quit()
                    self.fileThread.wait(1500)
            except Exception:
                pass
            try:
                self._thread.quit()
                self._thread.wait(1500)
            except Exception:
                pass
        finally:
            try:
                if hasattr(self, '_save_window_layout'):
                    self._save_window_layout()
            except Exception:
                pass
            try:
                if hasattr(self, '_save_splitter_sizes'):
                    self._save_splitter_sizes()
            except Exception:
                pass
            return super().closeEvent(event)
        
    
    def _build_toolbar(self):
        # 主工具栏
        main_toolbar = self.addToolBar('主工具栏')
        main_toolbar.setObjectName('toolbarMain')
        main_toolbar.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        main_toolbar.setIconSize(QtCore.QSize(24, 24))
        
        # 添加工具按钮
        self.act_toggle = main_toolbar.addAction('暂停/继续', self._on_toggle)
        self.act_toggle.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_MediaPlay))
        self.act_toggle.setToolTip('暂停/继续数据更新')
        
        self.act_refresh = main_toolbar.addAction('刷新', self._on_refresh_now)
        self.act_refresh.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_BrowserReload))
        self.act_refresh.setToolTip('立即刷新数据')
        
        main_toolbar.addSeparator()
        
        # 去除未实现的“截图”按钮，避免无效功能
        
        self.act_settings = main_toolbar.addAction('设置', self._open_settings)
        self.act_settings.setIcon(self.style().standardIcon(QtWidgets.QStyle.SP_FileDialogDetailedView))
        self.act_settings.setToolTip('系统设置')
        
        # 数据源工具栏
        datasource_toolbar = self.addToolBar('数据源')
        datasource_toolbar.setObjectName('toolbarDatasource')
        datasource_toolbar.addWidget(QLabel('数据源: '))
        self.datasource_combo = QtWidgets.QComboBox()
        self.datasource_combo.addItems(['随机数据', '文件数据', 'TCP连接', 'UDP连接'])
        datasource_toolbar.addWidget(self.datasource_combo)
        
        # 状态指示器
        self.connection_status = QLabel('🔴 离线')
        datasource_toolbar.addWidget(self.connection_status)

    def _build_sidebar(self):
        # 创建侧边栏停靠窗口
        self.sidebar_dock = QtWidgets.QDockWidget('控制面板', self)
        self.sidebar_dock.setObjectName('dockSidebar')
        self.sidebar_dock.setFeatures(QtWidgets.QDockWidget.DockWidgetMovable | QtWidgets.QDockWidget.DockWidgetFloatable)
        
        sidebar_widget = QWidget()
        sidebar_layout = QVBoxLayout(sidebar_widget)
        
        # 系统状态组
        status_group = QtWidgets.QGroupBox('系统状态')
        status_layout = QVBoxLayout(status_group)
        
        self.system_time = QLabel('系统时间: --')
        self.uptime = QLabel('运行时间: --')
        self.data_count = QLabel('数据包数: 0')
        self.error_count = QLabel('错误数: 0')
        
        status_layout.addWidget(self.system_time)
        status_layout.addWidget(self.uptime)
        status_layout.addWidget(self.data_count)
        status_layout.addWidget(self.error_count)
        
        # 快速操作组
        quick_group = QtWidgets.QGroupBox('快速操作')
        quick_layout = QVBoxLayout(quick_group)
        
        self.btn_emergency = QPushButton('🚨 紧急停止')
        self.btn_emergency.setStyleSheet('QPushButton { background-color: #dc3545; }')
        self.btn_reset = QPushButton('🔄 重置系统')
        self.btn_export = QPushButton('📊 导出数据')
        
        quick_layout.addWidget(self.btn_emergency)
        quick_layout.addWidget(self.btn_reset)
        quick_layout.addWidget(self.btn_export)
        
        # 数据源配置组
        config_group = QtWidgets.QGroupBox('数据源配置')
        config_layout = QFormLayout(config_group)
        
        self.host_input = QLineEdit('127.0.0.1')
        self.port_input = QLineEdit('9001')
        self.interval_input = QLineEdit('1000')
        
        config_layout.addRow('主机地址:', self.host_input)
        config_layout.addRow('端口:', self.port_input)
        config_layout.addRow('刷新间隔(ms):', self.interval_input)
        
        sidebar_layout.addWidget(status_group)
        sidebar_layout.addWidget(quick_group)
        sidebar_layout.addWidget(config_group)
        sidebar_layout.addStretch()
        
        self.sidebar_dock.setWidget(sidebar_widget)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.sidebar_dock)
    
    def _build_status_bar(self):
        status_bar = self.statusBar()
        
        # 左侧状态信息
        self.status_label = QLabel('就绪')
        status_bar.addWidget(self.status_label)
        
        # 中间添加分隔符
        status_bar.addPermanentWidget(QLabel('|'))
        
        # 右侧系统信息
        self.memory_label = QLabel('内存: --')
        self.cpu_label = QLabel('CPU: --')
        self.fps_label = QLabel('FPS: --')
        
        status_bar.addPermanentWidget(self.memory_label)
        status_bar.addPermanentWidget(self.cpu_label)
        status_bar.addPermanentWidget(self.fps_label)
        
        # 加载动画
        self._spinner_label = QLabel()
        self._spinner_chars = ['⠋','⠙','⠚','⠞','⠖','⠦','⠴','⠲','⠳','⠓']
        self._spinner_idx = 0
        self._spinner_timer = QTimer(self)
        self._spinner_timer.timeout.connect(self._advance_spinner)
        self._spinner_timer.start(120)
        status_bar.addPermanentWidget(self._spinner_label)
    
    def _build_main_content(self):
        # 创建中央标签页控件
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setTabPosition(QTabWidget.North)
        self.setCentralWidget(self.tabs)
        
        # 创建主仪表盘页面
        self._create_dashboard_page()
        
        # 创建数据分析页面
        self._create_analysis_page()
        
        # 创建系统设置页面
        self._create_settings_page()
        
        # 创建数据源配置页面（确保 chip_source 等状态标签在主题应用前已存在）
        try:
            self._create_datasource_page()
        except Exception:
            pass
    
    def _create_dashboard_page(self):
        dashboard_page = QWidget()
        grid = QGridLayout(dashboard_page)
        grid.setContentsMargins(16, 16, 16, 16)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)
        
        # 创建专业化的卡片组件
        overview_card = self._create_overview_card()
        enemy_card = self._create_enemy_table_card()
        ally_card = self._create_ally_table_card()
        system_card = self._create_system_monitor_card()
        alerts_card = self._create_alerts_card()
        map_card = self._create_tactical_map_card()
        
        # 专业化布局
        grid.addWidget(overview_card, 0, 0, 1, 3)
        grid.addWidget(system_card, 0, 3, 1, 1)
        grid.addWidget(map_card, 1, 0, 2, 2)
        grid.addWidget(enemy_card, 1, 2, 1, 1)
        grid.addWidget(ally_card, 1, 3, 1, 1)
        grid.addWidget(alerts_card, 2, 2, 1, 2)
        
        # 设置行列拉伸
        for i in range(4):
            grid.setColumnStretch(i, 1)
        for i in range(4):  # 修改为4行
            grid.setRowStretch(i, 1)
        
        idx = self.tabs.addTab(dashboard_page, '主仪表盘')
        self.tabs.setTabIcon(idx, self.style().standardIcon(QtWidgets.QStyle.SP_ComputerIcon))
        
        # 创建自身信息卡片和通信状态卡片
        self_info_card = self._create_self_info_card()
        comm_card = self._create_comm_status_card()
        grid.addWidget(self_info_card, 3, 0, 1, 2)
        grid.addWidget(comm_card, 3, 2, 1, 2)

    def _create_analysis_page(self):
        analysis_page = QWidget()
        layout = QVBoxLayout(analysis_page)
        layout.addWidget(QLabel('数据分析页面 - 开发中'))
        idx = self.tabs.addTab(analysis_page, '数据分析')
        self.tabs.setTabIcon(idx, self.style().standardIcon(QtWidgets.QStyle.SP_FileDialogInfoView))
    
    def _create_settings_page(self):
        settings_page = QWidget()
        layout = QVBoxLayout(settings_page)
        
        # 主题设置组
        theme_group = QtWidgets.QGroupBox('主题设置')
        theme_layout = QHBoxLayout(theme_group)
        
        btn_dark = QPushButton('暗色主题')
        btn_light = QPushButton('浅色主题')
        btn_mil = QPushButton('军事绿')
        btn_red = QPushButton('警戒红')
        
        for btn in [btn_dark, btn_light, btn_mil, btn_red]:
            btn.setMinimumHeight(36)
            theme_layout.addWidget(btn)
        
        # 主题按钮事件
        btn_dark.clicked.connect(lambda: self.apply_theme('dark'))
        btn_light.clicked.connect(lambda: self.apply_theme('light'))
        btn_mil.clicked.connect(lambda: self.apply_theme('mil'))
        btn_red.clicked.connect(lambda: self.apply_theme('red'))
        
        # 界面密度设置组
        density_group = QtWidgets.QGroupBox('界面密度')
        density_layout = QHBoxLayout(density_group)
        rb_compact = QtWidgets.QRadioButton('紧凑')
        rb_standard = QtWidgets.QRadioButton('标准')
        rb_spacious = QtWidgets.QRadioButton('宽松')
        rb_standard.setChecked(True)
        for rb in (rb_compact, rb_standard, rb_spacious):
            density_layout.addWidget(rb)
        rb_compact.toggled.connect(lambda checked: checked and self.apply_density('compact'))
        rb_standard.toggled.connect(lambda checked: checked and self.apply_density('standard'))
        rb_spacious.toggled.connect(lambda checked: checked and self.apply_density('spacious'))
        
        layout.addWidget(theme_group)
        layout.addWidget(density_group)
        layout.addStretch()
        
        idx = self.tabs.addTab(settings_page, '系统设置')
        self.tabs.setTabIcon(idx, self.style().standardIcon(QtWidgets.QStyle.SP_FileDialogDetailedView))

    def apply_density(self, mode: str):
        app = QApplication.instance()
        if not app:
            return
        size_map = {'compact': 9, 'standard': 10, 'spacious': 11}
        app.setFont(QFont('Microsoft YaHei UI', size_map.get(mode, 10)))
        # 叠加少量局部 QSS 以强化密度观感（不改变功能）
        extra_qss_map = {
            'compact': 'QTableWidget::item{padding:2px 4px;} QPushButton{padding:8px 14px;} QLineEdit{padding:8px 12px;}',
            'standard': 'QTableWidget::item{padding:6px 8px;} QPushButton{padding:10px 18px;} QLineEdit{padding:10px 14px;}',
            'spacious': 'QTableWidget::item{padding:10px 12px;} QPushButton{padding:12px 22px;} QLineEdit{padding:12px 16px;}',
        }
        self.setStyleSheet(extra_qss_map.get(mode, ''))
        # 持久化密度设置
        try:
            settings = QSettings('TCCS', 'UI')
            settings.setValue('density', mode)
        except Exception:
            pass
        # 此处不再重复创建“数据源配置”标签，避免重复
    
    # 菜单栏方法实现
    def _new_project(self):
        print('新建项目')
    
    def _open_project(self):
        print('打开项目')
    
    def _save_project(self):
        print('保存项目')
    
    def _export_report(self):
        print('导出报告')
    
    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()
    
    def _reset_layout(self):
        # 重置到应用内的默认 Dock 布局
        try:
            # 仅重置 Dock 位置与可见性，不改窗口几何
            if hasattr(self, 'sidebar_dock'):
                self.sidebar_dock.setVisible(True)
                self.removeDockWidget(self.sidebar_dock)
                self.addDockWidget(Qt.LeftDockWidgetArea, self.sidebar_dock)
        except Exception:
            pass
    
    def _toggle_sidebar(self):
        if hasattr(self, 'sidebar_dock'):
            self.sidebar_dock.setVisible(not self.sidebar_dock.isVisible())

    # 窗口/布局持久化
    def _restore_window_layout(self):
        try:
            st = QSettings('TCCS', 'UI')
            geo = st.value('window/geometry')
            state = st.value('window/state')
            dock = st.value('window/dock')
            if geo is not None:
                self.restoreGeometry(geo)
            if state is not None:
                self.restoreState(state)
            if dock is not None and hasattr(self, 'sidebar_dock'):
                # 兼容性：restoreState 已包含 dock 布局，这里无需单独应用
                pass
        except Exception:
            pass

    def _save_window_layout(self):
        try:
            st = QSettings('TCCS', 'UI')
            st.setValue('window/geometry', self.saveGeometry())
            st.setValue('window/state', self.saveState())
            if hasattr(self, 'sidebar_dock'):
                st.setValue('window/dock', True)
        except Exception:
            pass
    
    def _show_settings(self):
        if hasattr(self, 'tabs'):
            for i in range(self.tabs.count()):
                if '设置' in self.tabs.tabText(i):
                    self.tabs.setCurrentIndex(i)
                    break
    
    def _configure_datasource(self):
        if hasattr(self, 'tabs'):
            for i in range(self.tabs.count()):
                if '数据源' in self.tabs.tabText(i):
                    self.tabs.setCurrentIndex(i)
                    break
    
    def _set_theme(self):
        print('设置主题')
    
    def _show_manual(self):
        print('显示用户手册')
    
    def _show_about(self):
        print('关于系统')
    
    # 工具栏方法实现
    def _on_toggle(self):
        if hasattr(self, '_worker'):
            if self._worker._running:
                self._worker.stop()
                self.act_toggle.setText('▶️')
            else:
                self._worker.start()
                self.act_toggle.setText('⏸️')
    
    def _on_refresh_now(self):
        print('立即刷新数据')
    
    def _take_screenshot(self):
        print('截图保存')
    
    def _open_settings(self):
        self._show_settings()

    def _create_datasource_page(self):
        """创建数据源配置页面"""
        # 若已存在“数据源”标签则不重复创建
        try:
            for i in range(self.tabs.count()):
                if '数据源' in self.tabs.tabText(i):
                    return
        except Exception:
            pass

        datasource_page = QWidget()
        layout = QVBoxLayout(datasource_page)
        layout.setContentsMargins(16, 16, 16, 16)
        
        # 数据源选择组
        source_group = QtWidgets.QGroupBox('数据源选择')
        source_layout = QHBoxLayout(source_group)
        
        self.btn_use_random = QPushButton('🎲 随机数据源')
        self.btn_use_file = QPushButton('📁 文件数据源')
        self.btn_use_tcp = QPushButton('🌐 TCP数据源')
        
        for btn in [self.btn_use_random, self.btn_use_file, self.btn_use_tcp]:
            btn.setMinimumHeight(40)
            source_layout.addWidget(btn)
        
        # TCP配置组
        tcp_group = QtWidgets.QGroupBox('TCP连接配置')
        tcp_layout = QFormLayout(tcp_group)
        
        self.ed_host = QLineEdit('127.0.0.1')
        self.ed_port = QLineEdit('9001')
        self.btn_tcp_connect = QPushButton('🔗 连接并使用')
        
        tcp_layout.addRow('主机地址:', self.ed_host)
        tcp_layout.addRow('端口号:', self.ed_port)
        tcp_layout.addRow('', self.btn_tcp_connect)
        
        # 文件配置组
        file_group = QtWidgets.QGroupBox('文件数据源配置')
        file_layout = QHBoxLayout(file_group)
        
        self.ed_file = QLineEdit('data.json')
        self.btn_file_browse = QPushButton('📂 浏览...')
        self.btn_file_use = QPushButton('📄 使用该文件')
        
        file_layout.addWidget(self.ed_file)
        file_layout.addWidget(self.btn_file_browse)
        file_layout.addWidget(self.btn_file_use)
        
        layout.addWidget(source_group)
        layout.addWidget(tcp_group)
        layout.addWidget(file_group)
        layout.addStretch()
        
        # 绑定事件
        self.btn_use_random.clicked.connect(self.use_random_source)
        self.btn_use_file.clicked.connect(lambda: self.use_file_source(self.ed_file.text().strip() or "data.json"))
        self.btn_use_tcp.clicked.connect(self._use_tcp_clicked)
        self.btn_tcp_connect.clicked.connect(self._use_tcp_clicked)
        self.btn_file_browse.clicked.connect(self._browse_file)
        self.btn_file_use.clicked.connect(lambda: self.use_file_source(self.ed_file.text().strip() or "data.json"))
        
        # 统一简洁命名，避免 emoji 引起的渲染/编码问题
        self.tabs.addTab(datasource_page, '数据源')
        
        # 初始化状态指示器
        self.chip_source = QLabel('数据源: 随机')
        self.chip_status = QLabel('运行')
    
    # 数据源切换方法实现
    def use_random_source(self):
        """使用随机数据源"""
        # 停止其他数据源
        self._safe_stop_thread(getattr(self, 'fileThread', None), getattr(self, 'fileWorker', None))
        self._safe_stop_thread(getattr(self, 'tcpThread', None), getattr(self, 'tcpWorker', None))
        
        # 启用随机源
        if not self._thread.isRunning():
            self._thread.start()
        self.chip_source.setText('数据源: 随机函数')
    
    def use_file_source(self, file_path: str):
        """使用文件数据源"""
        # 停止其他数据源
        self._safe_stop_thread(self._thread, self._worker)
        self._safe_stop_thread(getattr(self, 'tcpThread', None), getattr(self, 'tcpWorker', None))
        
        # 启用文件源
        try:
            from qt_designer.file_source import FileWorker
        except ImportError:
            print('文件数据源模块不存在')
            return
        
        self.fileThread = QThread(self)
        self.fileWorker = FileWorker(file_path=file_path, interval_ms=800)
        self.fileWorker.moveToThread(self.fileThread)
        self.fileThread.started.connect(self.fileWorker.start)
        self.fileWorker.dataReady.connect(self._on_data)
        self.fileThread.start()
        self.chip_source.setText(f'数据源: 文件 {file_path}')
    
    def use_tcp_source(self, host: str, port: int):
        """使用TCP数据源"""
        # 停止其他数据源
        self._safe_stop_thread(self._thread, self._worker)
        self._safe_stop_thread(getattr(self, 'fileThread', None), getattr(self, 'fileWorker', None))
        
        # 启用TCP源
        try:
            from qt_designer.tcp_source import TcpClientWorker
        except ImportError:
            print('TCP数据源模块不存在')
            return
        
        self.tcpThread = QThread(self)
        self.tcpWorker = TcpClientWorker(host=host, port=port, listen_mode=True)
        self.tcpWorker.moveToThread(self.tcpThread)
        self.tcpThread.started.connect(self.tcpWorker.start)
        self.tcpWorker.dataReady.connect(self._on_data)
        self.tcpWorker.statusChanged.connect(lambda msg, ok: self.chip_status.setText(msg))
        self.tcpThread.start()
        self.chip_source.setText(f'数据源: TCP {host}:{port}')
    
    def _use_tcp_clicked(self):
        """处理TCP连接按钮点击"""
        host = self.ed_host.text().strip() or '127.0.0.1'
        try:
            port = int(self.ed_port.text().strip() or '9001')
        except ValueError:
            port = 9001
        self.use_tcp_source(host, port)
    
    def _browse_file(self):
        """浏览文件"""
        path, _ = QFileDialog.getOpenFileName(self, '选择数据文件', '', 'JSON Files (*.json);;All Files (*.*)')
        if path:
            self.ed_file.setText(path)
    
    def _safe_stop_thread(self, thread, worker):
        """安全停止线程"""
        if worker and hasattr(worker, 'stop'):
            worker.stop()
        if thread and thread.isRunning():
            thread.quit()
            thread.wait(1000)
    
    def _create_enemy_table_card(self):
        """创建敌方信息表格卡片"""
        card = Card('🎯 敌方目标信息')
        self.tbl_enemy = QTableWidget(0, 6)
        self.tbl_enemy.setHorizontalHeaderLabels(['名称', '经度', '纬度', '高度', '速度', '方向'])
        self.tbl_enemy.verticalHeader().setVisible(False)
        self.tbl_enemy.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_enemy.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_enemy.horizontalHeader().setStretchLastSection(True)
        self.tbl_enemy.setAlternatingRowColors(True)
        self.tbl_enemy.verticalHeader().setDefaultSectionSize(32)
        self.tbl_enemy.horizontalHeader().setDefaultAlignment(Qt.AlignCenter)
        card.body_layout.addWidget(self.tbl_enemy)
        return card
    
    def _create_ally_table_card(self):
        """创建友方信息表格卡片"""
        card = Card('🛡️ 友方单位信息')
        self.tbl_ally = QTableWidget(0, 6)
        self.tbl_ally.setHorizontalHeaderLabels(['名称', '经度', '纬度', '高度', '速度', '方向'])
        self.tbl_ally.verticalHeader().setVisible(False)
        self.tbl_ally.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_ally.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_ally.horizontalHeader().setStretchLastSection(True)
        self.tbl_ally.setAlternatingRowColors(True)
        self.tbl_ally.verticalHeader().setDefaultSectionSize(32)
        self.tbl_ally.horizontalHeader().setDefaultAlignment(Qt.AlignCenter)
        card.body_layout.addWidget(self.tbl_ally)
        return card
    
    def _create_self_info_card(self):
        """创建自身信息卡片"""
        card = Card('📍 自身位置信息')
        form_layout = QFormLayout()
        
        self.lbl_lon = QLabel('-')
        self.lbl_lat = QLabel('-')
        self.lbl_alt = QLabel('-')
        self.lbl_spd = QLabel('-')
        self.lbl_dir = QLabel('-')
        
        form_layout.addRow('经度:', self.lbl_lon)
        form_layout.addRow('纬度:', self.lbl_lat)
        form_layout.addRow('高度:', self.lbl_alt)
        form_layout.addRow('速度:', self.lbl_spd)
        form_layout.addRow('方向:', self.lbl_dir)
        
        card.body_layout.addLayout(form_layout)
        return card
    
    def _create_comm_status_card(self):
        """创建通信状态卡片"""
        card = Card('📡 通信状态信息')
        self.lbl_string2 = QLabel('-')
        self.lbl_string2.setWordWrap(True)
        self.lbl_string2.setAlignment(Qt.AlignTop)
        card.body_layout.addWidget(self.lbl_string2)
        return card
    
    def _create_overview_card(self):
        """创建战术态势总览卡片"""
        card = Card('🎯 战术态势总览')
        
        # 创建概览信息布局
        overview_layout = QGridLayout()
        
        # 敌方目标数量
        enemy_count_label = QLabel('敌方目标:')
        self.enemy_count_value = QLabel('0')
        self.enemy_count_value.setStyleSheet('font-size: 24px; font-weight: bold; color: #ff6b6b;')
        
        # 友方单位数量
        ally_count_label = QLabel('友方单位:')
        self.ally_count_value = QLabel('0')
        self.ally_count_value.setStyleSheet('font-size: 24px; font-weight: bold; color: #51cf66;')
        
        # 系统状态
        status_label = QLabel('系统状态:')
        self.system_status_value = QLabel('正常')
        self.system_status_value.setStyleSheet('font-size: 18px; font-weight: bold; color: #51cf66;')
        
        overview_layout.addWidget(enemy_count_label, 0, 0)
        overview_layout.addWidget(self.enemy_count_value, 0, 1)
        overview_layout.addWidget(ally_count_label, 0, 2)
        overview_layout.addWidget(self.ally_count_value, 0, 3)
        overview_layout.addWidget(status_label, 1, 0)
        overview_layout.addWidget(self.system_status_value, 1, 1, 1, 3)
        
        card.body_layout.addLayout(overview_layout)
        return card
    
    def _create_system_monitor_card(self):
        """创建系统监控卡片"""
        card = Card('📊 系统监控')
        
        # CPU和内存进度条
        self.progress_cpu = QProgressBar()
        self.progress_cpu.setFormat('CPU: %p%')
        self.progress_mem = QProgressBar()
        self.progress_mem.setFormat('内存: %p%')
        
        card.body_layout.addWidget(self.progress_cpu)
        card.body_layout.addWidget(self.progress_mem)
        return card
    
    def _create_alerts_card(self):
        """创建实时告警卡片"""
        card = Card('⚠️ 实时告警')
        
        self.lbl_string1 = QLabel('-')
        self.lbl_string1.setWordWrap(True)
        self.lbl_string1.setStyleSheet('color: #ffa502; font-weight: bold;')
        
        card.body_layout.addWidget(self.lbl_string1)
        return card
    
    def _create_tactical_map_card(self):
        """创建战术地图卡片"""
        card = Card('🗺️ 战术地图')
        
        # 创建地图显示区域
        map_widget = QLabel()
        map_widget.setMinimumHeight(200)
        map_widget.setAlignment(Qt.AlignCenter)
        map_widget.setText('战术地图显示区域\n(开发中)')
        map_widget.setStyleSheet('background-color: #2d3436; border: 1px solid #636e72; border-radius: 8px; color: #ddd;')
        
        card.body_layout.addWidget(map_widget)
        return card

    # 主题应用
    def apply_theme(self, name: str):
        app = QApplication.instance()
        if not app:
            return
        if name == "light":
            app.setPalette(app.style().standardPalette())
            app.setStyleSheet(APP_STYLESHEET_LIGHT)
            if hasattr(self, 'chip_source'):
                self.chip_source.setText("数据源: 自动")
        elif name == "mil":
            app.setPalette(app.style().standardPalette())
            app.setStyleSheet(APP_STYLESHEET_MIL_GREEN)
            if hasattr(self, 'chip_source'):
                self.chip_source.setText("主题: 绿色霓虹")
        elif name == "red":
            app.setPalette(app.style().standardPalette())
            app.setStyleSheet(APP_STYLESHEET_ALERT_RED)
            if hasattr(self, 'chip_source'):
                self.chip_source.setText("主题: 警戒红")
        else:
            # 默认暗色
            apply_fusion_dark(app)
            app.setStyleSheet(APP_STYLESHEET)
            if hasattr(self, 'chip_source'):
                self.chip_source.setText("数据源: 自动")
        # 持久化主题设置
        try:
            settings = QSettings('TCCS', 'UI')
            settings.setValue('theme', name)
        except Exception:
            pass

    # ---------- 交互 ----------
    def _on_toggle(self):
        self._worker.toggle()

    def _on_refresh_now(self):
        try:
            data = fetch_all() if callable(fetch_all) else {}
            self._on_data(data)
        except Exception as exc:
            print("手动刷新失败:", exc)

    def _on_running_changed(self, running: bool):
        self.act_toggle.setText("暂停" if running else "继续")
        if running:
            if not self._spinner_timer.isActive():
                self._spinner_timer.start(120)
        else:
            self._spinner_timer.stop()

    # ---------- 数据源切换 ----------
    def _safe_stop_thread(self, thread: Optional[QThread], worker_stop_callable: Optional[callable]):
        try:
            if worker_stop_callable:
                worker_stop_callable()
            if thread:
                thread.quit()
                thread.wait(1500)
        except Exception:
            pass

    def use_random_source(self):
        # 停其他源
        if hasattr(self, 'fileThread'):
            self._safe_stop_thread(getattr(self, 'fileThread', None), getattr(self, 'fileWorker', None).stop if hasattr(self, 'fileWorker') else None)
        if hasattr(self, 'tcpThread'):
            self._safe_stop_thread(getattr(self, 'tcpThread', None), getattr(self, 'tcpWorker', None).stop if hasattr(self, 'tcpWorker') else None)
        # 启用随机源（已有 DataWorker 线程）
        if not self._thread.isRunning():
            self._thread.start()
        self.chip_source.setText("数据源: 随机函数")

    def use_file_source(self, file_path: str):
        # 停掉随机源 & tcp 源
        self._safe_stop_thread(self._thread, self._worker.stop)
        if hasattr(self, 'tcpThread'):
            self._safe_stop_thread(getattr(self, 'tcpThread', None), getattr(self, 'tcpWorker', None).stop if hasattr(self, 'tcpWorker') else None)

        from PyQt5.QtCore import QThread
        self.fileThread = QThread(self)
        self.fileWorker = FileWorker(file_path=file_path, interval_ms=800)
        self.fileWorker.moveToThread(self.fileThread)
        self.fileThread.started.connect(self.fileWorker.start)
        self.fileWorker.dataReady.connect(self._on_data)
        self.fileThread.start()
        self.chip_source.setText(f"数据源: 文件 {file_path}")

    def use_tcp_source(self, host: str, port: int):
        # 停掉随机源 & 文件源
        self._safe_stop_thread(self._thread, self._worker.stop)
        if hasattr(self, 'fileThread'):
            self._safe_stop_thread(getattr(self, 'fileThread', None), getattr(self, 'fileWorker', None).stop if hasattr(self, 'fileWorker') else None)

        from PyQt5.QtCore import QThread
        try:
            from qt_designer.tcp_source import TcpClientWorker
        except Exception:
            from tcp_source import TcpClientWorker  # 相对执行兼容

        self.tcpThread = QThread(self)
        self.tcpWorker = TcpClientWorker(host=host, port=port, listen_mode=True)
        self.tcpWorker.moveToThread(self.tcpThread)
        self.tcpThread.started.connect(self.tcpWorker.start)
        self.tcpWorker.dataReady.connect(self._on_data)
        self.tcpWorker.statusChanged.connect(lambda msg, ok: self.chip_status.setText(msg))
        self.tcpThread.start()
        self.chip_source.setText(f"数据源: TCP {host}:{port}")

    def _use_tcp_clicked(self):
        host = (self.ed_host.text().strip() or "127.0.0.1")
        try:
            port = int(self.ed_port.text().strip() or 9001)
        except ValueError:
            port = 9001
        self.use_tcp_source(host, port)

    def _browse_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择数据文件", "", "JSON Files (*.json);;All Files (*.*)")
        if path:
            self.ed_file.setText(path)

    def _on_choose_image(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "选择图片", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if file_path:
            self.set_center_image(file_path)

    # ---------- 数据更新 ----------
    @QtCore.pyqtSlot(dict)
    def _on_data(self, data: Dict[str, Any]):
        try:
            # 统一走适配器进行规范化
            try:
                from qt_designer.datasource.adapter import DefaultAdapter
            except Exception:
                from datasource.adapter import DefaultAdapter
            adapted = DefaultAdapter().adapt(data)

            self._update_enemy_table(adapted.get("enemy_info", []))
            self._update_ally_table(adapted.get("ally_info", []))
            self._update_self_info(adapted.get("self_info", {}))
            self._update_strings(
                adapted.get("string_1", ""),
                adapted.get("string_2", ""),
            )
            # CPU和内存使用率现在由硬件监控模块提供，不再从TCP数据中获取
            # self._update_metrics(
            #     int(adapted.get("memory_usage", 0)),
            #     int(adapted.get("cpu_usage", 0)),
            # )
        except Exception as exc:
            print("UI 数据更新异常:", exc)

    def _update_enemy_table(self, rows: List[Dict[str, Any]]):
        self._fill_table(self.tbl_enemy, rows)

    def _update_ally_table(self, rows: List[Dict[str, Any]]):
        self._fill_table(self.tbl_ally, rows)

    def _fill_table(self, table: QTableWidget, rows: List[Dict[str, Any]]):
        headers = ["name", "longitude", "latitude", "altitude", "speed", "direction"]
        table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, key in enumerate(headers):
                item = QTableWidgetItem(str(row.get(key, "")))
                item.setTextAlignment(Qt.AlignCenter)
                table.setItem(r, c, item)

    def _update_self_info(self, info: Dict[str, Any]):
        if hasattr(self, 'lbl_lon'):
            self.lbl_lon.setText(str(info.get("longitude", "-")))
            self.lbl_lat.setText(str(info.get("latitude", "-")))
            self.lbl_alt.setText(str(info.get("altitude", "-")))
            self.lbl_spd.setText(str(info.get("speed", "-")))
            self.lbl_dir.setText(str(info.get("direction", "-")))

    def _update_strings(self, string_1: str, string_2: str):
        if hasattr(self, 'lbl_alert'):
            self.lbl_alert.setText(string_1 or "-")
        if hasattr(self, 'lbl_status'):
            self.lbl_status.setText(string_2 or "-")

    def _update_metrics(self, mem: int, cpu: int):
        self.progress_mem.setValue(max(0, min(mem, 100)))
        self.progress_cpu.setValue(max(0, min(cpu, 100)))
    
    def _init_hardware_monitor(self):
        """初始化硬件监控模块（跨平台支持）。"""
        try:
            import platform
            from hardware_monitor import HardwareMonitor
            
            print(f"当前操作系统: {platform.system()}")
            
            # 检查Windows环境下的psutil库
            if platform.system() == "Windows":
                try:
                    import psutil
                    print(f"psutil版本: {psutil.__version__}")
                except ImportError:
                    print("警告: Windows环境下需要安装psutil库来获取硬件信息")
                    print("请运行: pip install psutil")
                    self.hardware_monitor = None
                    return
            
            self.hardware_monitor = HardwareMonitor(update_interval=1.0)
            self.hardware_monitor.hardwareInfoUpdated.connect(self._on_hardware_info_updated)
            self.hardware_monitor.start()
            print("硬件监控模块已启动")
        except Exception as e:
            print(f"硬件监控模块启动失败: {e}")
            self.hardware_monitor = None
    
    @QtCore.pyqtSlot(dict)
    def _on_hardware_info_updated(self, hardware_info: Dict[str, Any]):
        """处理硬件信息更新。"""
        try:
            cpu_usage = hardware_info.get("cpu_usage", 0)
            memory_usage = hardware_info.get("memory_usage", 0)
            
            # 更新进度条
            if hasattr(self, 'progress_cpu'):
                self.progress_cpu.setValue(max(0, min(cpu_usage, 100)))
            if hasattr(self, 'progress_mem'):
                self.progress_mem.setValue(max(0, min(memory_usage, 100)))
                
        except Exception as e:
            print(f"更新硬件信息失败: {e}")
    
    def closeEvent(self, event):
        """窗口关闭事件，停止硬件监控。"""
        if hasattr(self, 'hardware_monitor') and self.hardware_monitor:
            self.hardware_monitor.stop()
        event.accept()

    # 简易字符旋转“动画”
    def _advance_spinner(self):
        self._spinner_idx = (self._spinner_idx + 1) % len(self._spinner_chars)
        ch = self._spinner_chars[self._spinner_idx]
        self._spinner_label.setText(f"{ch} 刷新中")

    # ---------- 中部图片/文本 ----------
    def set_center_title(self, title: str, subtitle: Optional[str] = None):
        """在中部区域以艺术化大字显示标题（可选副标题）。"""
        # 清空可能存在的图片
        self.lbl_center.setPixmap(QPixmap())
        # 富文本样式
        title_safe = html.escape(title)
        sub_html = (
            f"<div style=\"margin-top:12px;font-size:20px;color:#bde8c9;letter-spacing:2px;\">{html.escape(subtitle)}</div>"
            if subtitle else ""
        )
        html_text = f"""
        <div style="display:flex;align-items:center;justify-content:center;height:100%;text-align:center;">
            <div style="
                display:inline-block;
                padding: 14px 22px;
                background: transparent;
                border: none;
                border-radius: 14px;
            ">
                <div style="
                    font-family:'Microsoft YaHei UI','Segoe UI','PingFang SC','Hiragino Sans GB',sans-serif;
                    font-size: 54px;
                    font-weight: 700;
                    letter-spacing: 2px;
                    color: #0ea5e9;
                    text-shadow:
                        0 1px 2px rgba(0,0,0,0.35),
                        0 0 4px rgba(14,165,233,0.15);
                ">{title_safe}</div>
                {sub_html}
            </div>
        </div>
        """
        self.lbl_center.setTextFormat(Qt.RichText)
        self.lbl_center.setText(html_text)
    def set_center_title(self, title: str) -> None:
        """设置中部标题文本"""
        if hasattr(self, 'lbl_title'):
            self.lbl_title.setText(title)
    
    def set_center_image(self, image_path: str, width: Optional[int] = None):
        """设置中部图片显示，支持高质量缩放和居中显示"""
        pix = QPixmap(image_path)
        if pix.isNull():
            # 显示错误信息时也保持美观
            self.lbl_center.setText("""
                <div style="
                    color: #ff6b6b; 
                    font-size: 18px; 
                    font-weight: bold;
                    text-align: center;
                    padding: 40px;
                ">
                    📷 图片加载失败<br>
                    <span style="font-size: 14px; color: #999;">请检查文件路径是否正确</span>
                </div>
            """)
            return
        
        # 计算合适的显示尺寸
        if width is not None:
            pix = pix.scaledToWidth(width, Qt.SmoothTransformation)
        else:
            # 按卡片宽度自适应，保持宽高比
            card_width = self.card_center.width() - 80  # 考虑padding和margin
            if card_width > 0:
                pix = pix.scaledToWidth(card_width, Qt.SmoothTransformation)
        
        # 设置图片并添加圆角效果
        self.lbl_center.setPixmap(pix)
        self.lbl_center.setScaledContents(False)  # 保持原始比例
        self.lbl_center.setAlignment(Qt.AlignCenter)


def main():
    import sys
    try:
        from PyQt5 import QtCore as _QtCore
        _QtCore.QCoreApplication.setAttribute(_QtCore.Qt.AA_EnableHighDpiScaling, True)
        _QtCore.QCoreApplication.setAttribute(_QtCore.Qt.AA_UseHighDpiPixmaps, True)
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLESHEET_LIGHT)
    app.setFont(QFont("Microsoft YaHei UI", 10))

    win = ProWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()


