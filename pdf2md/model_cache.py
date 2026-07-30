"""docling 模型缓存检测与 HF 镜像配置工具。

docling 首次运行会从 Hugging Face 下载版面/表格模型（约 1-2 GB）。
这里提供：
1. 模型缓存探测 —— 用于在 GUI 中提示「正在下载模型」。
2. HF 网络预检 —— 在国内网络下 huggingface.co 常被拦截，
   自动切换到 hf-mirror.com 镜像并禁用 xet 大文件协议。
"""

from __future__ import annotations

import os
import socket
import ssl
from pathlib import Path


def huggingface_cache_dir() -> Path:
    """返回 HuggingFace 默认缓存根目录。"""
    # Windows 下 HF 默认使用 %USERPROFILE%\.cache\huggingface
    home = Path(os.path.expanduser("~"))
    cache_root = os.environ.get(
        "HF_HOME", str(home / ".cache" / "huggingface")
    )
    return Path(cache_root)


def is_model_cached() -> bool:
    """粗略判断 docling 核心模型是否已下载。

    docling 2.115 的版面模型来自 ``docling-project/docling-layout-heron``
    仓库（核心模型，无论什么选项都会用到），存放路径为
    ``<hf_cache>/hub/models--docling-project--docling-layout-heron``。
    若该目录的 snapshots 下有内容，则认为核心模型已缓存，首次下载提示
    可隐藏。

    表格/公式等可选模型仅在用户勾选对应选项时才下载，这里不检测它们，
    以避免误报。
    """
    try:
        hub = huggingface_cache_dir() / "hub"
        # 兼容新版(docling-layout-heron)与旧版(docling-models)两种仓库名
        for repo_folder in (
            "models--docling-project--docling-layout-heron",
            "models--docling-project--docling-models",
        ):
            model_dir = hub / repo_folder
            if not model_dir.exists():
                continue
            snapshots = model_dir / "snapshots"
            if snapshots.exists() and any(
                snap.is_dir() for snap in snapshots.iterdir()
            ):
                return True
        return False
    except Exception:
        return False


def _can_reach(url: str, timeout: float = 4.0) -> bool:
    """探测一个 HTTPS URL 是否可建立 TLS 连接。"""
    try:
        ctx = ssl.create_default_context()
        host = url.split("/")[2]
        with socket.create_connection((host, 443), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as _ssock:
                return True
    except Exception:
        return False


def configure_hf_mirror(force_mirror: bool = False) -> str:
    """根据网络情况配置 HF 镜像，返回所用的 endpoint 说明。

    - 若 force_mirror=True，直接启用镜像。
    - 否则探测：huggingface.co 不可达但 hf-mirror.com 可达时启用镜像。
    - 同时禁用 xet 协议（镜像不支持，会导致 401）。

    在国内典型网络下会自动切换镜像，免去用户手动勾选。
    """
    use_mirror = force_mirror
    if not use_mirror and not os.environ.get("HF_ENDPOINT"):
        # 模型已缓存时无需关心网络；未缓存才需要探测
        if not is_model_cached():
            hf_ok = _can_reach("https://huggingface.co")
            mirror_ok = _can_reach("https://hf-mirror.com")
            use_mirror = (not hf_ok) and mirror_ok

    if use_mirror:
        os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
        os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
        return "hf-mirror.com（国内镜像，已自动启用）"

    # 即使不切镜像，也禁用 xet，避免某些环境下 cas-server 401
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    return os.environ.get("HF_ENDPOINT", "huggingface.co（官方）")

