# 一个选题的输入和输出

在仓库根目录运行命令。以下示例使用选题目录 `projects/next-film` 和项目编号 `next-film`。文件采用 UTF-8。建议先对照[四镜头短例](../examples/altitude)和[完整案例](../examples/helios522)。

## 从脚本到时间线

```sh
python -m studio new projects/next-film --topic "题材"
```

命令只新建目录，避免覆盖已有选题。完成 `research.md` 后填写 `project.json`。一级字段包括用于文件名的 `id`、双语片名 `name`、可选的配乐种子 `seed`、封面底图路径 `art.wide` 和 `art.portrait`，以及按顺序排列的 `chapters`。每章包含双语 `title` 和一个非空 `shots` 数组。插画路径相对于本期目录。

一条带切换的分镜可以这样写。

```json
{
  "text": {
    "zh": "从舷窗看过去，几名乘客戴着面罩。",
    "en": "Through the windows he could see a few passengers wearing masks."
  },
  "visual": {
    "kind": "image",
    "file": "art/cabin.jpg",
    "cutaway": "art/window.jpg",
    "switch": {"zh": 0.32, "en": 0.28},
    "brief": "先交代有人乘坐的客舱，再从窗外看清面罩罩在乘客口鼻上。"
  },
  "mood": "mystery",
  "sfx": "none",
  "pause": 0.4,
  "speed": {"zh": 1.03, "en": 1.0}
}
```

| 字段 | 约定 |
| --- | --- |
| `text` | `zh` 与 `en` 各一条口播。按想听到的发音写。一个镜头对应一个 WAV 文件。 |
| `caption` | 可选对象。用 `zh` 或 `en` 覆盖显示文本，例如把“五二二”显示为“522”。含义和顺序要和口播一致。 |
| `visual.kind` | `image` 接收 `file`。可选 `cutaway` 和 `switch` 指定第二角度及各语言的切换点。`switch` 是从这一条人声开始到结束的比例，取值在 0 和 1 之间。`brief` 用于复核页。 |
| `title` 图形 | `visual.kind` 为 `title` 时传双语 `visual.title`。可选 `visual.items`，用两种语言等长的数组放短副题。 |
| `steps` 与 `compare` | 同样传 `visual.title` 和 `visual.items`。流程图支持 2–4 步，对比图恰好两项。要精确对齐分步动作，可以拆成独立镜头或按讲解内容扩展 `studio/graphics.py`。 |
| `helios` | 案例专用，`code` 指定某一幅航空示意图。不同选题需要自己的图例和数据。 |
| `pause` 与 `speed` | 句后的静默默认为 0.34 秒，可设 0–10 秒。分语言语速默认为 1.0，可设 0.90–1.15。系统按处理完成后的实际音频长度重新计时。 |
| `mood` | `mystery`、`investigation`、`explain`、`tension`、`silence`、`memorial`、`resolve`。 |
| `sfx` | 可选 `none`、`air`、`click`、`chime`、`radio`、`alarm`、`impact`、`swell`。音效从配乐段落起点附近进入，精确同步需试听。 |

## 试剪和成片

[配置 TTS](voices.md) 与[乐器库](music.md)后再做正式版本。`check` 校验结构和镜头素材。`--preview` 只读取第一章。封面和平台文案可以在看完正片后制作。

```sh
python -m studio check projects/next-film --preview
python -m studio build projects/next-film --lang zh --preview
python -m studio check projects/next-film
python -m studio build projects/next-film --lang both --film-only
python -m studio review build/next-film/zh
python -m studio review build/next-film/en
```

- 模型默认放在 `models/`，乐器库默认放在 `assets/orch/`。可用 `--models` 和 `--bank` 改位置。`--draft` 使用临时合成配乐且不打包，仍需指定旁白来源。
- 有现成配音时添加 `--voices recordings`。读取 `recordings/zh/0000.wav`、`recordings/zh/0001.wav` 和相应的 `en/` 文件。24 kHz 单声道，按全片镜头顺序从零连续编号。跨章不归零。替换少数句子时可先复制已生成的 `clips/`，再以其父目录下的语言名作为输入。重排镜头后检查编号。
- `build/<id>/<语言>/` 包含 `film.mp4`、`timeline.json`、`chapters.json`、`subtitles.srt`、`narration.wav`、`music.wav`、`effects.wav` 和 `mix.wav`。最后一个文件是经过母线处理的混音。试剪版在项目编号后增加 `preview/`，临时音色版增加 `draft/`，同时使用时为 `draft/preview/`。重复构建会替换同目录同名文件。
- `review` 在成片目录生成独立的 `review.html`。插画在两个角度分别抽帧，动态图在前后半段各取一帧。检查主语、动作和字幕后，仍要回到视频听转场和速度。
- 单条音频内的字幕依据文字长度、断句和附近的安静点估时。每屏最多两行，常用上限是中文每行 19 字、英文 48 字符。密集数字、专名和长词需人工检查。较长动作拆开录音容易对准关键帧。

## 导出发布资料

确认画面、声音、字幕和章名后填写 [editorial.json](../examples/helios522/editorial.json)。将封面底图放到 `project.json` 指定的位置。`publish` 从正片读取章节、导出独立平台文案、排版四种封面并复制指定的 SRT。

```sh
python -m studio publish projects/next-film --lang zh --video build/next-film/zh/film.mp4 --subtitles build/next-film/zh/subtitles.srt --out build/next-film/publish/zh
python -m studio publish projects/next-film --lang en --video build/next-film/en/film.mp4 --subtitles build/next-film/en/subtitles.srt --out build/next-film/publish/en
```

对于外部剪辑软件导出的无章节视频，增加 `--chapters chapters.json`，格式为 `[{"start":0,"title":"开场"},{"start":45.2,"title":"回到现场"}]`，从 0 秒开始。导出前检查章名、语言和每一个时间点。已完成文案及底图时可直接用 `build`，完整构建在封装成功后自动调用 `publish`。再改文案时只运行 `publish` 即可。
