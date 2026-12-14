# WPS 可编辑图片复刻技能

本技能指导 Codex 通过实际运行的 WPS 幻灯片 MCP，把参考图片绘制为可编辑 PPTX。首次完整导出和最后一次修改后的 WPS 导出均需视觉审计；交付包含与最终预览绑定的 `audit-final.md`。

- [具体实施手册](references/implementation.md)：从取尺寸、取色、组件 JSON、原生绘制，到修改已有 PPTX、叠图审计和交付验收，附可运行命令与示例。
- [MCP 获取与配置](references/mcp-setup.md)：公开来源、安装、Codex 登记、实时探针和已观察到的启动错误修复。
- [技能入口](SKILL.md)：制作方式、质量标准、默认独立审计与按领域复盘规则。

安装时把本目录完整复制到 Codex 的 skills 目录，保留 `SKILL.md`、`references/`、`examples/` 和 `scripts/`。本技能不内置 WPS MCP 服务；安装和连接按上述配置指南执行。
