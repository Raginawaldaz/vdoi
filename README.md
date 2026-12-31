# VDOI

可复用的幻灯片教程片工作流。输入文案和截图，输出带旁白和字幕的 1080p MP4。

全部代码、示例和新项目都在本仓库内。Agent / Harness 可以通过 CLI 或 MCP 调用同一套引擎。

## 它怎么合成视频

1. 用 `slides.json` 描述每一页画面和旁白
2. Edge TTS 生成配音，并按词边界对齐字幕
3. `templates/presentation.html` 按时间轴画出每一帧
4. 无头浏览器逐帧截图，FFmpeg 编码并混入音轨

默认音色是 `zh-CN-XiaoxiaoNeural`（晓晓），语速 `+16%`。

## 安装

```powershell
cd d:\Desktop\vdoi
python -m pip install -e ".[dev]"
```

本机需要可用的 Edge 或 Chrome。找不到时会回退到 Playwright Chromium。

## 项目目录

```text
examples/sensitive-words-tutorial/   # 现成示例
projects/<name>/                     # 新片子
  project.json
  slides.json
  assets/
  audio/
  preview/
  output/
```

`slides.json` 支持 8 种页面：`cover`、`toc`、`chapter`、`glass_overview`、`key_numbers`、`split_image`、`zoom_focus`、`outro`。每条旁白使用 `cues[].sub`（字幕）和 `cues[].tts`（朗读稿）。

## CLI

在仓库根目录执行：

```powershell
python -m vdoi init projects/my-tutorial --title "我的教程" --output-name my-tutorial
python -m vdoi validate examples/sensitive-words-tutorial
python -m vdoi voices
python -m vdoi audio examples/sensitive-words-tutorial --reuse-audio
python -m vdoi preview examples/sensitive-words-tutorial
python -m vdoi render examples/sensitive-words-tutorial --workers 4
python -m vdoi status examples/sensitive-words-tutorial
```

推荐顺序：`init` → 写 `slides.json` 并放入截图 → `validate` → `audio` → `preview` → `render`。

完整重渲示例片大约 1.3 万帧，耗时较长。只检查画面时先跑 `preview`。

## MCP

本仓库提供 [`.cursor/mcp.json`](.cursor/mcp.json)。工具列表：

- `vdoi_init_project`
- `vdoi_validate`
- `vdoi_list_voices`
- `vdoi_generate_audio`
- `vdoi_preview`
- `vdoi_render`
- `vdoi_status`

项目路径必须位于 `examples/` 或 `projects/` 下。

### 反重力接入

本地 MCP 使用 stdio，工作目录固定为 `d:\Desktop\vdoi`：

```json
{
  "mcpServers": {
    "vdoi": {
      "command": "python",
      "args": ["-m", "vdoi.mcp_server"],
      "cwd": "d:\\Desktop\\vdoi"
    }
  }
}
```

Agent 工作流见 [`.cursor/skills/vdoi/SKILL.md`](.cursor/skills/vdoi/SKILL.md)。

## 测试

```powershell
python -m pytest
```
