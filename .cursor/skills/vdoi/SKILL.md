---
name: vdoi
description: Builds narrated slide-tutorial MP4 videos from slides.json and screenshots using the VDOI CLI or MCP tools. Use when the user wants to make, preview, rerender, or reuse a tutorial video workflow, Edge TTS narration, timeline subtitles, or vdoi_* tools.
---

# VDOI 教程片工作流

这是幻灯片教程片流水线。输入是文案和截图，输出是带旁白字幕的 MP4。不要直接重渲整片，先校验和预览。

## 固定顺序

1. 确认主题、截图和旁白要点
2. 新建或打开项目：`examples/` 或 `projects/`
3. 编写 `slides.json`，把截图放到 `assets/`
4. 校验项目
5. 生成或复用配音
6. 预览关键帧并检查画面
7. 预览通过后再渲染成片

## 调用方式

优先使用 MCP 工具：

- `vdoi_init_project`
- `vdoi_validate`
- `vdoi_list_voices`
- `vdoi_generate_audio`
- `vdoi_preview`
- `vdoi_render`
- `vdoi_status`

没有 MCP 时，在仓库根目录 `d:\Desktop\vdoi` 使用：

```powershell
python -m vdoi validate examples/sensitive-words-tutorial
python -m vdoi audio examples/sensitive-words-tutorial --reuse-audio
python -m vdoi preview examples/sensitive-words-tutorial
```

## 约束

- 项目路径只能放在 `examples/` 或 `projects/`
- 不要改引擎代码来做一部新片子
- `cues[].sub` 给字幕，`cues[].tts` 给朗读
- 完整渲染耗时长，除非用户明确要求成片，否则停在 preview
