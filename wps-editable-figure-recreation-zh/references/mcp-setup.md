# 获取与配置 WPS 幻灯片 MCP

当技能可用、但新窗口找不到 WPS 幻灯片工具时，先按本指南排查。技能只是操作说明，不包含或自动安装 MCP 服务。

## 新会话的最短验证闭环

技能加载后，先确认当前聊天能看到并调用 `mcp__wps_slide_mcp__app`、`mcp__wps_slide_mcp__pres` 和 `mcp__wps_slide_mcp__export`。如果工具命名空间不存在，技能不能把它热加载进当前聊天；完成配置后必须重新打开 Codex 会话，再从下面第一步重新验证。不要因 `codex mcp list` 显示 `enabled` 就开始绘图。

在 PowerShell 中依次检查：

```powershell
Get-Command codex -ErrorAction Stop
Get-Command py -ErrorAction Stop
codex mcp get wps_slide_mcp
codex mcp list
```

重新打开会话后，必须实际调用 `app info`、`pres list`，再在目标文稿里添加一个代表性原生对象、保存并导出一张 PNG，并检查保存路径存在且文件非零、能被再次列出/打开。只有这些调用和文件验证都成功，才将阶段标为 `MCP_READY`/`SAVE_VERIFIED`。若 `app info` 路径不是 Kingsoft/WPS Office，或可见进程不是同一路径下的 `wpp.exe`，阻断绘图并报告实际路径。

## 单写入连接与断线恢复

同一任务只能有一个智能体/进程持有 WPS MCP 的写入连接。视觉审计智能体只读取已经导出的 PNG、原图、叠加图、差异图和组件表，不能调用 WPS MCP，不能打开/创建/保存演示文稿，也不能启动第二个 COM 连接。这样可以避免多个 `wps_slide_mcp.server` 进程抢同一 WPS 实例，产生无标题文稿、`Item.Name`/`Open.Name` 或随机 COM 错误。

如果 `app info`、`pres list`、`pres save`/导出或后续调用返回 `RPC 服务器不可用`、`transport closed`、`Item.Name`、`Open.Name`、空的 presentations 列表、保存超时，或同一调用先成功后失败：

1. 立即停止重试和绘图批次，保留当前目标 PPTX、已导出 PNG 和最后成功的对象批次；不要新建第二份目标文稿。
2. 记录该错误及时间，确认只有一个 WPS MCP server 和一个目标 `wpp.exe`。不要为了“清理”而结束用户未确认的其他 WPS 文稿；只有明确确认属于本任务的无标题探针文稿时才可关闭。
3. 在当前会话无法恢复时，按本指南重新检查登记和实际 Python 路径；配置或进程修复后重新打开 Codex 会话，让 MCP 工具重新加载。MCP 工具不能由 skill 热加载，不能用离线 PPTX 结果冒充已经恢复。
4. 新会话先重新完成 `app info` → `pres list` → 激活同一个完整路径 → 代表性对象读写/保存/导出四步，全部成功才恢复未完成批次。首次保存后重新读取 `pres list`，因为临时文稿名可能变成文件名；后续调用必须使用新返回的 `name`/`fullname`。恢复时从最后一个成功对象继续，先用 `shape_organize count/list` 确认已完成对象，禁止重复绘制。

若只是审计代理报告差异，主智能体在同一个目标文稿内修改、保存、导出并重新审计；审计代理不得自行“修图”。

## 来源与先决条件

