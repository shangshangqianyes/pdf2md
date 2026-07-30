"""PDF2MD 主窗口：拖拽 + 批量转换 GUI。"""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .converter import ConvertOptions
from .worker import BatchWorker


class DropArea(QLabel):
    """可拖拽放置的虚线区域，单击也可选择文件。"""

    files_dropped = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumHeight(96)
        self.setText("把 PDF 文件或文件夹拖到这里\n（或单击此区域选择文件）")
        self.setStyleSheet(
            """
            QLabel {
                border: 2px dashed #7a8aa0;
                border-radius: 10px;
                color: #5a6a80;
                background: #f7f9fc;
                font-size: 14px;
            }
            QLabel:hover { background: #eef3fb; }
            """
        )
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        paths: list[str] = []
        for url in event.mimeData().urls():
            if url.isLocalFile():
                paths.append(url.toLocalFile())
        if paths:
            self.files_dropped.emit(paths)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            files, _ = QFileDialog.getOpenFileNames(
                self, "选择 PDF 文件", "", "PDF 文件 (*.pdf)"
            )
            if files:
                self.files_dropped.emit(files)
        super().mousePressEvent(event)


class MainWindow(QMainWindow):
    """主窗口。"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PDF2MD — PDF 批量转 Markdown")
        self.resize(960, 680)

        self.pdf_files: list[str] = []  # 列表中的 PDF 路径（与表格行对应）
        self.worker: BatchWorker | None = None
        self._pending_groups: list[tuple[Path, list[str]]] = []
        self._options: ConvertOptions | None = None

        self._build_ui()
        self._connect_signals()

    # ------------------------------------------------------------------
    # UI 构建
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        # 拖拽区
        self.drop_area = DropArea()
        self.drop_area.files_dropped.connect(self._add_paths)
        root.addWidget(self.drop_area)

        # 文件列表
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["文件", "状态", "输出 / 备注"])
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.Stretch
        )
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.table, 1)

        # 列表操作按钮
        row_btns = QHBoxLayout()
        self.btn_add = QPushButton("添加文件")
        self.btn_add_dir = QPushButton("添加文件夹")
        self.btn_remove = QPushButton("移除选中")
        self.btn_clear = QPushButton("清空列表")
        for b in (
            self.btn_add,
            self.btn_add_dir,
            self.btn_remove,
            self.btn_clear,
        ):
            row_btns.addWidget(b)
        row_btns.addStretch(1)
        root.addLayout(row_btns)

        # 输出设置
        out_box = QFrame()
        out_lay = QHBoxLayout(out_box)
        out_lay.setContentsMargins(0, 0, 0, 0)
        out_lay.addWidget(QLabel("输出位置："))
        self.rb_same = QRadioButton("与 PDF 同目录")
        self.rb_same.setChecked(True)
        self.rb_custom = QRadioButton("指定目录：")
        self.le_outdir = QLineEdit()
        self.le_outdir.setPlaceholderText("未选择目录")
        self.le_outdir.setReadOnly(True)
        self.btn_choose_out = QPushButton("选择…")
        out_lay.addWidget(self.rb_same)
        out_lay.addWidget(self.rb_custom)
        out_lay.addWidget(self.le_outdir, 1)
        out_lay.addWidget(self.btn_choose_out)
        root.addWidget(out_box)

        # 选项
        opt_box = QFrame()
        opt_lay = QHBoxLayout(opt_box)
        opt_lay.setContentsMargins(0, 0, 0, 0)
        opt_lay.addWidget(QLabel("选项："))
        self.cb_no_ref = QCheckBox("去除参考文献")
        self.cb_no_ref.setChecked(True)
        self.cb_tables = QCheckBox("保留表格")
        self.cb_lists = QCheckBox("保留列表项")
        self.cb_lists.setChecked(True)
        self.cb_ocr = QCheckBox("扫描版 OCR")
        self.cb_ocr.setChecked(True)
        self.cb_gpu = QCheckBox("GPU 加速")
        self.cb_gpu.setChecked(True)
        self.cb_mirror = QCheckBox("国内镜像(HF)")
        for cb in (
            self.cb_no_ref,
            self.cb_tables,
            self.cb_lists,
            self.cb_ocr,
            self.cb_gpu,
            self.cb_mirror,
        ):
            opt_lay.addWidget(cb)
        opt_lay.addStretch(1)
        root.addWidget(opt_box)

        # 进度 + 日志
        self.progress = QProgressBar()
        self.progress.setFormat("未开始")
        root.addWidget(self.progress)

        self.log_label = QLabel("日志：")
        root.addWidget(self.log_label)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(120)
        root.addWidget(self.log_view)

        # 主操作按钮
        action_row = QHBoxLayout()
        self.btn_convert = QPushButton("▶ 开始转换")
        self.btn_convert.setMinimumHeight(36)
        self.btn_open_out = QPushButton("打开输出目录")
        action_row.addWidget(self.btn_convert, 1)
        action_row.addWidget(self.btn_open_out)
        root.addLayout(action_row)

    def _connect_signals(self) -> None:
        self.btn_add.clicked.connect(self._on_add_files)
        self.btn_add_dir.clicked.connect(self._on_add_dir)
        self.btn_remove.clicked.connect(self._on_remove_selected)
        self.btn_clear.clicked.connect(self._on_clear)
        self.btn_choose_out.clicked.connect(self._on_choose_outdir)
        self.btn_convert.clicked.connect(self._on_start)
        self.btn_open_out.clicked.connect(self._on_open_output)

    # ------------------------------------------------------------------
    # 列表管理
    # ------------------------------------------------------------------
    def _add_paths(self, paths) -> None:
        added = 0
        for p in paths:
            pp = Path(p)
            if pp.is_dir():
                for f in pp.rglob("*.pdf"):
                    self._add_one(str(f))
                    added += 1
            elif pp.is_file() and pp.suffix.lower() == ".pdf":
                self._add_one(str(pp))
                added += 1
        self.log(
            f"已添加 {added} 个 PDF，当前列表共 {len(self.pdf_files)} 个。"
        )

    def _add_one(self, path: str) -> None:
        if path in self.pdf_files:
            return
        self.pdf_files.append(path)
        row = self.table.rowCount()
        self.table.insertRow(row)
        name_item = QTableWidgetItem(Path(path).name)
        name_item.setToolTip(path)
        name_item.setData(Qt.UserRole, path)
        self.table.setItem(row, 0, name_item)
        self.table.setItem(row, 1, QTableWidgetItem("待处理"))
        self.table.setItem(row, 2, QTableWidgetItem(""))

    def _on_add_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择 PDF 文件", "", "PDF 文件 (*.pdf)"
        )
        if files:
            self._add_paths(files)

    def _on_add_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "选择包含 PDF 的文件夹")
        if d:
            self._add_paths([d])

    def _on_remove_selected(self) -> None:
        rows = sorted(
            {i.row() for i in self.table.selectedIndexes()}, reverse=True
        )
        for r in rows:
            path = self.table.item(r, 0).data(Qt.UserRole)
            if path in self.pdf_files:
                self.pdf_files.remove(path)
            self.table.removeRow(r)
        self.log(f"已移除 {len(rows)} 项。")

    def _on_clear(self) -> None:
        self.table.setRowCount(0)
        self.pdf_files.clear()
        self.log("已清空列表。")

    # ------------------------------------------------------------------
    # 输出目录
    # ------------------------------------------------------------------
    def _on_choose_outdir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if d:
            self.le_outdir.setText(d)
            self.rb_custom.setChecked(True)

    # ------------------------------------------------------------------
    # 转换
    # ------------------------------------------------------------------
    def _on_start(self) -> None:
        if not self.pdf_files:
            self.log("列表为空，请先添加 PDF。")
            return
        if self.worker and self.worker.isRunning():
            self.log("正在转换中，请等待完成。")
            return

        if self.cb_mirror.isChecked():
            from .model_cache import configure_hf_mirror

            endpoint = configure_hf_mirror(force_mirror=True)
            self.log(f"已启用 {endpoint}")
        else:
            self.log("提示：若模型下载失败，可勾选「国内镜像(HF)」重试。")

        options = ConvertOptions(
            keep_references=not self.cb_no_ref.isChecked(),
            keep_tables=self.cb_tables.isChecked(),
            keep_lists=self.cb_lists.isChecked(),
            do_ocr=self.cb_ocr.isChecked(),
            use_gpu=self.cb_gpu.isChecked(),
        )

        # 同目录模式下，每个 PDF 落到各自父目录；指定目录模式下统一。
        custom_dir = (
            Path(self.le_outdir.text())
            if (self.rb_custom.isChecked() and self.le_outdir.text())
            else None
        )
        out_dirs = [
            custom_dir if custom_dir else Path(p).parent
            for p in self.pdf_files
        ]
        self._pending_groups = self._group_by_dir(self.pdf_files, out_dirs)
        self._options = options
        self._set_running(True)
        self._run_next_group()

    def _group_by_dir(
        self, files: list[str], out_dirs: list[Path]
    ) -> list[tuple[Path, list[str]]]:
        groups: dict[str, list[str]] = {}
        order: list[str] = []
        for f, d in zip(files, out_dirs):
            key = str(d)
            if key not in groups:
                groups[key] = []
                order.append(key)
            groups[key].append(f)
        return [(Path(k), groups[k]) for k in order]

    def _run_next_group(self) -> None:
        if not self._pending_groups:
            self._set_running(False)
            self.log("全部完成。")
            self.progress.setFormat("完成")
            return
        out_dir, group_files = self._pending_groups.pop(0)
        self.worker = BatchWorker(group_files, out_dir, self._options)
        self.worker.log.connect(self.log)
        self.worker.file_started.connect(self._on_file_started)
        self.worker.file_done.connect(self._on_file_done)
        self.worker.progress.connect(self._on_progress)
        self.worker.model_download.connect(self.log)
        self.worker.device_info.connect(self.log)
        self.worker.all_done.connect(self._run_next_group)
        self.worker.start()

    def _on_file_started(self, pdf_path: str) -> None:
        self._set_row_status(pdf_path, "处理中…", "")

    def _on_file_done(self, name: str, status: str, message: str) -> None:
        label = "成功" if status == "success" else "失败"
        self._set_row_status_by_name(name, label, message)

    def _on_progress(self, cur: int, total: int) -> None:
        self.progress.setMaximum(total)
        self.progress.setValue(cur)
        self.progress.setFormat(f"{cur}/{total} （%p%）")

    # ------------------------------------------------------------------
    # 行状态辅助
    # ------------------------------------------------------------------
    def _row_for_path(self, pdf_path: str) -> int:
        for r in range(self.table.rowCount()):
            if self.table.item(r, 0).data(Qt.UserRole) == pdf_path:
                return r
        return -1

    def _row_for_name(self, name: str) -> int:
        # 优先匹配第一个「待处理/处理中」的同名行
        for r in range(self.table.rowCount()):
            if (
                self.table.item(r, 0).text() == name
                and self.table.item(r, 1).text() in {"待处理", "处理中…"}
            ):
                return r
        for r in range(self.table.rowCount()):
            if self.table.item(r, 0).text() == name:
                return r
        return -1

    def _set_row_status(self, pdf_path: str, status: str, note: str) -> None:
        r = self._row_for_path(pdf_path)
        if r >= 0:
            self.table.item(r, 1).setText(status)
            self.table.item(r, 2).setText(note)

    def _set_row_status_by_name(
        self, name: str, status: str, note: str
    ) -> None:
        r = self._row_for_name(name)
        if r >= 0:
            self.table.item(r, 1).setText(status)
            self.table.item(r, 2).setText(note)

    # ------------------------------------------------------------------
    # 打开输出
    # ------------------------------------------------------------------
    def _on_open_output(self) -> None:
        if self.rb_custom.isChecked() and self.le_outdir.text():
            target = self.le_outdir.text()
        elif self.pdf_files:
            target = str(Path(self.pdf_files[0]).parent)
        else:
            target = str(Path.cwd())
        QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    # ------------------------------------------------------------------
    # 运行态
    # ------------------------------------------------------------------
    def _set_running(self, running: bool) -> None:
        for w in (
            self.btn_convert,
            self.btn_add,
            self.btn_add_dir,
            self.btn_remove,
            self.btn_clear,
            self.btn_choose_out,
            self.drop_area,
        ):
            w.setEnabled(not running)
        self.btn_convert.setText("转换中…" if running else "▶ 开始转换")

    def log(self, text: str) -> None:
        self.log_view.appendPlainText(text)
        self.log_label.setText("日志：" + text[:80])

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait(3000)
        super().closeEvent(event)
