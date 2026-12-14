# 实施手册：参考图 → WPS 可编辑幻灯片

## 优先复用活连接

存在当前会话的 WPS MCP 工具时，脚本只做不连接WPS的源图/素材/预检工作；绘制、查询、编辑与导出直接调用现有MCP工具。下面三个脚本都带有独立 stdio 客户端，不能在活连接旁再启动：render_scene.py、list_shapes.py、apply_edits.py。实际连接要求 --standalone-session，只有无活工具连接且脚本是唯一控制者时使用。render_scene.py会创建新文稿，因此只适用于尚未建立目标文稿的独立首次绘制；已有目标直接原位编辑。--preflight-only 不打开WPS，无须该标志。

按本页实际执行，并保存每阶段产物。使用现有演示文稿时走“原位修改”；全新绘图时可用随 skill 提供的 JSON 绘制脚本。公开版 WPS MCP 没有 `draw_scene` 等本机扩展，不要将扩展当成前提。当前参考图是唯一视觉基准；旧 PPTX、旧场景、旧预览和旧审计只能作为未验证草稿，不能代替当前任务的测量或验收。

## 新会话的输入分支与阻断条件

- 先用 `scripts\prepare_reference.py` 把附件复制到任务目录并生成 `source-manifest.json`。PNG/JPEG 用 Pillow 读取；SVG 先用 cairosvg 渲染为同尺寸 `reference.png`，但 SVG 源仍是唯一基准。
- SVG 的 `reference.png` 只用于取样、叠加和审计。最终场景必须把文字、边框、线、箭头和可行的 path 拆成 WPS 原生对象；复杂 path 若只能以图片表示，必须记录该局部的不可编辑限制，禁止把整张 SVG/PNG 作为整页图片冒充可编辑复刻。
- PNG/JPEG 没有结构化对象树时，先按区域、颜色连通域、文字/线/图标/容器角色建立当前图的组件表，记录每个可见边界、层级、样式和表示方式；OCR、矢量化或分层工具只生成候选，必须逐项与原图对照后才能进入场景，不能把整张位图作为整页图片。
- 栅格科研图进入 WPS 前，组件表必须额外记录：每个文字块的可见字框、字体类别、字号、字重、行距、基线和锚点；每条线的实线/虚线模式、端点、箭头尺寸和连接锚点；每个重复堆叠单元的可见层数、重叠偏移、标签位置和内部纹理；每个颜色角色的无遮挡 RGB 取样。没有 OCR 或结构化源时，逐区域放大参考图人工转录并复核文字，不能用语义相近的替代文本或用实线代替虚线。未完成这些字段时保持 `ASSET_LOCKED`，不得开始首轮完整绘制。
- 可先运行 `scripts\raster_component_inventory.py <reference.png> <raster-component-inventory.json>` 生成背景估计、主色候选、前景连通域和强水平/垂直线候选。该文件只是测量索引，不能代替人工/视觉核对；随后补齐文字可见字框、每行基线、标题锚点、实/虚线节奏、箭头端点、图层遮挡和组件表示方式，清单完成后才允许进入 `FULL_DRAFT`。
- 无法忠实原生化的复杂图标与纹理，可按可见层制作真正透明的局部素材并记录来源、目标框和不可编辑范围；文字、标签、公式、面板、线和箭头保持原生。禁止用图片覆盖隐藏或同色原生文字。资产不是字体偏差的补救办法，面积比例也不能证明可编辑性。
- 原路径失效时，同名候选只有在尺寸和 SHA-256 与附件证据一致时才可使用；否则写入 `BLOCKED_SOURCE`，不进入 `FULL_DRAFT`。
- `pres create` 可能返回零页演示文稿；创建后必须调用 `slide add`，核对 `slide count` 为 1，再开始绘制。绘制前用一个原生矩形、文字、线和带方向箭头做 smoke check，保存并导出，确认坐标方向和箭头头部行为后再批量绘制。
- 对结构化 SVG，可先运行 `scripts\svg_to_wps_items.py <source.svg> <items.json>`；它会读取 `viewBox`，把可识别的 rect/roundrect/ellipse/circle/polygon/polyline/text/line/path 转为带尺寸的场景对象，并把 marker-end 变成独立箭头头部。输出还包含 `warnings`：嵌入位图、滤镜、CSS 资源或无法可靠转为原生对象的元素必须逐项转成已审阅的透明素材或原生重建，不能被静默丢弃。随后逐项检查样式和对象数量，再调用当前 MCP 提供的 `draw_scene`/path 扩展或把对象分批转换为 `shape_add`；不要未经检查直接把 `items.json` 当成最终交付。
- 对复杂 SVG 或包含 `path`、`roundrect`、渐变、滤镜、纹理的科研图，禁止把 `render_scene.py` 当作完整绘制器；它只覆盖基础场景对象。必须用当前 MCP 的 `draw_scene`/path 扩展或分批 `shape_add`/原生 WPS 对象，按批次激活一次目标文稿；若只能用图片表示局部，先完成透明素材审阅并记录不可编辑限制。
- `items.json` 的坐标、字号和线宽必须和 WPS 画布使用同一坐标系。源图较小时可把目标幻灯片设为源 `W×H` 点；源图较大或对象很多时，优先选择 WPS 稳定的约 960×540 点以内画布，并把所有 x/y/w/h、字号、线宽和箭头尺寸统一乘同一个比例，不能只缩放外框。导出时仍使用原图像素宽高，方便逐像素对照。
- `draw_scene` 或 COM 批量调用失败时，先保存当前目标文稿和最后成功的批次/对象名；批次控制在约 20–60 个对象，并在每批后执行 `shape_organize count/list`、`pres save` 和可选的中间 PNG 导出。若返回 RPC/transport 错误，停止重试，按 `mcp-setup.md` 的单写入连接恢复流程重新激活同一目标文稿，从最后一个成功对象继续；不要重建第二个文稿或重复绘制已成功批次。
- 首次 `pres save` 可能把临时名称（例如“演示文稿1”）改成目标文件名。保存后必须重新调用 `pres list`/`pres get_properties`，用返回的完整路径或新名称更新后续 `presentation_name`；继续使用旧临时名会导致 COM unexpected 或找不到目标文稿。