- 公开项目：[hinora/office-mcp](https://github.com/hinora/office-mcp)。其 README 包含 WPS 幻灯片 MCP 的安装说明；[Releases](https://github.com/hinora/office-mcp/releases) 提供可查看的发布包。下载前核对仓库地址及发布资产。
- 需要 Windows 和已安装的 WPS 演示。源码安装还需要 Python 3.10+；按项目依赖安装 `mcp`、`pywin32` 等。其他操作系统不能使用该项目的 Windows COM 自动化。
- 先检查当前机器是否已有可用的 WPS MCP，避免覆盖已有连接。Codex Document Control 没有 WPS 会话，只说明这个入口没有会话。

执行任务的 AI 应逐步**运行并检查结果**，不应只把下方命令转述给用户：先看 `codex mcp get wps_slide_mcp` 是否已有登记；已有且能握手就直接使用；没有才安装。若登记指向失效路径，先核对用户现有配置，再修正该条登记。每一步报错时以实际错误定位问题，不要继续假定安装成功。

## 推荐：从源码安装并接入 Codex

以下命令在 Windows PowerShell 中运行。`$wpsMcpDir` 是本机选择的目录；不要复制别人机器的绝对路径。若无 Git，可在仓库页面选择 **Code → Download ZIP**，解压后把 `$wpsMcpDir` 设为解压目录，跳过 `git clone`。

没有 Git 时也可直接运行下面的下载与解压命令，然后从下方“创建虚拟环境”继续。选择一个尚不存在的安装目录，避免覆盖现有文件：

```powershell
$wpsMcpParent = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'mcp-tools'
New-Item -ItemType Directory -Path $wpsMcpParent -Force | Out-Null
$wpsMcpArchive = Join-Path $wpsMcpParent 'office-mcp-main.zip'
Invoke-WebRequest 'https://github.com/hinora/office-mcp/archive/refs/heads/main.zip' -OutFile $wpsMcpArchive
Expand-Archive -LiteralPath $wpsMcpArchive -DestinationPath $wpsMcpParent
$wpsMcpDir = Join-Path $wpsMcpParent 'office-mcp-main'
```

有 Git 时先获取源码，**不要覆盖已有目录**：

```powershell
$wpsMcpDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'office-mcp'
git clone https://github.com/hinora/office-mcp.git $wpsMcpDir
```

创建虚拟环境。无论使用 Git 还是 ZIP，此时 `$wpsMcpDir` 都必须指向包含 `pyproject.toml` 的解压或克隆目录：

```powershell
py -3 -m venv (Join-Path $wpsMcpDir '.venv')
$wpsMcpPython = Join-Path $wpsMcpDir '.venv\Scripts\python.exe'
& $wpsMcpPython -m pip install -e $wpsMcpDir
```

公开仓库的一个已测试修订在 Python 工具定义中使用了 JSON 的 `true`/`false`，导致 MCP 启动时报 `NameError: name 'true' is not defined`。本技能提供**仅修这两个精确字串**的诊断脚本。先只读诊断；若输出 `Found` 或启动遇到上述错误，再运行 `--apply`。它先备份本机 `server.py`；未命中时不改文件。修改后重新运行只读诊断，应输出 `No known true/false typo found`：

```powershell
$skillDir = Join-Path $env:USERPROFILE '.codex\skills\wps-editable-figure-recreation-zh'
$repair = Join-Path $skillDir 'scripts\repair_office_mcp.py'
$repairCheck = & $wpsMcpPython $repair --source-root $wpsMcpDir
$repairCheck
if ($repairCheck -match '^Found:') { & $wpsMcpPython $repair --source-root $wpsMcpDir --apply }
& $wpsMcpPython $repair --source-root $wpsMcpDir
```

用下面的只读探针确认 MCP 握手与 WPS 连接，再把 MCP 登记给 Codex。实际绘制、保存和导出在本次任务的目标文稿中验证：

```powershell
$probe = Join-Path $skillDir 'scripts\probe_wps_mcp.py'
& $wpsMcpPython $probe --source-root $wpsMcpDir
codex mcp add wps_slide_mcp -- $wpsMcpPython -m wps_slide_mcp.server
codex mcp list
```

仅在 `codex mcp get wps_slide_mcp` 确认该名称尚未登记时，执行上面的 `codex mcp add`；若已存在，核对原登记是否指向同一个可用服务，需要修复时先备份配置，再针对该登记修改。`pip install -e` 会把模块装入专用虚拟环境，因此这一路线不需要手写 `PYTHONPATH`。如果 `py -3` 不存在，使用本机 Python 3.10+ 的实际路径创建虚拟环境。`codex mcp add` 只配置 Codex；其他 MCP 客户端要采用其自身格式，参考项目 README。

如果 Codex CLI 不在 PATH，但可编辑用户的 `~/.codex/config.toml`，可在确认现有配置后加入等效内容，并把示例路径换成本机虚拟环境中 `python.exe` 的真实绝对路径：

```toml
[mcp_servers.wps_slide_mcp]
command = 'C:\实际安装目录\office-mcp\.venv\Scripts\python.exe'
args = ["-m", "wps_slide_mcp.server"]
```

## 可选：使用发布包

若 Releases 中有适合当前 Windows 的 `wps-slide-mcp.exe`，可按发布页说明下载、解压，然后将可执行文件的实际绝对路径登记为 Codex 的 stdio 服务：

```powershell
$wpsMcpExe = 'C:\实际安装目录\wps-slide-mcp.exe'
codex mcp add wps_slide_mcp -- $wpsMcpExe
codex mcp list
```

不要假定某个版本或文件名始终存在；先核对当前发布资产。安装来源和连接路径只需选一种。

## 验证与能力差异

源码安装后，使用**同一个虚拟环境的 Python**运行本 skill 附带的检查脚本。下例采用默认 Codex 技能目录；若 skill 装在别处，按实际 `SKILL.md` 所在目录设置 `$skillDir`。日常绘图只运行第一条；第二条仅用于没有目标文稿时的独立服务自检，会临时创建并关闭测试文稿：

```powershell
$skillDir = Join-Path $env:USERPROFILE '.codex\skills\wps-editable-figure-recreation-zh'
$probe = Join-Path $skillDir 'scripts\probe_wps_mcp.py'
& $wpsMcpPython $probe
& $wpsMcpPython $probe --draw
```

第一条脚本命令必须输出 `CONNECTED`、实际工具列表和 `APP` 信息；然后在目标文稿中绘制一个代表性对象，保存并导出 PNG，检查文件与 WPS 画面。若运行独立自检，第二条还须输出测试演示文稿与 PNG 的路径，检查文件能打开。部分 WPS COM 接口会在应用信息中显示兼容名称 `Microsoft PowerPoint`；必须核对同一个 MCP 绑定 COM 对象的 `Application.Path`、对应进程、可见 WPS 窗口和打开的文稿。只有绑定对象路径位于 Kingsoft/WPS Office 且对应进程为 `wpp.exe` 时，即使 Name 为 Microsoft PowerPoint，才可记录为 WPS 宿主并注明兼容名称。机器上另有 WPS 进程不能证明 MCP 控制的是 WPS；绑定对象路径为 Microsoft Office 或无法关联时必须阻断。随后重新打开 Codex 窗口或会话，让配置加载；在新窗口再次调用 WPS MCP 的 `app` 信息或 `pres` 列表。`codex mcp list` 显示 `enabled` 只代表登记成功，不代表握手、绘图、保存和导出均成功。若当前窗口尚未加载新工具，可重开窗口；也可参考检查脚本中的 `ClientSession` 用 stdio 直接调用已验证的服务继续任务。

常见失败按报错处理：`git` 不存在就使用上面的 ZIP 路线；`py` 不存在就找到并使用已安装的 Python 3.10+；`No module named wps_slide_mcp` 通常表示 `codex mcp add` 指向的 Python 与安装依赖的虚拟环境不同；`win32com` 或 `pythoncom` 缺失时在同一环境重新安装项目依赖；`NameError: name 'true' is not defined` 用上述诊断修复；COM 启动错误时检查 Windows 上的 WPS 演示是否已安装且可打开。若 `CustomLayouts(12)` 添加空白页失败，本技能绘制脚本会尝试布局 1 并删除新页自带占位符；探针也会尝试布局 1。修复后重新运行检查脚本，不要凭 `enabled` 猜测成功。

公开仓库提供基础形状、文字、演示文稿管理和导出工具。一次本地复刻使用的 `draw_scene`、`refine_scene`、`finalize_scene` 属于该机器尚未发布的扩展，不能假定下载公开仓库后就有。始终以当前服务返回的工具列表为准：有扩展时可使用；没有时用公开服务的基础工具组合实现原生可编辑对象。先用代表性样例校验颜色通道、线条方向和导出外观，因为不同版本的 COM 行为可能不同。不要把未安装扩展误报为连接失败。

如果安装或连通性验证失败，说明失败在哪一步以及所需条件；不要默默改成仅用离线库生成 PPTX，并声称它已通过 WPS MCP 绘制。


## 探针解释器与登记环境

本地Python不能直接import wps_slide_mcp，不代表已登记的MCP缺失；它可能只在登记command的虚拟环境或env.PYTHONPATH下可见。先读当前CODEX_HOME/config.toml中该服务的command、args和env，再按完全相同的环境握手，不因任意Python导入失败就重装。probe_wps_mcp.py未传--source-root时会读取当前登记；已传源码路径则沿用显式路径。中文资料用UTF8读取。
