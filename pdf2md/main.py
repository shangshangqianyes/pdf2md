"""PDF2MD 程序入口。

启动 PySide6 应用并显示主窗口。支持 ``--cli <pdf> [out_dir]`` 命令行
单文件转换，便于测试和脚本化。
"""

from __future__ import annotations

import sys
from pathlib import Path


def run_cli(argv: list[str]) -> int:
    """命令行模式：转换单个 PDF。

    用法： python -m pdf2md.main --cli paper.pdf [输出目录]
    """
    from .converter import ConvertOptions, PdfMdConverter
    from .model_cache import configure_hf_mirror

    force = "--mirror" in argv
    endpoint = configure_hf_mirror(force_mirror=force)
    print(f"HF 源：{endpoint}")

    if len(argv) < 1:
        print("用法： python -m pdf2md.main --cli <paper.pdf> [输出目录]")
        return 2

    pdf = Path(argv[0])
    out_dir = Path(argv[1]) if len(argv) > 1 else pdf.parent
    print(f"转换：{pdf}  ->  {out_dir}")

    converter = PdfMdConverter(ConvertOptions())
    print(f"设备：{converter.device_used}")
    res = converter.convert(pdf, out_dir)
    if res.status == "success":
        print(f"完成 -> {res.output_path}")
        if res.references_removed:
            print("（已去除参考文献）")
        return 0
    print(f"失败：{res.message}")
    return 1


def run_gui() -> int:
    """启动 GUI。"""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from .model_cache import configure_hf_mirror
    from .window import MainWindow

    # 先做一次网络预检（模型未缓存且官方不可达时自动切镜像）
    configure_hf_mirror()

    # 高 DPI 支持（PySide6 默认开启，这里显式设置属性更稳妥）
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("PDF2MD")
    window = MainWindow()
    window.show()
    return app.exec()


def main() -> int:
    args = sys.argv[1:]
    if args and args[0] == "--cli":
        return run_cli(args[1:])
    return run_gui()


if __name__ == "__main__":
    raise SystemExit(main())