**最短执行路径：**按第 0 节连接同一个 WPS 实例并锁定目标文稿 → 第 1 节完成全图测量和样式表 → 第 2 节备齐并验收全部图标素材 → 用 `render_scene.py --preflight-only` 在 WPS 外检查基础场景 → 一次性绘制完整图 → 后续只在这个文稿中原位修正和审计。复杂形状超出基础脚本能力时，首次绘制就用实际 MCP/COM 实现。已有 PPTX 直接进入原位修改分支。复制场景文件的命令：

```powershell
$skillDir = Join-Path $env:USERPROFILE '.codex\skills\wps-editable-figure-recreation-zh'
Copy-Item (Join-Path $skillDir 'examples\basic-scene.json') '.\scene.json'
```

编辑 `scene.json` 时以示例中的 `card`、`label`、色块和线段为语法模板；每个对象单独占一条 JSON 记录，`objects` 顺序就是从底到顶的绘制顺序。保存为 UTF-8 后先做离线预检，再首次绘制完整场景。示例 JSON 只是语法模板，不要为校准另开一份演示文稿。

## 0. 连通 WPS，跑最小验证

1. 先直接调用已连接 WPS MCP 的 `app info` 和 `pres list`；成功时跳过本地 Python 探针。仅当无活连接时，按 [获取与配置指南](mcp-setup.md) 找到或安装服务，并运行 `scripts/probe_wps_mcp.py` 做只读握手；MCP 只在源码目录时传入 `--source-root <office-mcp 仓库路径>`，不必为了探针失败而重装一个已正常连接的服务。公开版若报 `NameError: name 'true' is not defined`，先运行指南中的只读诊断，再按命中结果执行备份修复。
2. 核对输出：真实工具列表含 `app`、`pres`、`slide`、`shape_add`、`shape_format`、`font`、`export`。在目标文稿中先绘制一个代表性对象并保存、导出 PNG，以此验证写入链路；`enabled`、脚本退出码或只看到 WPS 窗口，均不足以证明绘图链路完整。
3. 运行 `pres list`，按 `fullname` 而非窗口标题匹配目标 PPTX；已打开就 `pres activate`，仅在未打开时 `pres open`。记录页面尺寸。用户已有 PPTX 时先备份。整个任务保留一个目标文稿，不为每次校准或审计新建演示文稿。

