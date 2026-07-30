"""PyInstaller 打包入口。

打包后 ``pdf2md`` 包不再位于 sys.path 顶层，因此这里把当前文件所在
目录加入 path，再调用 pdf2md.main 的 GUI 入口。
"""

import os
import sys

# 让打包后的 exe 也能 import pdf2md 包
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from pdf2md.main import run_gui

if __name__ == "__main__":
    raise SystemExit(run_gui())
