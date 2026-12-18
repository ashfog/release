# 复现《太阳神航空 522 号航班》

这个案例保存了两套独立剪辑。可以先在本机渲染第一章，核对旁白、插画、动态讲解和音乐，再复现全片。只需 Python、Pillow、NumPy、字体以及带 `libx264` 和 `ass` 滤镜的 FFmpeg，确保 `ffmpeg` 和 `ffprobe` 可从终端运行。案例使用已经混好的声音，CPU 即可完成渲染。

## 从第一章开始

在仓库根目录、已安装项目依赖的环境里执行以下命令。两个开场混音已随案例提供。

```sh
python -c "from pathlib import Path; from studio.helios import rebuild; p=Path('examples/helios522'); rebuild(p,'zh',p/'preview/zh.m4a',Path('build/opening-zh.mp4'),preview=True)"
python -c "from pathlib import Path; from studio.helios import rebuild; p=Path('examples/helios522'); rebuild(p,'en',p/'preview/en.m4a',Path('build/opening-en.mp4'),preview=True)"
```

| 核对点 | 中文 | English | 画面要回答的问题 |
| --- | --- | --- | --- |
| 机长座位 | 00:26 | 00:24 | 能否同时辨认出副驾驶和旁边的空座？ |
| 舷窗 | 00:34 | 00:31 | 窗内是否清楚显示了戴着面罩的乘客？ |
| 盘旋 | 00:40 | 00:38 | 飞机沿等待航线飞行，轨迹是否清楚？ |
| 来人落座 | 00:53 | 00:50 | 是否等到旁白提及落座才切换镜头？ |

中文第一章长 65.708 秒，英文长 60.833 秒。图中若出现方框，请安装简体中文字体或把环境变量 `STUDIO_CJK_FONT` 设为字体文件的完整路径。英文字体可用 `STUDIO_LATIN_FONT` 指定。字体和编码器版本会影响字形、换行宽度和文件大小。

## 复现十二章

从 [版本发布页](https://github.com/ashfog/release/releases) 获取 `Helios522-stems.zip`，将压缩包里的两个语言目录解压到 `build/stems/`。传入每种语言的完整混音 `01_Full-mix.m4a`。如果已经有对应语言的完整成片，也可直接用该 MP4 作为音频输入，程序只取第一条音轨。

```sh
python -c "from pathlib import Path; from studio.helios import rebuild; rebuild(Path('examples/helios522'),'zh',Path('build/stems/ZH_普通话/01_Full-mix.m4a'),Path('build/helios-zh.mp4'))"
python -c "from pathlib import Path; from studio.helios import rebuild; rebuild(Path('examples/helios522'),'en',Path('build/stems/EN_English/01_Full-mix.m4a'),Path('build/helios-en.mp4'))"
```

程序先比对声音与时间线，差异超过 0.1 秒时会报告实际和预期时长。逐章生成 1920 × 1080、24 fps 的 H.264 视频，核对帧数，再写入音轨和章节信息。AAC 混音直接封装。成片验证可运行以下命令。

```sh
ffprobe -v error -show_entries stream=codec_name,duration,nb_frames:chapter=start_time,end_time:chapter_tags=title -of compact build/helios-zh.mp4
```

| 版本 | 视频帧数 | 音画长度 | 章节数 |
| --- | ---: | ---: | ---: |
| 中文 | 22,576 | 940.667 秒 | 12 |
| English | 21,404 | 891.833 秒 | 12 |

末镜从两侧带有角标的画面切到夕阳下的跑道。此时角标消失，日期和纪念文字淡入，旁白字幕跟随最后一句收束。最后让跑道淡出。资料、模拟重现及配音说明保存在[发布包](publishing.md)中。新题材沿用自然收尾的原则，纪念文字只属于这期故事。

## 这套剪辑怎样跟着声音走

- [时间线](../examples/helios522/timing)中的每个 `.tim` 都是 UTF-8 JSON。章节编号从 0 开始，`shots` 与 `subs` 各自记录起点、终点、内容，单位为章内秒数。两种语言共用插画，各用自己的剪点。
- [剪辑代码](../studio/helios.py)通过 `FIRST_ANGLES`、`CUTAWAYS` 与 `_cue_time` 选择角度和切换时刻。第一章的镜头标识 `04` 先放 `frame25.jpg`，再按“从舷窗”这句的开始时间切到 `frame26.jpg`。这样能先交代客舱，再让观众看到乘客。素材目录有意跳过 `frame04.jpg`。
- [动态讲解](../studio/helios_diagrams.py)包含 41 个案例镜头。调用 `diagram("hold", "zh", 2.0, 0.25)` 会返回一张 1280 × 720 的 Pillow 图像。第三个参数是镜头内秒数，第四个参数是 0 到 1 的进度。讲解按每秒 8 帧绘制，字幕、转场与最终输出按每秒 24 帧处理。
- 换主题、改稿或重录旁白时，参考[案例分镜](../examples/helios522/project.json)重新组织镜头，在[新配音](voices.md)完成后生成新的时间线。复现函数只读本案例的固定时间线，无法自动对齐重新录制的声音。