## 1. 测量参考图并写组件表

使用 Pillow 读取原图真实像素尺寸；工作坐标系的原点是左上角，所有组件边界先记为像素。下例会输出尺寸及无遮挡区域的中位 RGB；把 `--roi` 四个值换成实际矩形的左上、右下坐标，也可用 `--pixel X Y` 检查单点：

```powershell
$skillDir = Join-Path $env:USERPROFILE '.codex\skills\wps-editable-figure-recreation-zh'
& $wpsMcpPython -m pip install Pillow
& $wpsMcpPython (Join-Path $skillDir 'scripts\sample_reference.py') --image '.\reference.png' --roi 20 20 45 45
```

建立 `scene.json` 或组件表，每行至少记录：`id`、类别、`x/y/w/h`（可见内容边界）、层级、容器或连接对象、文字、填充/描边 RGB、线宽、字体、制作方式和是否必须可编辑。连接线另记两个端点及箭头方向。重复卡片分别量图标与文字的偏移，不先假定相同模板。

选择一个便于 WPS 编辑的页面宽度，例如 `slide_width_pt=960`。换算系数 `k=slide_width_pt / reference_width_px`；把参考图的每个坐标、尺寸、线宽和字号乘 `k` 后交给 WPS。导出 PNG 时仍使用原图像素宽高，方便逐像素对照。这些值是操作例子，不是所有图必须使用的固定尺寸。

取色时按角色分开：背景、边框、文字、连线、强调色分别在无遮挡的内部区域重复运行 `sample_reference.py --roi`，不取抗锯齿边缘。窗口内若有渐变，应沿明暗方向取多个区域，记录色差而不只记一个色号。

把色号、取样坐标和视觉作用写入样式表。再记录字体、字重、行距、线宽、端点、虚线、箭头尺寸、圆角、渐变和纹理。对有内部细节的图标，记录特征位置与间距，而不仅是外框。完整绘制前一次核对组件数量、所有连接的方向、图标与容器及文字的偏移、图层次序；这些属于首次绘制输入，不属于第二版待办。

## 2. 给每个组件选制作方式

- 文字、边框、卡片、普通图标、节点、连线和箭头：优先 WPS 原生对象。
- 常见图标：先检查 WPS 内置图库；比较轮廓、内部间距和线条风格，只有高度相似才使用。
- 复杂图标：先找原始矢量或干净的高分辨率素材；不得把低清裁切直接放大。确需生图时，用原图约束轮廓、配色、纹理、光影和透明边缘，并在最终显示尺寸对照。
- 图片素材的使用必须记在组件表中；整张参考图不得作为幻灯片背景冒充复刻。

为每个复杂图标建立素材记录：参考图裁切框、目标可见框、选用方式、文件路径、源像素尺寸、透明通道、轮廓与纹理检查结论。需要抠图时先裁切并清理边缘；低清抠图无法保留必要细节时，用该局部原图作为生成/重建参考，要求轮廓、内部结构、配色、光影和纹理一致，再制作高清透明素材。先在最终插入尺寸下与原图局部并排检查；不合格就重做，不能先放一个粗糙占位图标进入 WPS。简单箭头、圆点和连线继续用原生对象。

如果图片对象进入基础场景，给需要透明底的图标设置 `"requires_alpha": true`，可设置 `"min_source_scale": 2` 要求源素材宽高至少是最终显示尺寸的两倍。例如：

```json
{"id":"detail_icon","type":"picture","filepath":"assets/detail_icon.png","source_crop":[120,80,184,144],"x":120,"y":80,"w":64,"h":64,"requires_alpha":true,"min_source_scale":2}
```

