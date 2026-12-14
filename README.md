# WPS 可编辑科研图复刻 · WPS Editable Figure Recreation

把计算机论文里的模型架构图、算法流程图和系统框图重绘成可编辑的 PPTX。通过 Codex 和 WPS 演示 MCP，在同一份文稿中完成绘制、对照检查和修改。

**[中文 Skill](wps-editable-figure-recreation-zh/SKILL.md) · [English Skill](wps-editable-figure-recreation/SKILL.md) · [下载仓库 ZIP](https://github.com/TianZhiming666/wps-editable-figure-recreation/archive/refs/heads/main.zip)**

## 快速开始

1. 准备 Windows、WPS 演示、Codex 和 Python 3.10 或更高版本。
2. 下载并解压仓库，选一个语言版本，把整个 `wps-editable-figure-recreation-zh` 或 `wps-editable-figure-recreation` 文件夹复制到 `%USERPROFILE%\.codex\skills\`。确认该文件夹内直接包含 `SKILL.md`。
3. 在运行辅助脚本的 Python 环境中执行 `python -m pip install pillow numpy mcp`。使用 SVG 时另需 CairoSVG 及其运行依赖。PDF 请先选取图所在的区域，按原比例导出为 PNG 或 SVG。
4. 按 [WPS MCP 获取与配置指南](wps-editable-figure-recreation-zh/references/mcp-setup.md) 安装并连接 WPS 演示服务，重新打开 Codex 会话并验证连接。仓库不含 WPS 或 MCP 服务本体。
5. 附上清晰的原图，在新对话中输入下面这句话。

> 使用 $wps-editable-figure-recreation-zh 在 WPS 中复刻这张图，要求可编辑。

## 输出与适用范围

- **可编辑 PPTX**。文字、线条、箭头和基础形状优先使用 WPS 原生对象。复杂图标或纹理可能保留为局部图片，交付时说明可编辑范围。
- **WPS 预览与检查记录**。检查字体、颜色、位置、线宽和连接关系。环境支持时默认由独立智能体对照原图复核。
- **当前为测试版**。效果取决于原图清晰度、字体、图形复杂度和本机工具。配套测试检查脚本与交付证据，具体图的还原度需要查看 WPS 实际导出结果。

[绘制细节](wps-editable-figure-recreation-zh/references/implementation.md) · [科研图配置](wps-editable-figure-recreation-zh/references/domain-profiles/research-figure.md) · [空白对话测试](wps-editable-figure-recreation-zh/references/fresh-chat-evaluation.md)

## English quick start

Recreate computer science diagrams as editable slides in WPS Presentation. The workflow uses native text and shapes where possible, checks the WPS export against the reference and identifies any complex artwork retained as local images.

On Windows, install WPS Presentation, Codex and Python 3.10+. Copy the entire English folder into `%USERPROFILE%\.codex\skills\`. Install Pillow, NumPy and mcp in the Python environment used by the helpers. SVG rendering also requires CairoSVG and its runtime dependencies. Export PDF figures to PNG or SVG first.

Follow the [WPS MCP setup guide](wps-editable-figure-recreation/references/mcp-setup.md), start a new Codex chat and attach a reference image.

> Use $wps-editable-figure-recreation to recreate this diagram in WPS as an editable PPTX.

This is a beta workflow. Review the actual exported slide for fidelity. See the [implementation notes](wps-editable-figure-recreation/references/implementation.md) and [fresh chat evaluation](wps-editable-figure-recreation/references/fresh-chat-evaluation.md).
