# Acquire and configure the WPS slide MCP

Use this guide when the skill is available but a new window cannot find WPS slide tools. The skill contains instructions; it does not bundle or automatically install an MCP server.

## Short verification loop for a new chat

After loading the skill, first confirm that this chat exposes and can call `mcp__wps_slide_mcp__app`, `mcp__wps_slide_mcp__pres`, and `mcp__wps_slide_mcp__export`. A skill cannot hot-load a newly configured MCP into the current chat; after changing configuration, reopen the Codex chat and repeat the first check. Do not start drawing because `codex mcp list` says `enabled`.

Run these PowerShell checks:

```powershell
Get-Command codex -ErrorAction Stop
Get-Command py -ErrorAction Stop
codex mcp get wps_slide_mcp
codex mcp list
```

After reopening the chat, call `app info` and `pres list`, add one representative native object in the target deck, save, export one PNG, and verify that the save path exists, is non-empty, and can be listed/opened again. Mark `MCP_READY`/`SAVE_VERIFIED` only when these calls and file checks succeed. If `app info` points outside Kingsoft/WPS Office or the visible process is not `wpp.exe` from that same path, block drawing and report the actual paths.

## One writer connection and recovery

Only one agent/process may hold the WPS MCP write connection for a task. The visual-audit agent is read-only: it receives the exported PNG, source, overlay, diff, and inventory, and must not call WPS MCP, open/create/save a deck, or start another COM connection. Multiple `wps_slide_mcp.server` processes competing for one WPS instance can create untitled decks and errors such as `Item.Name`, `Open.Name`, or random COM failures.

If `app info`, `pres list`, `pres save`/export, or a later call returns `RPC 服务器不可用`, `transport closed`, `Item.Name`, `Open.Name`, an empty presentations list, a save timeout, or changes from success to failure:

1. Stop retries and the drawing batch. Preserve the current target PPTX, exported PNG, and last successful object batch; do not create a second target deck.
2. Record the error and time, then verify that only one WPS MCP server and the intended `wpp.exe` are active. Do not close unconfirmed user documents; close only an explicitly identified untitled probe deck belonging to this task.
3. If the current chat cannot recover, re-check the registration and actual Python path, repair/restart the service as needed, and reopen the Codex chat so the MCP tools reload. A skill cannot hot-load a repaired MCP, and an offline PPTX must not be presented as WPS-MCP output.
4. In the new chat, repeat `app info` → `pres list` → activate the same full path → representative read/write/save/export. Re-read `pres list` after the first save because WPS may rename a temporary deck to the filename; use the new returned `name`/`fullname` thereafter. Resume from the last successful object only after all four succeed; use `shape_organize count/list` to avoid duplicating completed objects.

If the auditor reports a visual difference, the main agent edits, saves, exports, and re-audits the same target deck. The auditor never edits the deck.

## Source and prerequisites

