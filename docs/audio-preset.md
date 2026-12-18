# 双语解说视频声音预设

以《太阳神航空 522 号航班》新版为听感参考。后续同类视频沿用两种旁白音色和混音方法。每期根据题材重写主题旋律，按新片的关键镜头安排配乐起落。

## 旁白

| 设置 | 普通话 | 美式英语 |
| --- | --- | --- |
| 模型 | Qwen3-TTS-12Hz-1.7B-CustomVoice | Kokoro-82M v1.0 ONNX |
| 音色 | `Uncle_Fu` | `0.72 × am_michael + 0.28 × am_fenrir`，合成前混合音色向量 |
| 语言 | `Chinese` | `en-us` |
| 初始设置 | temperature 0.67，top_k 25，top_p 0.94，repetition_penalty 1.05 | speed 1.0，sentence_pause 0.18 秒，clause_pause 0.05 秒 |
| 合成与交付 | 24 kHz 单声道原声，保留独立旁白 | 24 kHz 单声道原声，保留独立旁白 |

普通话参考提示词

> 用标准普通话讲述一部调查纪录片。声音沉稳清晰，语速中等，语调自然，像在给朋友讲一个真实的故事。克制、专注，句子之间自然停顿，不要播音腔。

按题材调整“调查纪录片”及情绪描述。姓名、术语、数字、时间和单位先试读，必要时改发音输入，屏幕字幕保留规范写法。中文、英文独立校对和计时。用实际录音定位镜头和图解，复听每处缩短的停顿，保留完整的字头和尾音。

## 配乐与混音

- 音色沿用 VSCO 2 Community Edition 录制的弦乐、立式钢琴、竖琴和打击乐采样。给每期写一段可辨认的短旋律，随剧情变换配器，在结尾呼应开场。
- 叙事段用长弓和钢琴，行动段再引入短弓和低频节拍。讲解图表时减少声部，改用轻拨弦。关键台词、警报或证据音出现前让配乐渐弱，必要时保留安静。按题材决定紧张程度。
- 旁白进入时平滑降低配乐，并适当减弱音乐中 720 至 3650 Hz 的频段。把环境声、提示音与配乐分轨，耳机和外放都要听得清关键词。
- 参考片的中文整体响度为 −15.6 LUFS，英文为 −15.8 LUFS，真峰值分别约为 −3.0 和 −2.5 dBTP。新片先匹配听感，再核对测量值。
- 成片使用 48 kHz 立体声 AAC，192 kbps。分语种保留完整混音、旁白、配乐、音效、文案和 SRT 字幕。

## 本项目的听感参考

[中文开场](https://github.com/ashfog/release/releases/download/v1.0.0/Helios522-zh-preview.mp4) · [英文开场](https://github.com/ashfog/release/releases/download/v1.0.0/Helios522-en-preview.mp4) · [双语分轨与字幕](https://github.com/ashfog/release/releases/download/v1.0.0/Helios522-stems.zip)