这些字段由预检脚本核对文件、真实 alpha 和分辨率。`source_crop` 是参考图中的局部矩形，省略时默认使用目标框。生成素材时把该局部图作为图像参考，要求“仅重建此图标，保留外轮廓、内部结构、线宽、颜色、光影和必要纹理；透明背景；不要添加文字或新元素；输出尺寸足够在目标大小清晰显示”。不要只给文字描述就生成一个语义相近但视觉不同的图标。

首次绘制前生成原图局部、素材白底和棋盘底的并排检查图；逐个判断轮廓、纹理及透明边缘，相似度不够就先返工：

```powershell
& $wpsMcpPython (Join-Path $skillDir 'scripts\review_assets.py') --scene '.\scene.json' --reference '.\reference.png' --output '.\assets-review.png'
```

该脚本没有图片素材时会提示检查原生图标方案。多组件或细节丰富的图，在此阶段让独立视觉审计智能体对照原图、组件表和素材检查图，报告漏项、位置、颜色与纹理问题；主智能体先修完 P0/P1 再进入 WPS。所有需要的素材与原生绘制方案都准备好后再开始完整绘制。

## 3. 预检完成后首次绘制整图

全新文稿可复制 [基础场景示例](../examples/basic-scene.json) 到工作目录，替换画布与组件。`objects` 数组按从底到顶排列；每项 `id` 唯一。基础脚本支持 `rect`、`oval`、`text`、`line`、`arrow`、`picture`。`x/y/w/h`、`x1/y1/x2/y2` 和 `font_size_px` 均为参考图像素；颜色写六位 RGB；`picture.filepath` 写实际素材路径。生成的 `.objects.json` 记录语义 `id` 到 WPS 形状名称的对应关系。

先核对当前 MCP 的颜色解析与已知版本行为；如已证实红蓝颠倒，首次绘制就加 `--swap-rb`，不要重写量得的颜色表。若尚不确定，在同一个目标文稿的代表性对象上检查首次 WPS 预览并按颜色组修正。若空白布局 12 不可用，脚本会尝试布局 1 并清理新页占位符。基础脚本只支持普通矩形、椭圆、文字、线、箭头和图片；需要高保真自由曲线、渐变或复杂纹理的图，应在首次完整绘制中用实际 MCP/COM 原生对象或已验收素材，而不是让基础脚本先生成粗糙轮廓稿。

```powershell
$skillDir = Join-Path $env:USERPROFILE '.codex\skills\wps-editable-figure-recreation-zh'
$scene = '.\scene.json'
$renderer = Join-Path $skillDir 'scripts\render_scene.py'
& $wpsMcpPython $renderer --scene $scene --preflight-only
# 预检和图标目视检查通过后，仅运行一次完整绘制：
& $wpsMcpPython $renderer --scene $scene --output '.\figure.pptx' --preview '.\figure.png' --standalone-session
```

`--preflight-only` 不打开 WPS，会先检查全部组件类型、必填坐标、图片文件、透明度和源分辨率；它不能判断图片是否像原图。若未将 MCP 安装进该 Python，在正式绘制命令后加 `--source-root <office-mcp 仓库路径>`；若颜色通道已证实颠倒，另加 `--swap-rb`。脚本使用公开版的基础 MCP 工具创建目标文稿一次，拒绝覆盖既有文件；输出应包含 PPTX、WPS 导出 PNG 和 `.objects.json`。复杂效果按实际 MCP/COM 能力在首次完整绘制中完成，并记录对象名；不要悄悄把整块内容变成图片。

## 4. 修改已有 PPTX 或修正细节

对用户已有文件，先做可恢复副本。下面的命令先用 `pres list` 查完整路径，已打开则激活，未打开才调用 `pres open`；随后执行 `shape_organize list`，把各页形状的名称、类型、坐标和可选文字写入 JSON。它只读取，不保存修改。将 JSON 中的 `properties.slide_width` 填入修改文件的 `canvas.slide_width_pt`，将实际目标对象的 `name` 用作 `shape_name`：

