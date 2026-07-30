# PDF2MD — PDF 批量转 Markdown

把 PDF 文献（尤其是双栏学术论文）拖进窗口，批量转换为 **Markdown**，
**只提取正文内容**：标题 + 章节标题 + 正文段落（可选列表/表格），
**自动去除图片、公式、页眉页脚、参考文献**。

基于 [docling](https://github.com/docling-project/docling) 本地 AI 模型做
高精度版面解析，支持 **GPU 加速**。

---

## 功能特点

- ✅ **拖拽批量转换**：拖入 PDF 文件或整个文件夹，自动递归收集
- ✅ **只提取正文**：去除页眉页脚、图片、公式、脚注
- ✅ **去除参考文献**：自动识别 References/参考文献 节并截断
- ✅ **双栏友好**：docling 版面分析正确还原阅读顺序
- ✅ **GPU 加速**：支持 NVIDIA 显卡（RTX 5060 Ti 等 Blackwell 架构）
- ✅ **完全本地**：除首次下载模型外，无需联网，文献不上传
- ✅ **Windows 桌面快捷方式**：安装后双击图标即用

---

## 系统要求

- **Windows 10 / 11**
- **Python 3.10 / 3.11 / 3.12**（需加入 PATH）
- （可选）**NVIDIA 显卡**，驱动支持 CUDA 12.8 及以上 → 启用 GPU 加速
- 首次使用需联网下载模型（约 1–2 GB）

> 你的环境若是 RTX 50 系列（5060/5070/5080/5090，Blackwell 架构），
> 安装脚本会自动安装 **CUDA 12.8 版 PyTorch**，这是使用 GPU 的必要条件。

---

## 快速开始（推荐）

### 第 1 步：安装

双击 **`install.bat`**，等待安装完成（首次需下载 PyTorch 等较大依赖，请耐心等待）。

安装脚本会自动：
1. 创建虚拟环境 `venv`
2. 安装 PyTorch（CUDA 12.8）、docling、PySide6
3. 在桌面创建 **PDF2MD** 快捷方式（直接指向 pythonw.exe，启动 GUI 无黑框）

### 第 2 步：运行

双击桌面的 **PDF2MD** 图标即可启动图形界面（直接启动，无控制台窗口）。

也可双击目录里的 `PDF2MD.bat`（此方式会保留一个控制台窗口，便于查看报错）。

### 第 3 步：转换

1. 把 PDF 文件/文件夹**拖到**窗口顶部虚线区域（也可单击选择）
2. 选择输出位置（默认与 PDF 同目录）
3. 按需勾选选项（见下）
4. 点 **▶ 开始转换**

> ⏳ 首次转换时会下载 AI 模型（约 1–2 GB），请保持联网、耐心等待，**仅首次需要**。
> 国内下载慢可在界面勾选「**国内镜像(HF)**」再开始转换。

---

## 选项说明

| 选项 | 默认 | 说明 |
|---|---|---|
| 去除参考文献 | ✅ 开 | 去掉文末 References/参考文献节 |
| 保留表格 | ⬜ 关 | 默认不保留表格（仅正文文字）；开启后保留表格结构 |
| 保留列表项 | ✅ 开 | 保留项目符号/编号列表 |
| 扫描版 OCR | ✅ 开 | 扫描版/图片型 PDF 需开启；纯电子版 PDF 关闭可加速 |
| GPU 加速 | ✅ 开 | 使用显卡加速；无显卡或驱动不支持时自动回退 CPU |
| 国内镜像(HF) | ⬜ 关 | 模型下载走 `hf-mirror.com`，国内更快 |

---

## 命令行用法（单文件转换 / 测试）

```bash
# 激活虚拟环境后
python -m pdf2md.main --cli "论文.pdf" "输出目录"
```

不指定输出目录则与 PDF 同目录。

---

## 目录结构

```
pdf2md/
├── pdf2md/
│   ├── converter.py    # 核心引擎：docling 转换 + 去参考文献 + 清理
│   ├── worker.py       # 后台批量转换线程
│   ├── window.py       # 拖拽 GUI（PySide6）
│   ├── model_cache.py  # 模型缓存检测
│   └── main.py         # 入口（GUI / CLI）
├── install.bat         # 一键安装（主方式）
├── PDF2MD.bat          # 启动脚本
├── build_exe.bat       # 可选：打包成 exe（实验性）
├── run_exe.py          # PyInstaller 入口
├── requirements.txt
└── README.md
```

---

## 输出内容说明

转换后的 `.md` 文件保留：

- 文档标题（`#`）
- 各级章节标题（`##` `###` …，docling 版面分析自动识别层级）
- 正文段落
- 列表项（可选）

**自动丢弃**：图片、图表、图注、公式、脚注、页眉、页码、（可选）表格、（可选）参考文献。

---

## 常见问题

**Q：首次转换卡住很久？**
A：首次需下载 AI 模型（1–2 GB）。如在国内，勾选「国内镜像(HF)」可加速。下载一次后永久缓存。

**Q：提示「sm_120 not compatible」或 GPU 不生效？**
A：说明 PyTorch 版本不对。请重新运行 `install.bat`，它会安装 CUDA 12.8 版 PyTorch。或手动：
```
venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128 --force-reinstall
```

**Q：参考文献没去掉？**
A：本工具通过匹配独立的「References / 参考文献」标题行来截断，覆盖绝大多数论文。极少数论文参考文献节无标题、或标题写法特殊，可能识别不到——可手动在 md 末尾删除。

**Q：想保留图片/表格怎么办？**
A：勾选「保留表格」可保留表格。当前版本默认不提取图片（仅正文文字），如需图片可后续扩展。

---

## 技术说明

- **解析引擎**：[docling 2.115.0](https://github.com/docling-project/docling)（IBM Research / LF AI & Data Foundation）
- **正文过滤**：通过 docling 的版面标签（`TITLE/SECTION_HEADER/TEXT/LIST_ITEM/TABLE`）在导出阶段精确过滤，天然丢弃图片/公式/页眉页脚
- **去参考文献**：正则匹配独立的参考文献标题行后截断文末
- **GUI**：PySide6（Qt for Python），Windows 原生拖拽

---

## License

本项目采用 [MIT License](LICENSE) 开源，可自由使用、修改和分发。
