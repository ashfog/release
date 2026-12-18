# 跟着旁白写配乐

用已经剪好的旁白定时。先听一遍干声，在叙事转折处划段。相邻镜头延续同一种情绪可以让乐句自然跨过剪辑点。解释机制时给名词和数字留空间，关键证词前试一次撤掉配乐。片尾随最后一句和最后一个故事镜头自然收束。

## 准备音色库

`studio/music.py` 沿用《太阳神 522》里的管弦采样、钢琴主题和人声避让思路，根据新旁白的时长重新编排。每个题材和语言都有自己的乐句长度。若要听原片的特定演奏，请使用原片分轨。

在仓库根目录、已激活的 Python 环境中运行以下命令。Windows PowerShell 和 Linux 用法相同。

```sh
python -m pip install -r requirements.txt
python tools/fetch_instruments.py --out assets/orch
python tools/fetch_instruments.py --out assets/orch --verify-only
```

- `fetch_instruments.py` 从 [VSCO 2 Community Edition 的指定版本](https://github.com/sgossner/VSCO-2-CE/tree/440300901dfe9275fd84e0b7763af1f8443ae62e) 获取 82 个 CC0 录音，合计约 128 MB。来源及项目授权范围见 [素材说明](../NOTICE.md)。
- 下载器核对文件长度和 SHA-256。相同文件会复用，已有文件校验失败时会停止。先移走有问题的文件再重试。`--verify-only` 只读本地文件，可在拷贝到离线工作站后复查。
- 传入 `bank="assets/orch"` 使用真实录音乐器。`bank=None` 用合成振荡器快速试节奏，音色和空间感有差异。交付前用完整音色库重渲并试听。选择了音色库又缺少某组乐器时，渲染会报错。

## 按段安排配器

| `mood` | 合适的叙事位置 | 听感与剪辑 |
| --- | --- | --- |
| `mystery` | 从一个异常细节开场 | 低弦长音上出现下行钢琴主题，给观众时间看清画面 |
| `investigation` | 复盘时序、对照证据 | 拨弦和竖琴提供轻微脉动，允许跨镜头延续 |
| `explain` | 动态图示、因果链条 | 轻量配器，让旁白里的数字和术语容易听清 |
| `tension` | 时间压力真正增加 | 短弓、颤弓和低频打击加密，只在紧要处用 |
| `silence` | 留白、关键证词 | 音乐静音，旁白照常播放。若还需要无音效，选 `sfx="none"` |
| `memorial` | 讲到伤亡、人物和后果 | 稀疏钢琴与长弦，避免叠加冲击声 |
| `resolve` | 回答开头的问题 | 主题回归，最后一个和弦收束，结尾留出衰减时间 |

可选的 `sfx` 包括 `none`、`air`、`click`、`chime`、`radio`、`alarm`、`impact` 和 `swell`。大部分音效从段首起，`air` 铺满该段，`swell` 在段尾结束。要把指示灯的咔哒声对准亮起的一帧，可以在这帧切开时间段，前后保留相同 `mood`，后段用 `click`。无线电声和告警均为模拟，勿当作现场证据。模拟说明随发布资料交付，片尾不加说明卡。

## 接口与分轨

下面的 Python 片段使用已有的 24 kHz 单声道旁白 WAV。请把示例中的时间换成实际旁白落点。示例要求音频长度大于 12 秒。

```python
from pathlib import Path
import soundfile as sf

from studio.music import RATE, render

voice, rate = sf.read("build/narration.wav", dtype="float32")
assert rate == RATE and voice.ndim == 1 and len(voice) > 12 * RATE
cues = [
    dict(start=0, end=5, mood="mystery", sfx="air"),
    dict(start=5, end=8.5, mood="explain"),
    dict(start=8.5, end=11, mood="explain", sfx="click"),
    dict(start=11, end=12, mood="silence"),
    dict(start=12, end=len(voice) / RATE, mood="resolve"),
]
music, fx, mix = render(voice, cues, bank="assets/orch", seed=522)
for name, data in (("music", music), ("fx", fx), ("mix", mix)):
    sf.write(Path("build") / f"{name}.wav", data, RATE, subtype="PCM_24")
```

- 输入 `voice` 是已拼好停顿的单声道浮点数组，通常归一化到 −1 至 1。`start` 和 `end` 单位为秒，按采样点取整。各段从早到晚排列，起点包含、终点不包含，不能越界或重叠。未覆盖处只保留人声。
- 返回的音乐、音效和总混均为 24 kHz、`float32`、形状 `(采样点数, 2)`，与输入等长。相同输入、依赖版本和种子便于重现编排。默认种子 522，改变它会改变移调和演奏细节。
- 音乐轨已经按人声动态衰减。每 10 毫秒测一次人声强度，平滑控制乐器音量，并在说话时适度减弱音乐的 720–3650 Hz 频段。房间混响只加在音乐上。总混还会做柔性限幅，因此直接相加分轨与总混会有差异。

## 交付听检

用耳机听切点和尾音，用单声道小音箱复听首句、数字和最后一句。关闭画面，检查听众能否准确复述关键因果。若必须努力才能听清，优先减低或去掉对应的音乐和音效，再考虑提升人声。中英文分别复核相同叙事节点。

柔性限幅无法保证固定的综合响度或编码后的真峰值。可以对最终导出的每个文件再做一次测量。以下命令仅分析音频，读取日志末尾的 `I` 和 `Peak`，不改变成片。

```sh
ffmpeg -hide_banner -nostats -i build/final.mp4 -map 0:a:0 -af ebur128=peak=true -f null -
```