```powershell
& $wpsMcpPython (Join-Path $skillDir 'scripts\list_shapes.py') --input '.\existing.pptx' --include-text --output '.\existing.shapes.json' --standalone-session
```

若 MCP 未安装进该 Python，增加 `--source-root <office-mcp 仓库路径>`。新建文稿也可直接查绘制脚本生成的 `.objects.json`。按问题类别集中编辑：位置用 `shape_format set_position`，颜色用 `set_fill`/`set_line`，文本用 `text set`，字体用 `font`。

可复制 [批量修改示例](../examples/basic-edits.json) 修改 `edits` 数组；每项用 `id` 加 `.objects.json` 定位，或直接写 `shape_name`。同一文件中的坐标和字号沿用参考图像素。对新建文稿运行：

```powershell
$editor = Join-Path $skillDir 'scripts\apply_edits.py'
$edits = Join-Path $skillDir 'examples\basic-edits.json'
& $wpsMcpPython $editor --input '.\figure.pptx' --edits $edits --object-map '.\figure.objects.json' --in-place --preview '.\figure-v2.png' --standalone-session
```

用户已有 PPTX 无对象映射时，用上述 `list_shapes.py` 查形状名称，改用 `shape_name` 字段并省略 `--object-map`。对从原图像素测得的坐标，要将 `canvas.width_px` 设为原图宽度、`canvas.slide_width_pt` 设为现有幻灯片宽度；脚本会执行换算。连续修正同一图时使用 `--in-place` 并省略 `--output`：脚本先在同目录保存带时间戳的备份，然后在已打开的目标文稿内保存。只有用户要求独立版本时才用 `--output`；每轮预览使用新文件名，或显式加 `--overwrite` 覆盖本轮预览。以下是脚本内部对应的基础 MCP 调用形状，坐标单位为 WPS 点：

```python
await session.call_tool("pres", arguments={"action": "activate", "name": presentation_name})
await session.call_tool("shape_format", arguments={
    "action": "set_position", "name_or_index": shape_name,
    "left": x_pt, "top": y_pt, "width": w_pt, "height": h_pt,
    "slide_index": 1,
})
await session.call_tool("pres", arguments={"action": "save"})
await session.call_tool("export", arguments={
    "action": "slide_image", "filepath": preview_png,
    "slide_index": 1, "img_width": reference_width_px,
    "img_height": reference_height_px,
})
```

每次保存前明确激活目标文稿；原位修改时 `pres save` 不传 `filepath`。仅在用户要求独立版本而执行 `SaveAs` 后，下一次激活才使用新文件名。需要新增的对象先调用 `shape_add` 并记录返回名称，复杂形状再按当前服务提供的扩展或 WPS COM 处理。COM 设置可能静默失效，必须检查 WPS 导出画面。遇到负方向线段、文字可见边界、渐变等问题，查 [WPS MCP 技术说明](wps-mcp.md)。

## 5. 默认独立审计与批量修正

首次完整导出后，先生成同尺寸叠加图和差异图；两者只是内部定位产物，不能作为最终交付，也不能仅凭差异均值判定通过：

```powershell
python (Join-Path $skillDir 'scripts\compare_previews.py') --reference '.\reference.png' --preview '.\preview.png' --overlay '.\overlay.png' --diff '.\diff.png'
```

默认启动独立视觉审计智能体，向它提供原图、WPS 预览、叠加图、组件表及可编辑要求。要求它量测文字可见字框、主要图标可见框、便签/卡片边界、箭头头部边界、线宽和代表性颜色，而不是只写总体印象。可直接使用以下任务描述，并替换路径：

