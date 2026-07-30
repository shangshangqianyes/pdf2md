"""后台批量转换线程。

转换耗时长（尤其首次需下载模型），放在 QThread 中执行，通过信号
通知主界面更新进度、状态和日志，保持 UI 响应。
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal

from .converter import ConvertOptions, PdfMdConverter


class BatchWorker(QThread):
    """顺序处理 PDF 队列的工作线程。

    信号:
        file_started(str): 开始处理某文件（绝对路径）。
        file_done(str, str, str): 文件名、状态("success"/"failed")、消息。
        progress(int, int): 当前序号(从1起)、总数。
        log(str): 普通日志文本。
        model_download(str): 提示首次模型下载。
        device_info(str): 引擎实际使用的设备信息。
        all_done(): 全部完成。
    """

    file_started = Signal(str)
    file_done = Signal(str, str, str)
    progress = Signal(int, int)
    log = Signal(str)
    model_download = Signal(str)
    device_info = Signal(str)
    all_done = Signal()

    def __init__(
        self,
        pdf_files,
        output_dir,
        options: ConvertOptions | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        # 统一转 Path，去重保序
        seen: set[str] = set()
        self.pdf_files: list[Path] = []
        for f in pdf_files:
            p = Path(f)
            key = str(p.resolve()).lower()
            if key not in seen:
                seen.add(key)
                self.pdf_files.append(p)
        self.output_dir = Path(output_dir)
        self.options = options or ConvertOptions()
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:  # noqa: C901  线程入口
        if not self.pdf_files:
            self.log.emit("没有需要转换的文件。")
            self.all_done.emit()
            return

        total = len(self.pdf_files)
        self.log.emit(f"开始转换，共 {total} 个文件……")

        # 首次构造引擎时会下载模型；在 try 外构造以便捕获下载异常。
        converter: PdfMdConverter | None = None
        try:
            # 嗅探：本地是否已有 docling 模型缓存，没有则提示下载。
            self._maybe_warn_model_download()
            converter = PdfMdConverter(self.options)
            self.device_info.emit(f"使用设备：{converter.device_used}")
        except Exception as exc:
            self.log.emit(f"引擎初始化失败：{exc}")
            for idx, pdf in enumerate(self.pdf_files, start=1):
                self.file_started.emit(str(pdf))
                self.progress.emit(idx, total)
                self.file_done.emit(pdf.name, "failed", f"引擎初始化失败：{exc}")
            self.all_done.emit()
            return

        success = 0
        failed = 0
        for idx, pdf in enumerate(self.pdf_files, start=1):
            if self._cancelled:
                self.log.emit("已取消，剩余文件未处理。")
                break

            self.file_started.emit(str(pdf))
            self.progress.emit(idx, total)
            self.log.emit(f"[{idx}/{total}] {pdf.name}")

            res = converter.convert(pdf, self.output_dir)
            if res.status == "success":
                success += 1
                extra = "（已去除参考文献）" if res.references_removed else ""
                msg = f"完成 -> {res.output_path}{extra}"
                self.file_done.emit(pdf.name, "success", msg)
            else:
                failed += 1
                # 失败时把原因同时输出到日志栏（首行），便于用户看到
                first_line = res.message.splitlines()[0] if res.message else "未知错误"
                self.log.emit(f"  ✗ 失败：{first_line}")
                self.file_done.emit(pdf.name, "failed", res.message)

        self.log.emit(
            f"转换结束：成功 {success}，失败 {failed}，共 {total}。"
        )
        self.all_done.emit()

    # ------------------------------------------------------------------
    def _maybe_warn_model_download(self) -> None:
        """若检测到 docling 模型尚未缓存，提示首次下载。"""
        try:
            from .model_cache import is_model_cached

            if not is_model_cached():
                self.model_download.emit(
                    "首次使用：正在下载 AI 模型（约 1-2 GB），"
                    "请耐心等待，仅首次需要……"
                )
        except Exception:
            # 检测失败不影响主流程，docling 自己也会触发下载
            pass
