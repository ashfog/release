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
| `key` | 可选。给每段一个两种语言共用的稳定标识，如 `pump-stops`。写进时间线后，可在配对审片时发现同章内两版段落次序不同。 |
| `caption` | 可选对象。用 `zh` 或 `en` 覆盖显示文本，例如把“五二二”显示为“522”。含义和顺序要和口播一致。 |
| `visual.kind` | `image` 接收 `file`。用 `cutaway` 指定第二角度，搭配 `switch` 比例或 `switch_seconds` 秒数，两者选一。前者是本条人声开始至结束的比例，取值在 0 和 1 之间。后者从本条处理后的人声起点计时。两种写法都要提供 `zh` 和 `en`。`brief` 用于复核页。 |
| `title` 图形 | `visual.kind` 为 `title` 时传双语 `visual.title`。可选 `visual.items`，用两种语言等长的数组放短副题。 |
| `steps` 与 `compare` | 同样传 `visual.title` 和 `visual.items`。流程图支持 2–4 步，对比图恰好两项。要精确对齐分步动作，可以拆成独立镜头或按讲解内容扩展 `studio/graphics.py`。 |
| `helios` | 案例专用，`code` 指定某一幅航空示意图。不同选题需要自己的图例和数据。 |
| `pause` 与 `speed` | 句后的静默默认为 0.34 秒，可设 0–10 秒。分语言语速默认为 1.0，可设 0.90–1.15。系统按处理完成后的实际音频长度重新计时。 |
| `mood` | `mystery`、`investigation`、`explain`、`tension`、`silence`、`memorial`、`resolve`。 |
| `sfx` | 可选 `none`、`air`、`click`、`chime`、`radio`、`alarm`、`impact`、`swell`。音效从配乐段落起点附近进入，精确同步需试听。 |

## 同一段的两种时间

画面从 `start` 开始，处理好的录音在 `voice_in` 进入。章首这两个时间可能不同。先按最终语音确定关键词，再从画面起点量接触声。

```json
{
  "text": {"zh": "液体还在流。突然，停了。", "en": "The flow suddenly stopped."},
  "visual": {
    "kind": "image",
    "file": "art/flowing.jpg",
    "cutaway": "art/stopped.jpg",
    "switch_seconds": {"zh": 1.55, "en": 0.88}
  },
  "pause": {"zh": 0.48, "en": 0.32},
  "mood": "silence"
}
```

示例中的 1.55 和 0.88 需换成本期实际秒数。切点必须落在处理后的人声内部，构建时按本条实际时长检查。若本段画面先于中文人声 0.85 秒进入，中文换镜在画面起点后 2.40 秒。若接触声恰好落在这一刻，音效的中文 `at` 应填 2.40。帧边界以实际导出为准。

可以单独调整以下字段。沿用一个共享值时，两种语言继续使用该值。按语言写时提供完整的两项。

| 字段 | 共享写法 | 分语言写法 | 单位与起点 |
| --- | --- | --- | --- |
| `pause` | `0.3` | `{"zh":0.48,"en":0.32}` | 每条录音结束后追加的秒数，章尾另有余量 |
| `sounds[].at` | `1.2` | `{"zh":2.40,"en":1.73}` | 自画面起点算起的秒数 |
| `visual.folder` | `"art/lift"` | `{"zh":"art/zh/lift","en":"art/en/lift"}` | 连续帧目录，可分别绘制标注、单位与动作 |
| `visual.frames` | `96` | `{"zh":96,"en":84}` | 连续帧数量，按每秒 24 帧读取 |

把动作从前一状态画到完成，再考虑追加多少静止时间。较长的配音会让短序列停在最后一帧，较短的配音可能截掉结果。换语种后复核接触瞬间和最后一个动作。仅用共享值的旧项目可以继续构建。

## 试剪和成片

[配置 TTS](voices.md) 与[乐器库](music.md)后再做正式版本。`check` 校验结构和镜头素材。`--preview` 只读取第一章。封面和平台文案可以在看完正片后制作。

```sh
python -m studio check projects/next-film --preview
python -m studio build projects/next-film --lang zh --preview
python -m studio timing build/next-film/preview --lang zh
python -m studio check projects/next-film --direction
python -m studio build projects/next-film --lang both --film-only
python -m studio review build/next-film/zh
python -m studio review build/next-film/en
python -m studio timing build/next-film --decode
```

- 模型默认放在 `models/`，乐器库默认放在 `assets/orch/`。可用 `--models` 和 `--bank` 改位置。`--draft` 使用临时合成配乐且不打包，仍需指定旁白来源。
- 有现成配音时添加 `--voices recordings`。读取 `recordings/zh/0000.wav`、`recordings/zh/0001.wav` 和相应的 `en/` 文件。24 kHz 单声道，按全片镜头顺序从零连续编号。跨章不归零。替换少数句子时可先复制已生成的 `clips/`，再以其父目录下的语言名作为输入。重排镜头后检查编号。
- `build/<id>/<语言>/` 包含 `film.mp4`、`timeline.json`、`chapters.json`、`subtitles.srt`、`narration.wav`、`music.wav`、`effects.wav` 和 `mix.wav`。最后一个文件是经过母线处理的混音。试剪版在项目编号后增加 `preview/`，临时音色版增加 `draft/`，同时使用时为 `draft/preview/`。重复构建会替换同目录同名文件。
- `review` 在成片目录生成独立的 `review.html`。插画在两个角度分别抽帧，动态图在前后半段各取一帧。检查主语、动作和字幕后，仍要回到视频听转场和速度。
- 单条音频内的字幕依据文字长度、断句和附近的安静点估时。每屏最多两行，常用上限是中文每行 19 字、英文 48 字符。密集数字、专名和长词需人工检查。较长动作拆开录音容易对准关键帧。

