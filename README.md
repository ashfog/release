# Release · 双语动画纪录片工作室

[English](README.en.md) · [给 AI 的制作指令](AGENTS.md) · [下载成片和分轨](https://github.com/ashfog/release/releases/tag/v1.0.0) · [发布包](examples/helios522/publish)

**新选题入口**　[三期镜头复盘](docs/motion.md) · [第二期剪辑复盘](docs/editing.md) · [十二个制作模块](docs/series.md) · [导演工作表](templates/direction.md) · [固定声音预设](docs/audio-preset.md)

先设计开场五秒、人物动作和逐句证据。新项目可以填写八项分镜、指定每期旋律和节奏、导入逐帧动作、混合三组独立音效，并从导出视频为每条字幕抽帧。通用动画每秒实际绘制 24 帧。旧案例保留原时间线。

**先听旁白，再决定观众应该看到什么。** 这个项目把一部中英文动画纪录片的口播稿、插画、动态讲解、配乐和出版资料放在同一套制作流程里。脚本可读，时间线可查，AI 和剪辑师可以接着做下一期。

[![太阳神 522，机长座位空着](examples/helios522/publish/zh/covers/wide.jpg)](https://github.com/ashfog/release/releases/tag/v1.0.0)

## 看一段成片

| 版本 | 开场 | 完整版 | 配音 | 章节和文案 |
| --- | --- | --- | --- | --- |
| 普通话 | [约 66 秒](https://github.com/ashfog/release/releases/download/v1.0.0/Helios522-zh-preview.mp4) | [15:41](https://github.com/ashfog/release/releases/download/v1.0.0/Helios522-zh.mp4) | Qwen3-TTS · Uncle_Fu | [中文发布包](examples/helios522/publish/zh) |
| English | [61 s](https://github.com/ashfog/release/releases/download/v1.0.0/Helios522-en-preview.mp4) | [14:52](https://github.com/ashfog/release/releases/download/v1.0.0/Helios522-en.mp4) | Kokoro · 72% Michael + 28% Fenrir | [English kit](examples/helios522/publish/en) |

[声音分轨、旁白稿及字幕](https://github.com/ashfog/release/releases/download/v1.0.0/Helios522-stems.zip) · [八张封面与双语平台素材](https://github.com/ashfog/release/releases/download/v1.0.0/Helios522-publish.zip) · [SHA-256](https://github.com/ashfog/release/releases/download/v1.0.0/SHA256SUMS.txt)

### 三个剪辑决定

| 观众听到什么 | 观众看到什么 |
| --- | --- |
| 从舷窗能看到几名乘客，戴着面罩。 | ![舷窗里的三名乘客](docs/frames/cabin.jpg) |
| 客机转弯，改平，又转弯。 | ![航迹沿等待航线移动](docs/frames/hold.jpg) |
| 最后一句纪念词落下，音乐渐弱。 | ![日落跑道，只有日期与纪念文字](docs/frames/ending.jpg) |

两个版本各有 12 章。第九章在普通话版从 10:19 开始，在英文版从 09:45 开始。音频、镜头、字幕和章节按各自时间线导出。片尾停在故事里，资料来源、模拟重现和合成旁白说明随发布包交付。

## 第一次运行

推荐 64 位 Python 3.12，系统路径中需要 `ffmpeg`、`ffprobe`，以及 FFmpeg 的 libx264 和 libass 支持。使用微软雅黑或 Noto Sans CJK SC 等中文字体。Linux 可安装 `fonts-noto-cjk` 和 `fonts-dejavu-core`。在仓库根目录的独立 Python 环境中运行以下命令。

```sh
python -m pip install -r requirements.txt
python -m studio doctor
python -m studio replay --lang zh
```

打开 `build/helios-opening-zh.mp4`。把 `zh` 换成 `en` 可生成英文开场。两段开场混音已经随仓库提供，安装完基本依赖后可离线复现，不需要显卡、模型或 API 密钥。完整 12 章的复现见[案例说明](docs/helios.md)。

### 试剪一个新版本

[两种高度](examples/altitude/project.json)用四段口播演示插画、流程、标题和对比。逐句录音已备好。先用临时合成音色走完整条剪辑流程。

```sh
python -m studio build examples/altitude --voices examples/altitude/speech --draft
python -m studio review build/altitude/draft/zh
python -m studio timing build/altitude/draft --decode
```

查看 `build/altitude/draft/zh/film.mp4` 和同目录的 `review.html`，对照文字和真实导出帧。正式配乐请按[配乐指南](docs/music.md)下载采样，去掉 `--draft` 后再运行。正式构建还会在 `build/altitude/publish/` 生成两套平台资料。

打开 `build/altitude/draft/timing.html` 比较同一段的两个语言版本。横条标出旁白、前后留白，点击字幕或动作声可回到那个瞬间。第二期的经验是先让人看清变化，再决定何时切走。开场用短句推进，遇到要读懂的剖面和需要停留的表情，可以把时间留出来。[查看时间字段和审片方法](docs/project.md#节奏复核)。

## 下一期怎么开始

可以把下面这段直接交给能读写文件、执行命令和制作图像的 AI。替换方括号里的选题即可。

> 从 AGENTS.md 开始，按系列画风与声音预设制作《[题材]》。查证事实，先做中文开场样片。沿着人物的选择讲故事，观众需要解释时再切图。按 docs/motion.md 试演最容易看错的变化。中英文按各自录音剪，逐句确认动作、数量、否定词和先后关系。让最后一个故事镜头和音乐自然收住。按最终成片制作 YouTube、X、抖音、哔哩哔哩和通用发布包。交付本地文件和核验结果，不登录社交平台。

```sh
python -m studio new projects/next-film --topic "下一个题材"
```

`new` 建立双语脚本、资料表、插画目录和文案模板。编导或 AI 负责研究、写作、配图和审片。工具负责合成、测时、编曲、剪辑、画面与字幕合成、章节封装和封面排版。跨模型复现依靠可检查的样例与参数，效果仍取决于选题、素材、字体、听审和图像生成能力。

| 要做的事 | 从这里开始 |
| --- | --- |
| 编导、分镜、图像提示、验收 | [AI 工作约定](AGENTS.md) · [制作手册](docs/production.md) |
| 了解输入字段、命令、目录和导出 | [项目格式](docs/project.md) · [完整双语脚本](examples/helios522/project.json) |
| 设置中文 GPU、英文 CPU 语音 | [语音安装与试听](docs/voices.md) |
| 设置采样、分段编曲、人声避让 | [音乐与混音](docs/music.md) |
| 修改专用讲解图、复现锁定版 | [太阳神 522 案例](docs/helios.md) |
| 准备平台标题、文案、标签与封面 | [发布手册](docs/publishing.md) · [双语编辑稿](examples/helios522/editorial.json) |

## 验证和授权

```sh
python -m studio check examples/helios522
python -m unittest discover -s tests -v
```

代码与文档按 [MIT](LICENSE) 开源。案例媒体、配音模型、采样库和第三方资料的使用范围见 [NOTICE](NOTICE.md)。新选题默认留在本机的 `projects/` 和 `build/`。发布工具只写文件。
