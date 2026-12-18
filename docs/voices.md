# 中英文旁白

每种语言单独写口播稿、合成、试听。以每条实际 WAV 的长度排画面、字幕、音乐和章节。中文读完一句需要四秒，英文同一句可能需要六秒，两条时间线应当独立。

| 语言 | 样片方案 | 运行条件 | 模型文件 |
| --- | --- | --- | --- |
| 中文 | [Qwen3-TTS 12Hz 1.7B CustomVoice](https://modelscope.cn/models/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice) 的 `Uncle_Fu` | NVIDIA CUDA 显卡，原生支持 BF16 | 约 4.52 GB，12 个文件 |
| 英文 | [Kokoro-82M v1.0 ONNX](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX) 的美式男声混合 | CPU | 约 327 MB，3 个文件 |

仓库只分发生成器和参数。模型权重、音色文件及第三方依赖按各自项目条款使用。下载时只访问资源地址，合成阶段在本机离线运行。没有合适的 CUDA 显卡时，可先单独做英文，或在支持 BF16 的电脑合成中文再带回 WAV。不要悄悄替换声音。

## 配置独立的语音环境

以下命令从仓库根目录执行。建议使用 64 位 Python 3.12。主渲染环境和语音环境可以分开，工作进程用 `STUDIO_SPEECH_PYTHON` 指定的 Python，变量未设置时会使用当前解释器。每次新开终端都需要重新设置变量。Windows 实测用的是 PyTorch 2.8.0 的 CUDA 12.8 构建，Linux 命令采用相同依赖版本。

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv-voice
$env:STUDIO_SPEECH_PYTHON = (Resolve-Path .venv-voice\Scripts\python.exe).Path
& $env:STUDIO_SPEECH_PYTHON -m pip install --upgrade pip
& $env:STUDIO_SPEECH_PYTHON -m pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128
& $env:STUDIO_SPEECH_PYTHON -m pip install -r requirements-voices.txt
& $env:STUDIO_SPEECH_PYTHON -m pip check
& $env:STUDIO_SPEECH_PYTHON -c "import torch; print(torch.cuda.is_available() and torch.cuda.is_bf16_supported(including_emulation=False))"
```

**Linux Bash**

```bash
python3.12 -m venv .venv-voice
export STUDIO_SPEECH_PYTHON="$PWD/.venv-voice/bin/python"
"$STUDIO_SPEECH_PYTHON" -m pip install --upgrade pip
"$STUDIO_SPEECH_PYTHON" -m pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128
"$STUDIO_SPEECH_PYTHON" -m pip install -r requirements-voices.txt
"$STUDIO_SPEECH_PYTHON" -m pip check
"$STUDIO_SPEECH_PYTHON" -c "import torch; print(torch.cuda.is_available() and torch.cuda.is_bf16_supported(including_emulation=False))"
```

- 两种语言都用时按上面安装。中文的最后一条 GPU 检查应输出 `True`。
- 只用英文时跳过 torch、torchaudio 和最后的 GPU 检查，改用 `requirements-voices-en.txt`。
- 只用中文时保留 CUDA 安装，改用 `requirements-voices-zh.txt`。

## 下载和核验

下文 `python` 代表能运行仓库主程序的 Python。下载工具仅使用标准库，`--lang` 支持 `zh`、`en` 和 `both`。两条命令的 `--models` 应指向同一个模型根目录。

```sh
python tools/fetch_voices.py --lang both --models models
python tools/fetch_voices.py --lang both --models models --verify-only
```

工具逐个核对字节数和 SHA-256，通过后才写成正式文件。`--verify-only` 完全离线。遇到临时网络中断时，本次进程最多尝试三次，支持断点的服务器可从中断处继续。退出后重跑会复用已校验的完整文件。若文件损坏，先移走报错的文件再重试。上游分支内容发生变化时也会校验失败，请找回相同版本的文件，切勿直接跳过校验。离线机器可复制整个已核验的目录，包括 `qwen/speech_tokenizer/`、`kokoro.onnx` 和 `voices/`。

## 独立试听

在仓库根目录用已设置好环境变量的终端运行。可只执行已安装语言的那一行。代码只生成干声。

```sh
python -c "from studio.speech import synthesize; synthesize(['管制员继续呼叫，却始终没有听到回答。'], 'zh', 'build/listen/zh', 'models')"
python -c "from studio.speech import synthesize; synthesize(['Air traffic controllers kept calling. No one answered.'], 'en', 'build/listen/en', 'models')"
```

`synthesize(texts, lang, directory, models)` 接受非空字符串列表，每种语言每次调用只加载一次模型。输出从 `0000.wav` 起连续编号，单声道、24 kHz、24 位 PCM。每批先写入临时目录，检查整批格式后逐个替换同名文件。建议每条片子、每种语言各用独立目录。缩短稿件后按新脚本的条数读取，旧目录里多出的文件不会自动删除。

## 导演提示与发音

- **中文**采用标准普通话。默认提示词为“用标准普通话讲述一部调查纪录片。声音沉稳清晰，语速中等，语调自然，像在给朋友讲一个真实的故事。克制、专注，句子之间自然停顿，不要播音腔。”复现航空题材时，把首句换为“用标准普通话讲述一部航空调查纪录片。”其余保留，通过环境变量 `STUDIO_ZH_DIRECTION` 传入完整提示词。逐句固定种子 522，`temperature=0.67`、`top_k=25`、`top_p=0.94`、`repetition_penalty=1.05`，整句生成。不同显卡或驱动下请再次试听。
- **英文**将 `am_michael` 与 `am_fenrir` 的音色向量按 72% 和 28% 加权后一次合成。`en-us`、语速 1.0，句间停顿 0.18 秒，分句停顿 0.05 秒。已有 Helios 和 Larnaca 的音素纠正。新题材另建专名读音清单，按实际听感校正。
- **写稿**把航班号、年份、单位写成希望读出的形式。口播可以是“五二二”或“five twenty-two”，字幕仍显示“522”。多音字先试听，再只改口播稿。不要把谐音字带到字幕、封面或简介中。
- **复核**先试听开头、数字密集处和结尾，再批量合成。逐句核对数字、主语、否定词、停顿、漏词和尾音。中文每句上限 305 个新 token，达到 24 秒会报错并给出从零开始的句子编号。请在意思完整处拆句重做。替换某句后重新计算后续镜头和音乐落点。

## Qwen 兼容细节

`studio/speech.py` 在子进程设置 `HF_HUB_OFFLINE=1` 和 `TRANSFORMERS_OFFLINE=1`，为每批设置独立缓存。采用 `faster-qwen3-tts`、`qwen-tts-hf` 和 Transformers 的固定组合。模型加载期间临时关闭 `use_kernels`，主模型和语音分词器都只读本地文件。分词器单独传入 CUDA、BF16 参数，滤掉父模型转发的 `_from_auto` 等内部参数。加载结束后自动恢复原方法。无需编辑第三方安装目录。

使用 PyTorch SDPA，`max_seq_len=540`。首次生成要预热并捕获 CUDA 图。实测环境即使提示缺少 `flash-attn` 和 SoX 命令行程序也完成了短句合成。先检查进程退出码和 WAV，再判断是否需要安装系统级 SoX。缺失 `speech_tokenizer` 文件时先按上文执行离线核验。CUDA 显存不足时避免同时载入其他大模型，等语音进程退出后再开始下一批。

## 旁白后期与镜头语速

合成生成的干声保留原样。排时间线时，`studio.dialogue.prepare(x, lang, speed=1.0)` 逐条处理 24 kHz 单声道波形。每条至少 0.2 秒，不能是静音。中文用 66 Hz 高通，英文用 69 Hz 高通，减轻低频隆隆声。中文还会轻压句间微弱的吸气声。两种语言都做平滑动态压缩、音量平衡、柔性限幅和首尾短淡化。处理过程保留原有停顿，无需逐字时间戳。

每个镜头可选填 `speed`，按语言设置播放速度。下面是同一镜头的局部配置。

```json
{
  "speed": {"zh": 1.04, "en": 0.98}
}
```

中文加快约 4%，英文放慢约 2%。允许范围为 0.90 至 1.15，缺省为 1.0。保持 1.0 时长度不变，变速时调用系统路径中的 FFmpeg `atempo`，尽量维持原音高。调速后用实际输出采样点数重新计算镜头、字幕和章节时间。先听整句的重音和呼吸，再微调个别镜头。若口播已经过快，建议先删去冗词或拆句。