## 节奏复核

`review` 读取单个语种目录，回答“这句出现了什么”。`timing` 读取它的上一级目录，回答“何时出现、停留多久、另一种语言是否跟得上”。命令只生成本地 HTML，保留同目录的语种文件夹，播放器通过相对路径读取正片。

- `python -m studio timing build/next-film` 生成 `timing.html`。两版按段号切换，依赖相同的段数和章节归属。时间线提供 `key` 时还会检查对应标识。分段不同可以分别加 `--lang zh`、`--lang en` 生成 `timing-zh.html`、`timing-en.html`。相同编号不能证明两句语义相同。
- 每个语种使用当前版本生成的 `film.mp4`、`timeline.json` 和 UTF-8 的 `subtitles.srt`。检查音视频流存在、整片时长、章节起点和标题、人声与画面范围、字幕重叠及 SRT 文本和时间。可加 `--decode` 用 FFmpeg 完整解码音视频。历史时间线如缺少 `captions`，可用当前工具在另一个 `--out` 目录重建，保留原剪辑。
- 在页面选择章节，点击某段、字幕、换镜或自定义音效。事件回放保留约半秒前情。横条按本章最长段落缩放，青色为人声区间，灰色含章头、句后和尾声。段长中位数仅描述节奏。标出的“尾帧延续”由序列帧数估算，可能是有意安排。
- 程序不能判断画里有几个人、动作是否发生、专名是否读对。对照[剪辑复盘](editing.md)原速听看。修订后重新生成受影响的报告，确认读取的是最终交付版。

## 导出发布资料

确认画面、声音、字幕和章名后填写 [editorial.json](../examples/helios522/editorial.json)。将封面底图放到 `project.json` 指定的位置。`publish` 从正片读取章节、导出独立平台文案、排版四种封面并复制指定的 SRT。

```sh
python -m studio publish projects/next-film --lang zh --video build/next-film/zh/film.mp4 --subtitles build/next-film/zh/subtitles.srt --out build/next-film/publish/zh
python -m studio publish projects/next-film --lang en --video build/next-film/en/film.mp4 --subtitles build/next-film/en/subtitles.srt --out build/next-film/publish/en
```

对于外部剪辑软件导出的无章节视频，增加 `--chapters chapters.json`，格式为 `[{"start":0,"title":"开场"},{"start":45.2,"title":"回到现场"}]`，从 0 秒开始。导出前检查章名、语言和每一个时间点。已完成文案及底图时可直接用 `build`，完整构建在封装成功后自动调用 `publish`。再改文案时只运行 `publish` 即可。



## 新一期的导演工作表、动画和声音

`new` 同时建立 [direction.md](../templates/direction.md)、`sounds/` 和 `sounds.json`。参阅[七项导演改进](series.md)。这些字段兼容旧项目。

1. 每条 `shot.direction` 包含八项字符串，分别为 `view`、`people`、`action`、`props`、`placement`、`setting`、`movement`、`feeling`。用 `python -m studio check projects/next-film --direction --preview` 检查填写情况。可选的 `shot.label` 以 `zh` 和 `en` 提供右上角的日期、地点或时间。`review` 保留每个角度并覆盖各段字幕。勾选框用于临时核对，复核结果记入工作表。
2. 对于骨骼动画、刚体模型、机械或图解，可把画面导出为 `art/lift/00000.jpg`、`00001.jpg` 等 16:9 连续帧。设置 `visual` 为 `{"kind":"sequence","folder":"art/lift","frames":96,"ext":"jpg"}`。可用 jpg 或 png。每秒 24 张，镜头开始时从零编号，短序列定格尾帧，长序列截断。以 `timeline.json` 的 `start`、`voice_in`、`end` 为准设计动作，换语言后重新核对时长和落点。只读取图像，不自动执行外部代码。
3. 顶层 `theme` 允许编辑主旋律和节奏，例如 `{"notes":[62,69,65,64],"beats":[0.3,1.25,4.1,6.6]}`。输入四个 48–84 的 MIDI 音高和八拍中四个递增的位置。主和弦演奏该动机，其余和弦就近调整音高。种子仍用于整体移调与演奏细节。留空时保留既有配乐算法。
4. 每期的 `sounds.json` 是一个本地清单。按实际来源填 `field` 实地录音、`foley` 拟音、`synthesis` 合成或 `archive` 历史原声。每条都登记本期内的文件路径、来源、作者和授权，保留凭据。下列内容仅演示格式。

```json
{
  "lever": {
    "file": "sounds/lever.wav",
    "kind": "foley",
    "creator": "录制者姓名",
    "source": "原始录音名称或实际来源网址",
    "rights": "具体许可、使用范围和凭据位置"
  }
}
```

在对应 `shot` 内设置 `"sounds":[{"id":"lever","bus":"action","at":0.75,"gain_db":-15,"pan":0.2}]`。`at` 是距离该镜头起点的秒数，必须在本镜头内起音，可延续至章末。`gain_db` 调节原音增益，`pan` 从 −1 左到 1 右。支持单声道或立体声。带外部素材时分别生成 `ambience.wav` 环境、`action.wav` 动作、`transition.wav` 转场，三路连同原来的 `sfx` 进入 `effects.wav` 和总混。使用外部录音必须自行确认权利，程序只检查元数据与文件。跨语言落点不同可按各自剪辑调整事件。