> 对照 `<原图>` 与 `<WPS 导出预览>`，参考 `<叠加图>` 和 `<组件表>`。逐区域列出 `组件 id`、原图与预览的像素边界框、差异、严重程度 P0/P1/P2、可执行修改和是否可验收。量测文字可见字框、主要图标可见框、便签/卡片边界、箭头头部边界、线宽和代表性颜色；单独检查文字、颜色、线宽/箭头、图标内部细节、纹理和连接关系；最后检查形状是否满足可编辑要求。若用户要求完美、1:1 或像素级：位置/宽高/基线误差超过 2 px 或 1.5%、箭头头部或线宽差异超过 2 px、任一颜色通道差异超过 5、明显渐变被做成平色、或肉眼可见细节缺失，均必须标 P1，不能写成 P2 或“整体接近”。只报告有证据的差异，不改文件。

P0 是漏项、错连、错方向或主要文字错误；P1 是显著位置、大小、颜色、线宽或纹理差异；P2 是细小边缘或光学微调。审计结论必须指向可执行修改，不接受只说“感觉不对”。首次完整导出以只有 P2 为目标；若有 P0/P1，回查绘制前的组件、素材和样式表，修正后再导出，不把 P0/P1 留作常规后续流程。

文字字段另做方向和排版检查：逐个量测文本框角度、可见字框、每行基线、行间距、内边距和邻近字段的对齐线。便签或卡片外框的旋转不能自动传给内部文字；除非参考图明确要求，字段文字应保持水平、基线平行且不因自动适应字号而上下跳动。文字角度差超过 1 度，或字框、基线、行距差超过 2 px 或 1.5%，标为 P1。审计报告必须指出是容器旋转、文字旋转、字体度量还是对齐锚点导致的问题。

主智能体合并同类问题，一次批量修正所有重复组件；新预览出来后，重点复核之前的问题区域，并扫整页防止回归。不要为同一类问题逐个截图、逐个微移。最后一次修改后必须从同一目标文稿重新保存、导出最终 PNG，并用这张 PNG 做最终审计。若随后继续修改，旧审计立即失效；重新导出，对未通过项和改动区域聚焦复核，再扫整页。存在 P0/P1 时继续修改；只有量化门槛通过、没有重大差异且原生对象可编辑时才可通过。若独立审计报告声称通过，但叠图或边界/颜色量测仍超过门槛，以证据为准，退回修正。没有独立智能体时自行按同样字段审计并说明限制；该草稿不能通过需要独立审计的最终认证闸门，不能伪造独立身份。

在交付文件旁保存 `audit-final.md`，用下面的结构记录实际执行的审计。不要把计划调用或只读查看的工具写成“已使用”。如环境有适合静态图复刻的专用审计 skill，可实际调用并注明名称；否则按上面的提示词启动独立审计智能体。通用产品流程审计不能仅因名字含“审计”就充当图片复刻审计。

```markdown
# 最终视觉审计
- 原图：<完整路径>
- 最终 PPTX：<完整路径>
- 最终 WPS 导出 PNG：<完整路径>
- PNG SHA-256：<Get-FileHash 的实际结果>
Auditor-ID: <真实独立代理名>
Execution-ID: <真实调用记录标识>
- 审计执行者：<真实独立代理名；无独立能力则保持未认证草稿>
- 实际调用的审计 skill/工具：<名称；没有则写无>
- 可编辑性抽查：<抽查对象及结果>
- 发现：<逐项写组件 id、参考与预览位置、P0/P1/P2、修正或残余>
Verdict: <PASS或FAIL，理由放下一行>
```

用 `Get-FileHash -Algorithm SHA256 '.\final-preview.png'` 获取哈希。交付前重新计算：若与记录不同，说明预览已变，必须重新审计并更新报告。只处理最后修改区域的聚焦复核也必须包含整页回归扫描。

## 6. 交付前证据

在 WPS 中重新打开交付 PPTX，随机点选文字、线和一个有代表性的形状或图标（若存在），确认其编辑方式与组件表一致。可再次运行 `list_shapes.py`，核对实际形状数量和名称；渲染脚本报告的 `native_objects` 只统计本次绘制的原生对象。检查最终 WPS PNG、PPTX、`audit-final.md` 和对象映射或修改记录均存在，审计哈希与最终 PNG 一致，结论为通过，且没有未处理的 P0/P1；若有媒体文件，逐项说明用途与可编辑限制。交付时附上审计记录，列出实际调用的 MCP、skill、插件与审计方式，并说明剩余差异。只要没有导出画面证据，不声称已达到像素级一致。

