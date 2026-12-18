"""Download only the pinned local narration assets. Python standard library."""

from __future__ import annotations

import argparse
import hashlib
from http.client import IncompleteRead
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


QWEN = "https://modelscope.cn/models/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice/resolve/master/"
KOKORO = "https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/resolve/main/"

# Hashes of the exact files used for the Helios voice preset. The upstream
# branch can move. Reject an unexpected revision even on a fresh installation.
FILES = {
    "zh": {
        "qwen/config.json": (4908, "17a07f527a1c25ea30b4e023a184482a23d3e279d697b1dc81b1bde498d29cf9"),
        "qwen/configuration.json": (47, "c502b6328c67638b401df8dd05de89e9e8d1cff9cd0ada10dfbdbe13556c20de"),
        "qwen/generation_config.json": (245, "f1b90b4513f3b34c62851049e2492d7b4c5940daf1276f89c82b8ef04127f3aa"),
        "qwen/merges.txt": (1671839, "599bab54075088774b1733fde865d5bd747cbcc7a547c5bc12610e874e26f5e3"),
        "qwen/model.safetensors": (3833402552, "38b1d5971bdbd982b561cccec982669a53b0537c3cf5e9bd4778ed07bb2f5137"),
        "qwen/preprocessor_config.json": (127, "efdde1022ea9d76928bf7a9cd53139138f5ba2e466e837f08f6105ab1af1c119"),
        "qwen/speech_tokenizer/config.json": (2336, "ee65bb901c876664ab8707c487157aa1a6ee57c65969b28fb5ec9dc211e68167"),
        "qwen/speech_tokenizer/configuration.json": (76, "6bc26d64eb5024b4d1dab5a52371958b429256d6c9d59787f1f5294a54e0cebd"),
        "qwen/speech_tokenizer/model.safetensors": (682293092, "836b7b357f5ea43e889936a3709af68dfe3751881acefe4ecf0dbd30ba571258"),
        "qwen/speech_tokenizer/preprocessor_config.json": (234, "fcb3805e597e786d4067706e602f6688524640f8d3396790e2e09b5942fcbdfb"),
        "qwen/tokenizer_config.json": (7344, "dc3c31c3bdaedd5016382bb3cbe07323026775ad51f5a4fb564505992ae4a670"),
        "qwen/vocab.json": (2776833, "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910"),
    },
    "en": {
        "kokoro.onnx": (325532232, "8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb"),
        "voices/am_fenrir.bin": (522240, "c27989f741f7ee34d273a39d8a595cc0837d35f5ced9a29b7cc162614616df43"),
        "voices/am_michael.bin": (522240, "1d1f21dd8da39c30705cd4c75d039d265e9bc4a2a93ed09bc9e1b1225eb95ba1"),
    },
}


def asset_url(name: str) -> str:
    if name.startswith("qwen/"):
        return QWEN + name.removeprefix("qwen/")
    return KOKORO + ("onnx/model.onnx" if name == "kokoro.onnx" else name)


def verify(path: Path, size: int, sha: str) -> None:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(4 * 1024 * 1024):
            digest.update(chunk)
    if path.stat().st_size != size or digest.hexdigest() != sha:
        raise ValueError(f"Unexpected size or SHA-256 for {path}. Check the upstream revision.")


def _transfer(url, out, size):
    """Resume a large model in this process after a transient network failure."""
    for attempt in range(3):
        offset = out.tell()
        headers = {"Accept-Encoding": "identity"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        try:
            with urlopen(Request(url, headers=headers), timeout=120) as response:
                if offset:
                    if response.status == 200:
                        # This mirror declined the range. Restart in the same temporary file.
                        out.seek(0)
                        out.truncate()
                    elif (response.status != 206 or response.headers.get("Content-Range")
                          != f"bytes {offset}-{size - 1}/{size}"):
                        raise ValueError("Inconsistent Content-Range while resuming download")
                while chunk := response.read(4 * 1024 * 1024):
                    if out.tell() + len(chunk) > size:
                        raise ValueError("Download exceeds the locked size")
                    out.write(chunk)
            if out.tell() != size:
                raise ConnectionError(f"Received {out.tell()} of {size} bytes")
            return
        except (URLError, TimeoutError, ConnectionError, IncompleteRead) as exc:
            if isinstance(exc, HTTPError) and exc.code < 500 and exc.code not in (408, 429):
                raise
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def fetch(url: str, path: Path, size: int, sha: str, verify_only: bool = False) -> None:
    if path.exists() or verify_only:
        verify(path, size, sha)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = NamedTemporaryFile(dir=path.parent, suffix=".partial", delete=False)
    tmp = Path(temp.name)
    try:
        with temp as out:
            _transfer(url, out, size)
        verify(tmp, size, sha)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=("zh", "en", "both"), default="both")
    parser.add_argument("--models", type=Path, default=Path("models"))
    parser.add_argument("--verify-only", action="store_true", help="Check local hashes without network.")
    args = parser.parse_args()
    for lang in FILES if args.lang == "both" else [args.lang]:
        for name, (size, sha) in FILES[lang].items():
            print(f"{name} ({size:,} bytes)", flush=True)
            try:
                fetch(asset_url(name), args.models / name, size, sha, args.verify_only)
            except (OSError, ValueError, IncompleteRead) as exc:
                sys.exit(f"Could not prepare {name}. {exc}")
    print("Verified all selected speech files.")


if __name__ == "__main__":
    main()
