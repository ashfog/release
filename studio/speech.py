"""Bilingual offline narration. Importing this module needs only Python."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave


SAMPLE_RATE = 24_000
ZH_DIRECTION = (
    "用标准普通话讲述一部调查纪录片。声音沉稳清晰，语速中等，语调自然，"
    "像在给朋友讲一个真实的故事。克制、专注，句子之间自然停顿，不要播音腔。"
)
VOICE_WEIGHTS = {"am_michael": 0.72, "am_fenrir": 0.28}


def _required(lang: str) -> list[str]:
    if lang == "en":
        return ["kokoro.onnx", *(f"voices/{name}.bin" for name in VOICE_WEIGHTS)]
    if lang == "zh":
        return [
            "qwen/config.json", "qwen/model.safetensors", "qwen/vocab.json",
            "qwen/generation_config.json", "qwen/merges.txt", "qwen/tokenizer_config.json",
            "qwen/preprocessor_config.json", "qwen/speech_tokenizer/config.json",
            "qwen/speech_tokenizer/model.safetensors", "qwen/speech_tokenizer/preprocessor_config.json",
        ]
    raise ValueError("lang must be 'zh' or 'en'")


def _validate_clip(path: Path) -> None:
    with wave.open(str(path), "rb") as wav:
        if (wav.getnchannels() != 1 or wav.getframerate() != SAMPLE_RATE
                or wav.getsampwidth() != 3 or wav.getnframes() == 0):
            raise ValueError(f"{path.name}: expected a nonempty 24 kHz mono PCM_24 WAV")


def synthesize(texts: list[str], lang: str, directory: Path, models: Path) -> None:
    """Generate one numbered WAV per spoken cue. No network or model downloads.

    Supply a dedicated directory per language. Callers should get the actual
    durations from these WAV files when calculating shot and subtitle times.
    """
    required = _required(lang)
    if not isinstance(texts, list) or not texts:
        raise ValueError("supply a nonempty list of narration cues")
    for index, text in enumerate(texts):
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"empty narration cue {index:04d}")

    models = Path(models).resolve()
    missing = [name for name in required if not (models / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"Missing {', '.join(missing)} in {models}. "
            f'Run python tools/fetch_voices.py --lang {lang} --models "{models}"'
        )
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    # A short-lived worker contains CUDA state, the compatibility shim and the
    # model's process-wide environment flags. Load the model once per batch.
    with TemporaryDirectory(prefix=".speech-", dir=directory) as tmp:
        stage = Path(tmp)
        env = dict(
            os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
            HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_PROGRESS_BARS="1",
            HF_HOME=str(stage / "cache"), NUMBA_CACHE_DIR=str(stage / "numba"),
            OMP_NUM_THREADS="4", MKL_NUM_THREADS="4",
        )
        executable = os.environ.get("STUDIO_SPEECH_PYTHON") or sys.executable
        command = [executable, "-B", "-X", "utf8", str(Path(__file__).resolve()),
                   lang, str(stage), str(models)]
        try:
            subprocess.run(command, input=json.dumps(texts, ensure_ascii=False).encode("utf-8"),
                           env=env, check=True)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"{lang} narration failed. Check the worker error and docs/voices.md") from exc
        paths = [stage / f"{index:04d}.wav" for index in range(len(texts))]
        for path in paths:
            _validate_clip(path)
        for path in paths:
            path.replace(directory / path.name)


def _english(texts: list[str], models: Path, stage: Path):
    import numpy as np
    import onnxruntime as rt
    from kokoro_onnx import Kokoro

    voices = {}
    for name in VOICE_WEIGHTS:
        vector = np.fromfile(models / "voices" / f"{name}.bin", dtype="<f4")
        if vector.size != 510 * 256 or not np.isfinite(vector).all():
            raise ValueError(f"Invalid {name} voice data. Run fetch_voices.py --verify-only")
        voices[name] = vector.reshape(510, 1, 256)
    voice = sum(weight * voices[name] for name, weight in VOICE_WEIGHTS.items())
    # Kokoro's loader expects an NPZ file even when given a blended voice array.
    archive = stage / "voices.npz"
    np.savez(archive, **voices)
    opts = rt.SessionOptions()
    opts.intra_op_num_threads = 5
    opts.inter_op_num_threads = 1
    session = rt.InferenceSession(str(models / "kokoro.onnx"), opts, providers=["CPUExecutionProvider"])
    engine = Kokoro.from_session(session, str(archive))
    for index, text in enumerate(texts):
        phones = engine.tokenizer.phonemize(text, lang="en-us")
        # Two pronunciations used in the Helios demonstration.
        phones = phones.replace("hˈɛlɪˌoʊz", "hˈiːliˌoʊs").replace("lɑːɹnˈɑːkə", "lˈɑːɹnəkə")
        if not phones.strip():
            raise ValueError(f"No English phonemes for cue {index:04d}")
        yield engine.create(phones, voice, lang="en-us", speed=1.0, is_phonemes=True,
                            sentence_pause=0.18, clause_pause=0.05)


def _mandarin(texts: list[str], models: Path):
    import torch
    from unittest.mock import patch

    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported(including_emulation=False):
        raise RuntimeError("The tested Qwen preset needs a BF16-capable CUDA GPU. See docs/voices.md.")
    from faster_qwen3_tts import FasterQwen3TTS
    from qwen_tts import Qwen3TTSModel, Qwen3TTSTokenizer

    torch.set_num_threads(4)
    torch.backends.cuda.matmul.allow_tf32 = True
    load_model = Qwen3TTSModel.from_pretrained
    load_tokenizer = Qwen3TTSTokenizer.from_pretrained

    def local_model(*args, **kwargs):
        kwargs.update(use_kernels=False, local_files_only=True)
        return load_model(*args, **kwargs)

    def local_tokenizer(path, **_):
        # Don't forward the parent model's _from_auto or architecture arguments.
        return load_tokenizer(path, device_map="cuda", dtype=torch.bfloat16,
                              use_kernels=False, local_files_only=True)

    # qwen-tts-hf 0.1.1.post1 forwards internal Transformers flags to its
    # secondary model. Scope the adapters to model loading only.
    with (patch.object(Qwen3TTSModel, "from_pretrained", staticmethod(local_model)),
          patch.object(Qwen3TTSTokenizer, "from_pretrained", staticmethod(local_tokenizer))):
        engine = FasterQwen3TTS.from_pretrained(
            str(models / "qwen"), device="cuda", dtype=torch.bfloat16,
            attn_implementation="sdpa", max_seq_len=540, local_files_only=True,
        )
    for index, text in enumerate(texts):
        torch.manual_seed(522)
        samples, rate = engine.generate_custom_voice(
            text=text, speaker="Uncle_Fu", language="Chinese",
            instruct=os.environ.get("STUDIO_ZH_DIRECTION") or ZH_DIRECTION,
            non_streaming_mode=True, temperature=0.67, top_k=25, top_p=0.94,
            max_new_tokens=305, repetition_penalty=1.05,
        )
        if len(samples[0]) / rate >= 24:
            raise ValueError(f"Qwen cue {index:04d} hit the generation limit. Split it and try again.")
        yield samples[0], rate


def _worker(texts: list[str], lang: str, stage: Path, models: Path) -> None:
    import numpy as np
    import soundfile as sf

    clips = _mandarin(texts, models) if lang == "zh" else _english(texts, models, stage)
    for index, (audio, rate) in enumerate(clips):
        audio = np.asarray(audio, dtype=np.float32).ravel()
        if not len(audio) or not np.isfinite(audio).all() or np.max(np.abs(audio)) < 1e-5:
            raise ValueError(f"Invalid or silent audio at {lang} cue {index:04d}")
        sf.write(stage / f"{index:04d}.wav", audio, rate, subtype="PCM_24")
        print(f"{lang} {index + 1}/{len(texts)}  {len(audio) / rate:.2f}s", file=sys.stderr)


if __name__ == "__main__":
    language, destination, model_root = sys.argv[1:]
    _worker(json.loads(sys.stdin.buffer.read().decode("utf-8")), language, Path(destination), Path(model_root))
