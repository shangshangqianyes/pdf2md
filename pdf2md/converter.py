"""PDF 转 Markdown 核心引擎。

基于 docling 做双栏学术论文的高精度版面解析，导出时只保留
标题 / 章节标题 / 正文段落 / 列表项（可选表格），并丢弃图片、
公式、脚注、页眉页脚，以及（可选的）参考文献部分。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Optional

from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.document import DocumentStream
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    PdfPipelineOptions,
    AcceleratorOptions,
    TableFormerMode,
)
from docling.datamodel.accelerator_options import AcceleratorDevice
from docling_core.types.doc import DocItemLabel, ImageRefMode


# 匹配「参考文献」标题行。关键词必须作为标题的主体出现（可在 # 号后
# 带编号，关键词后可带说明性后缀或行尾），但避免误伤正文小标题，
# 如 "3.2 Reference Resolution" —— 关键词后面若紧跟另一个实义词
# （如 Resolution）则不算。
# 支持英文 References/Bibliography/Works Cited/Reference List，
# 以及中文 参考文献/引用文献/参考资料。
# 「文献」单独使用歧义大（可能误伤含"文献"的正文标题），不单独匹配。
REFERENCE_HEADING_RE = re.compile(
    r"^[ \t]{0,3}#{1,6}[ \t]+"
    r"(?:\d+[.\)\-]\s*)?"  # 可选编号：1. / 1) / 1-
    r"(?:"
    r"references|reference\s+list|bibliography|works\s+cited|cited\s+references|"
    r"参考文献|引用文献|参考资料"
    r")"
    # 关键词后允许：行尾，或标点/空白，或括号内的说明性后缀（如「（示例）」）；
    # 用 negative lookahead 拒绝紧跟英文字母或汉字，避免 "Reference Resolution"
    # 之类的正文标题被误伤。
    r"(?![a-zA-Z\u4e00-\u9fff])"
    r".*$",
    re.IGNORECASE | re.MULTILINE,
)


@dataclass
class ConvertOptions:
    """转换选项。"""

    keep_references: bool = False  # True=保留参考文献；False=去除（默认）
    keep_tables: bool = False  # True=保留表格
    keep_lists: bool = True  # True=保留列表项
    do_ocr: bool = True  # 扫描版 PDF 需 OCR
    use_gpu: bool = True  # GPU 加速
    image_placeholder: str = ""  # 图片占位（空串=完全去掉图片痕迹）


@dataclass
class ConvertResult:
    """单文件转换结果。"""

    pdf_path: Path
    output_path: Optional[Path]
    status: str  # "success" | "failed"
    message: str = ""
    references_removed: bool = False


class PdfMdConverter:
    """复用 docling DocumentConverter 的批量转换器。

    构造时按选项一次性创建 DocumentConverter；多次 convert() 复用，
    避免重复加载模型。选项变更时（如切换 GPU / OCR）需重建实例。
    """

    def __init__(self, options: Optional[ConvertOptions] = None) -> None:
        self.options = options or ConvertOptions()
        self._device_used: str = ""
        self._converter = self._build_converter()

    # ------------------------------------------------------------------
    # 构建引擎
    # ------------------------------------------------------------------
    def _build_converter(self) -> DocumentConverter:
        opts = self.options

        # 选择设备：优先 GPU，失败自动回退 CPU。
        device = self._pick_device(opts.use_gpu)

        pipeline = PdfPipelineOptions(
            do_ocr=opts.do_ocr,
            do_table_structure=opts.keep_tables,
            # 不生成图片：正文不需要图片文件
            generate_picture_images=False,
            generate_page_images=False,
            accelerator_options=AcceleratorOptions(device=device),
        )
        if opts.keep_tables:
            # 表格结构识别用 ACCURATE 模式，质量更好
            pipeline.table_structure_options.mode = TableFormerMode.ACCURATE

        return DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline),
            }
        )

    def _pick_device(self, want_gpu: bool):
        if not want_gpu:
            self._device_used = "CPU"
            return AcceleratorDevice.CPU
        try:
            import torch  # noqa: WPS433  局部导入，避免冷启动太慢

            if torch.cuda.is_available():
                self._device_used = (
                    f"GPU ({torch.cuda.get_device_name(0)})"
                )
                return AcceleratorDevice.CUDA
        except Exception as exc:  # pragma: no cover  回退路径
            print(f"[pdf2md] GPU 检测失败，回退 CPU：{exc}")
        self._device_used = "CPU"
        return AcceleratorDevice.CPU

    @property
    def device_used(self) -> str:
        return self._device_used

    # ------------------------------------------------------------------
    # 转换
    # ------------------------------------------------------------------
    def convert(self, pdf_path, output_dir) -> ConvertResult:
        """转换单个 PDF，写出 .md 到 output_dir。

        参数:
            pdf_path: PDF 文件路径（str 或 Path）。
            output_dir: 输出目录（str 或 Path），不存在则创建。

        返回:
            ConvertResult。
        """
        pdf_path = Path(pdf_path)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        result = ConvertResult(
            pdf_path=pdf_path,
            output_path=None,
            status="failed",
        )

        if not pdf_path.is_file():
            result.message = "文件不存在"
            return result

        try:
            # 关键：用字节流（DocumentStream）而非直接传路径。
            # docling-parse 的 C++ 底层在 Windows 下对非 ASCII（中文）
            # 路径解析失败，报 "could not load document"。读取为字节流
            # 再交给解析器可彻底规避该问题。
            with pdf_path.open("rb") as fh:
                stream = DocumentStream(
                    name=pdf_path.name, stream=BytesIO(fh.read())
                )
            conv_res = self._converter.convert(stream)
            doc = conv_res.document

            # 只保留正文相关标签：标题、章节标题、正文、（可选）列表/表格。
            labels = {DocItemLabel.TITLE, DocItemLabel.SECTION_HEADER, DocItemLabel.TEXT}
            if self.options.keep_lists:
                labels.add(DocItemLabel.LIST_ITEM)
            if self.options.keep_tables:
                labels.add(DocItemLabel.TABLE)

            md = doc.export_to_markdown(
                image_mode=ImageRefMode.PLACEHOLDER,
                image_placeholder=self.options.image_placeholder,
                labels=labels,
            )

            # 去参考文献
            if not self.options.keep_references:
                md, removed = remove_references(md)
                result.references_removed = removed

            md = cleanup_markdown(md)

            out_file = output_dir / (pdf_path.stem + ".md")
            out_file.write_text(md, encoding="utf-8")
            result.output_path = out_file
            result.status = "success"
            result.message = "完成"
        except Exception as exc:  # pragma: no cover
            # 保留完整堆栈，便于在 GUI 日志中定位真实原因
            import traceback

            tb = traceback.format_exc()
            result.message = f"转换失败：{exc}\n{tb}"
            result.status = "failed"

        return result


# ----------------------------------------------------------------------
# Markdown 后处理（模块级纯函数，便于单测）
# ----------------------------------------------------------------------
def remove_references(md: str) -> tuple[str, bool]:
    """删除「参考文献」标题及其后的全部内容。

    学术论文的 References 几乎总是最后一节，因此匹配到首个独立的
    参考文献标题行后，直接切掉其后所有内容。返回 (新文本, 是否删除)。
    """
    match = REFERENCE_HEADING_RE.search(md)
    if not match:
        return md, False
    # 从该标题行起始处截断
    return md[: match.start()].rstrip() + "\n", True


def cleanup_markdown(md: str) -> str:
    """清理 Markdown 残留与多余空白。"""
    if not md or not md.strip():
        return ""

    lines = md.splitlines()
    cleaned: list[str] = []
    for line in lines:
        # 去掉空的图片占位行（如 "<!-- image -->" / "[]" 等）
        stripped = line.strip()
        if stripped in {"<!-- image -->", "<image>", "[]", "!"}:
            continue
        # 去掉空标题（仅有 # 号、无文字）
        if re.match(r"^[ \t]*#{1,6}[ \t]*$", line):
            continue
        cleaned.append(line)

    text = "\n".join(cleaned)
    # 合并 3 个及以上的连续空行为 2 个
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"