## 字体校准与精确颜色

先隔离不含边框的一行文字，用 `scripts/match_font.py --image <reference.png> --roi X0 Y0 X1 Y1 --text <转录文字> --font <候选.ttf> --output <font-match.json>` 比较候选。可重复传 `--font`，或用 `--font-dir` 扫描本机字体。记录候选实际字体族、字号、字形框；在 WPS 中先导出一个代表标签确认字宽、笔画与基线。若字体包只在应用依赖中，核对许可及来源，按需注册后确认 WPS 真正使用；不能只指定一个不存在的字体名。字体校准不允许把文字变成图片。

量化主色只用来发现颜色组。正式填充、线与字色均从无遮挡区域取精确 RGB，并保存取样位置。透明图的全透明像素不算前景，检测时先合成到已记录的背景。


## 最终证据模式

上面的Markdown报告之外，还必须按 [delivery-evidence.md](delivery-evidence.md) 写出 audit-evidence.json，绑定当前源图、最终PNG、PPTX与独立报告的真实哈希，再运行 verify_delivery.py。审计期间输入文件保持不变，必要时复制不可变快照。未经真实审计不得填写PASS布尔值。


## 外框拟合不能代替字形匹配

同一张图可能混用多种字体。样式表需按正文、粗体问题、标题、图例、变量和不同文字系统分别校准。匹配工具只排名，首次实际WPS校准除了整体bbox和基线，还应比较同一ROI的内部字母分割、几个代表字腔、字间距、平均笔画与积分暗度。边界差异可能仅来自抗锯齿，应做多阈值或高分辨率重采样对照；但系统性缩细/拉散不是抗锯齿。不要用过度字距补偿错误字体，错误字体会在后续审计不断回归。


## 独立模式目标锁与UTF8

基础renderer首次创建后在场景目录写.wps-target.json锁定唯一目标。后续修正必须用apply_edits --input <同一目标> --in-place或同一MCP。不能通过figure-v2/figure-v3等新文件名重新运行创建器来修色或改样式，--overwrite也不绕过锁。读取中文技能/资料用Get-Content -Encoding UTF8或Python -X utf8，不能把乱码当有效指令。


## 长文本累计漂移

每种字体/字重/语言角色，选最长的一行而非最短标签做首次WPS校准。运行 scripts/measure_text_drift.py --reference <reference.png> --preview <WPS预览> --roi X0 Y0 X1 Y1 --output <text-drift.json>。ROI只含这一行，不含卡片框或相邻图标。输出候选字列质心、漂移斜率、末端累计差；分列数量不同则必须人工检查/调整ROI。可重复 --core-threshold 0.35、0.5、0.65（这些是诊断阈值，不是画图固定参数）。跨阈值都存在同方向的逐字累积偏移时，不得因整行bbox只差1–2px而视为纯AA。先核实实际字体、自然字宽和字号，避免用字距抵消错误字形。


## 同行混排与字体回退

同一行中拉丁字母、数字、标点、韩文/中文与公式符号可能使用不同字体。不能仅匹配纯韩文/中文样本，就把整行数字和省略号也交给同一CJK字体。首次校准需选包含实际混排内容的代表行，分别量测各字体run的字形、推进与基线。优先保留同一个可编辑文本框，用MCP font的start/length范围格式为测得的字符区间设置字体/字重，必要时实测WPS的Font.NameFarEast回退；区间索引按当前API的实际约定和UTF16长度验证，不能盲用Python索引。若接口确实无法保持run排版，才用多个原生文本框按原图推进量、同一条基线组合；不能为了单行总宽匹配而拉伸自然字形。图例/粗体标题、上下标和混排正文需分别在首次完整绘制前校准。


## 细线中心、箭头与虚线节奏