- Public project: [hinora/office-mcp](https://github.com/hinora/office-mcp). Its README documents WPS Slide MCP installation, and its [Releases](https://github.com/hinora/office-mcp/releases) page lists published assets. Verify the repository and current asset before downloading.
- Windows and WPS Presentation are required. Source installation also needs Python 3.10+ and the project's dependencies, including `mcp` and `pywin32`. This project's COM automation does not run on other operating systems.
- Check for an existing working WPS MCP before installing another copy. No WPS session in Codex Document Control only means that particular entry point has no session.

The executing agent should **run each step and inspect its result**, rather than merely reciting commands to the user. Start with `codex mcp get wps_slide_mcp`; use an existing registration if it passes a live handshake, and install only when needed. If an existing registration points to a stale path, inspect the user's current configuration before correcting that entry. Diagnose each failed command from its actual error.

## Recommended: source installation for Codex

Run in Windows PowerShell. `$wpsMcpDir` is a directory chosen on the current machine; never copy another user's absolute path. Without Git, use **Code → Download ZIP** on the repository page, extract it, set `$wpsMcpDir` to the extracted project directory, and skip `git clone`.

Without Git, these PowerShell commands can download and extract the source. Continue at “Create a virtual environment” below. Choose a fresh installation directory to avoid overwriting existing files:

```powershell
$wpsMcpParent = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'mcp-tools'
New-Item -ItemType Directory -Path $wpsMcpParent -Force | Out-Null
$wpsMcpArchive = Join-Path $wpsMcpParent 'office-mcp-main.zip'
Invoke-WebRequest 'https://github.com/hinora/office-mcp/archive/refs/heads/main.zip' -OutFile $wpsMcpArchive
Expand-Archive -LiteralPath $wpsMcpArchive -DestinationPath $wpsMcpParent
$wpsMcpDir = Join-Path $wpsMcpParent 'office-mcp-main'
```

With Git, first obtain the source in a **new directory**:

```powershell
$wpsMcpDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'office-mcp'
git clone https://github.com/hinora/office-mcp.git $wpsMcpDir
```

Create a virtual environment. After either the Git or ZIP route, `$wpsMcpDir` must point to the directory containing `pyproject.toml`:

```powershell
py -3 -m venv (Join-Path $wpsMcpDir '.venv')
$wpsMcpPython = Join-Path $wpsMcpDir '.venv\Scripts\python.exe'
& $wpsMcpPython -m pip install -e $wpsMcpDir
```

One tested public revision has JSON-style `true`/`false` tokens in a Python tool schema and fails to start with `NameError: name 'true' is not defined`. This skill includes a **narrow repair** for those exact tokens. Diagnose first; run `--apply` if the diagnostic prints `Found` or you see that startup error. It backs up the local `server.py`, and changes nothing if the tokens are absent. A subsequent read-only check should print `No known true/false typo found`:

```powershell
$skillDir = Join-Path $env:USERPROFILE '.codex\skills\wps-editable-figure-recreation'
$repair = Join-Path $skillDir 'scripts\repair_office_mcp.py'
$repairCheck = & $wpsMcpPython $repair --source-root $wpsMcpDir
$repairCheck
if ($repairCheck -match '^Found:') { & $wpsMcpPython $repair --source-root $wpsMcpDir --apply }
& $wpsMcpPython $repair --source-root $wpsMcpDir
```

Use the read-only probe to verify the MCP handshake and WPS connection. Verify drawing, saving and export in the task's target deck. Then register the server in Codex:

```powershell
$probe = Join-Path $skillDir 'scripts\probe_wps_mcp.py'
& $wpsMcpPython $probe --source-root $wpsMcpDir
codex mcp add wps_slide_mcp -- $wpsMcpPython -m wps_slide_mcp.server
codex mcp list
```

Run `codex mcp add` above only when `codex mcp get wps_slide_mcp` confirms that name is not registered. If it exists, inspect whether it points to the working server; back up the configuration before repairing that entry. The editable install puts the module into a dedicated virtual environment, so this route needs no manual `PYTHONPATH`. If `py -3` is unavailable, use the actual path to a local Python 3.10+ installation. `codex mcp add` configures Codex only; other clients need their own format as documented by the repository.

If the Codex CLI is not on PATH but the user's `~/.codex/config.toml` is editable, inspect existing settings and add the equivalent configuration below, replacing the sample path with the actual absolute path to that virtual environment's `python.exe`:

```toml
[mcp_servers.wps_slide_mcp]
command = 'C:\actual-install-directory\office-mcp\.venv\Scripts\python.exe'
args = ["-m", "wps_slide_mcp.server"]
```

## Optional: release executable

If the current Releases page contains a compatible `wps-slide-mcp.exe`, download and extract it following that release's instructions, then register its actual absolute path as a Codex stdio server:

```powershell
$wpsMcpExe = 'C:\actual-install-directory\wps-slide-mcp.exe'
codex mcp add wps_slide_mcp -- $wpsMcpExe
codex mcp list
```

Do not assume a particular asset or filename always exists; inspect the current release. Choose one installation and connection route.

## Verify and inspect capabilities

After source installation, use the **same virtual environment's Python** to run the probe shipped with this skill. This example assumes the default Codex skills directory; if the skill is elsewhere, derive `$skillDir` from the actual `SKILL.md` path. Run only the first command in an ordinary drawing task. The second is an isolated server test when there is no target deck; it briefly creates and closes a disposable presentation:

```powershell
$skillDir = Join-Path $env:USERPROFILE '.codex\skills\wps-editable-figure-recreation'
$probe = Join-Path $skillDir 'scripts\probe_wps_mcp.py'
& $wpsMcpPython $probe
& $wpsMcpPython $probe --draw
```

The first invocation must print `CONNECTED`, the actual tool list and `APP` information. Then draw one representative object in the target deck, save it and export a PNG; inspect the files and WPS view. If running the isolated test, the second command must print paths to the disposable PPTX and PNG and both must open. Some WPS COM interfaces expose the compatibility name `Microsoft PowerPoint` in app info; verify the **same MCP-bound COM object** jointly with its `Application.Path`, the corresponding `wpp.exe` process, the visible WPS window, and the opened presentation. A separate WPS process is not enough. Only a bound path under Kingsoft/WPS Office with the matching WPS process classifies the host as WPS; a Microsoft Office bound path or an unassociated path blocks the task. Then open a new Codex window or session and call WPS MCP `app` info or `pres` list again. `codex mcp list` reporting `enabled` proves registration only, not a working handshake, drawing, save or export. If the current window has not loaded the new tools, reopen it or use `ClientSession` over stdio as demonstrated in the probe script to continue with the verified service.

Resolve common failures from their error text: use the ZIP route above if Git is absent; locate Python 3.10+ if `py` is absent; `No module named wps_slide_mcp` usually means the configured Python differs from the virtual environment used for installation; if `win32com` or `pythoncom` is missing, install the project dependencies in that same environment; use the narrow diagnostic above for `NameError: name 'true' is not defined`; for COM startup errors, confirm WPS Presentation is installed and opens on Windows. If adding blank layout 12 fails at `CustomLayouts(12)`, the renderer tries layout 1 and removes the new slide's placeholders; the probe also tries layout 1. Rerun the probe after each fix rather than trusting `enabled`.

The public repository provides basic shape, text, presentation-management and export tools. The `draw_scene`, `refine_scene` and `finalize_scene` tools used in one local reconstruction are unpublished local extensions, so do not assume a public download contains them. Use the actual tool list: use extensions when present, otherwise compose native editable objects with the public base tools. Probe color channels, line direction and WPS-rendered appearance on representative objects because COM behavior can vary by version. Missing extensions do not mean the base connection failed.

If installation or live verification fails, report the failed step and required condition. Do not silently substitute an offline-only PPTX while claiming it was drawn through WPS MCP.


## Probe interpreter versus registered environment

A failed import in an arbitrary Python does not prove the registered MCP is missing. Its package may be visible only under the configured command/virtualenv or env.PYTHONPATH. Handshake with the exact current CODEX_HOME config command, args and env before reinstalling. probe_wps_mcp.py uses that registered environment when --source-root is omitted; an explicit source root retains priority. Read Chinese resources as UTF8.
