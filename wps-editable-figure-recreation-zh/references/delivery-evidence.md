# 最终交付的机器可验记录

`verify_delivery.py` 只检查证据与 PPTX 结构，不能证明视觉相似、真实 WPS 来源或审计代理身份。必须先实际运行只读独立视觉审计，保留调用记录。审计失败就继续修改，不能为通过脚本填写虚假的 PASS 或删除发现。

保存 `source-manifest.json`、最终 `figure.pptx`、WPS 导出 `preview.png`、独立 `audit-final.md` 与 `audit-evidence.json`。独立报告含以下三行（值来自真实调用；不使用占位符）：

```text
Auditor-ID: <真实独立代理名>
Execution-ID: <真实审计执行记录标识>
Verdict: PASS
```

只有逐项实测没有未解决 P0/P1 时才写 PASS；FAIL、pending、待复核都不能交付为通过。报告需要原图/预览的组件边界、颜色、线宽与纹理证据，并核对可编辑性。最后一次修改必须重新保存、导出和审计；新导出后重新计算全部哈希。不要在审计时继续修改同一个被审计的文件，可提供不可变审计快照。

`audit-evidence.json` 模板如下；相对路径相对该 JSON 文件，所有 SHA-256 都从实际文件计算。`task_id` 必须与 `prepare_reference.py` 生成的清单一致。`key` 使用 `页码:OOXML形状id`，不是对象名称，读取 `ppt/slides/slide1.xml` 的 `p:cNvPr/@id` 或用脚本 `inspect_pptx()` 找到。字段名和布尔值按模板保持。

```json
{
  "schema_version": 1,
  "task_id": "<source-manifest.json中的task_id>",
  "source_manifest": "source-manifest.json",
  "artifacts": {
    "source": {"path": "<原始源文件绝对路径>", "sha256": "<源文件哈希>"},
    "png": {"path": "preview.png", "sha256": "<最终导出哈希>"},
    "pptx": {"path": "figure.pptx", "sha256": "<最终PPTX哈希>"},
    "audit": {"path": "audit-final.md", "sha256": "<独立报告哈希>"}
  },
  "auditor": {
    "agent_id": "<真实独立代理名>",
    "main_agent_id": "<制作代理名>",
    "role": "independent",
    "execution_id": "<真实审计执行记录标识>",
    "report_sha256": "<独立报告哈希>"
  },
  "verdict": "PASS",
  "unresolved": {"P0": 0, "P1": 0},
  "findings": [],
  "visual_audit": {"completed": true, "reference_compared": true, "whole_slide_checked": true, "quantitative_gates_passed": true},
  "wps": {"save_verified": true, "export_verified": true},
  "editability": {"checked": true, "objects": [{"key": "1:2", "result": "PASS"}, {"key": "1:3", "result": "PASS"}]},
  "assets": []
}
```

`editability.objects` 对原图实际存在的每类原生对象至少抽查一个；普通科研图包含可见原生文本与原生形状/线，缺失类别按下文记录N/A及独立审计原因。只读审计核查包结构，制作代理另外在 WPS 中实际选中或读取代表对象；若不具备独立代理能力，可以交付带自审说明的未认证草稿，不能把它计为空白测试通过，也不能伪造独立身份。

有局部图标/纹理位图时，每个 `p:pic` 必须在 `assets` 精确登记一项，例如：

```json
{"key":"1:40","purpose":"complex_icon","semantic_replacement":false,"must_remain_editable":false,"media_sha256":"<内嵌媒体SHA256>","source_sha256":"<原始源图SHA256>","source_crop":[100,60,160,120],"non_editable_detail":"此复杂图标的内部纹理为局部位图；标题、标签与连接线仍是可见原生对象"}
```

`purpose` 支持 `complex_icon`、`decorative_icon`、`texture`；`semantic_replacement:false` 表示未用图片替代应可编辑的文字、公式和主要结构。脚本按层序拒绝上层图片覆盖原生文字、隐藏/同色文字、整页图片或大面积图片拼图；下层图像上方的可见原生文字是合法叠放。上层图片的透明留白检查仍偏保守，可裁紧留白，不能取消真实检查或移动原图要求的位置。

```powershell
python -X utf8 <skill>/scripts/verify_delivery.py --png <preview.png> --pptx <figure.pptx> --audit <audit-final.md> --evidence <audit-evidence.json>
```

通过脚本后仍须以独立视觉报告为准。`findings` 中已解决问题可写 `{"component_id":"label","severity":"P1","status":"resolved"}`，未解决的 P0/P1 绝不能改成 resolved。技能测试需额外保存技能完整快照、原图哈希、简单提示词、空白上下文方式与调用记录；旧结果或主对话接管修好的图不能算空白测试成功。


## 原图类别缺失与合法叠放

只有原图实际存在的类别才需要存在并抽查。原图无文字时，保持全原生几何并写 editability.not_applicable: ["text"]，独立报告另写一行 Not-Applicable-text: <实际原因>；仅文字而无独立形状时相应用 ["shape"] 和 Not-Applicable-shape。不能因脚本要求在图中添加原图没有的对象。当前实际存在的类别不能登记N/A。

允许下层已登记复杂图标/纹理上方有可见原生文字；脚本按绘制层序区分。上层图片覆盖文字仍被拒绝，即使有隐藏原生文字也不算可编辑。上层透明留白的边界框保守误报时可裁紧透明边缘；不能为绕过检查移动原图要求的位置。


## 发布前离线回归

可运行 python -X utf8 -m unittest discover -s <skill>/tests。测试只用临时合成fixture，并禁止辅助脚本启动服务；它们验证验收结构和单连接CLI边界，不代表真实WPS视觉复刻已通过。需要Pillow、python-pptx及现有MCP脚本依赖。