可运行 scripts/measure_stroke_profile.py --reference <原图> --preview <预览> --roi X0 Y0 X1 Y1 --axis x --output <stroke-profile.json>；接近垂直线用--axis y。ROI隔离同一段线，排除文字、框角和箭头。脚本输出多阈值线中心/斜率/法向偏移与虚线run、周期、相位候选，不自动给视觉PASS；曲线必须按多个局部ROI检查，箭头尖端/凹底/宽高另量。虚线不能只看中位像素周期，fitted_period_px可揭示源缩放造成的非整数节距；分别匹配实段、空段、相位和端帽，最终以WPS导出为准。内置样式不精确时改用原生细线分段，或按技术说明写入DrawingML自定义dash后由WPS重开验证。

## 样式校准闸门与 FULL_DRAFT

完整绘图前先建立 `calibration-matrix.json`，包含 `text_checks`、`stroke_checks` 和 `fill_checks`。文字记录 `component_id`、`source_roi`、原文、样式签名、参考可见字框、WPS 测试对象、导出哈希、阈值组、两侧字列数、字框/基线/累计漂移误差和 `pass`；线条记录 `component_id`、`source_roi`/`axis`、样式签名、WPS 测试对象、导出哈希、参考与导出拟合周期、on/off 长度、最大累计相位误差、中心线/端点误差、端帽和 `pass`；填充记录区域角色、纯色/渐变/纹理分类、源图与导出多点 RGB、渐变方向/停靠点及 `pass`。字体签名包含实际字体、字号、字重、斜体、语言/字符 run 与行距；线条签名包含线宽、端帽、实虚线及 on/off 节奏。每个不同签名独立校准，不能用同一语义类别或相近颜色的另一个样式代替。

每种文字签名选该签名中实际最宽的标签；若存在混排 run，再加一条包含该组合的真实文本。把原文放入同一目标文稿的原生临时对象，放在对应源 ROI 的坐标上，用真实 WPS 导出后测可见字框、基线、逐字自然间距与首字锚定累计漂移。运行 `measure_text_drift.py` 并用至少三个核心阈值复核；自动分列数量不同先人工确认字形对应。校准目标为边界差不超过 2 px、基线差不超过 1 px、稳定累计漂移不超过 1.5 px，且无裁切、错误替代字形或真实字重失配。阈值敏感的边缘差异需用高分辨率等比导出或墨迹/字形证据分类，不能直接记作通过。

每种线条签名选择最长的实际路径；若它包含虚线，使用 `measure_stroke_profile.py` 拟合周期并检查实段、空段、相位、中心线、端点和端帽。以最长实际路径核算累计相位误差，目标不超过 1 px；中心线/箭头端点偏差不超过 1 px。WPS 内置样式达不到该门槛时，先在样例上改为原生分段线/复合自由形状，再导出复测。每条不同几何路径仍分别核对起终点与近箭头局部斜率，不能把样式代表通过当成其他路径几何通过。

对细线与箭头杆，隔离几处无文字/交点的垂直截面，以局部背景和线色归一化覆盖度，同时比较多阈值核心宽、中心线与覆盖积分等效宽。中心线重合不代表粗细一致；跨样本稳定的约 15% 以上等效宽差需要分类和修正，不能因绝对差不足 2 px 而忽略，也不能仅凭一种墨迹统计断定真实加粗。轮廓描摹应重建覆盖边界或“中心线＋实测线宽”；把暗像素中心连成封闭路径可能收缩原笔画。简单箭头先用原生线/闭合几何校准，按各自源线宽修正，不全局统一加粗。

每种填充角色至少在无遮挡内部沿两个方向多点取样；有连续颜色变化时，先区分真实渐变、阴影、纹理和压缩噪声。真实渐变使用原生填充并在导出相同坐标复核多个停靠点，不用中间色、主色候选或单点 RGB 代替。源图平坦区域保持平坦；确实存在的局部纹理按资产分支保留。所有检查与导出哈希绑定后才记录 `STYLE_CALIBRATION_PASSED` 并进入 `FULL_DRAFT`。校准失败或关键项不可测时，留在校准阶段处理；临时对象在全图绘制前从同一目标文稿删除。
