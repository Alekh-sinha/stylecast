"""Speech: local text-to-speech (Kokoro) and local transcription (Whisper)."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

from media import FFMPEG

MODEL_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
_tts = None
_stt = None


def model_dir() -> Path:
    base = os.environ.get("SCREENCAST_DATA_DIR") or str(Path.home() / ".cache" / "screencast-editor")
    path = Path(base)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _download(name: str) -> Path:
    target = model_dir() / name
    if not target.exists():
        part = target.with_suffix(target.suffix + ".part")
        urllib.request.urlretrieve(MODEL_BASE + name, part)
        part.rename(target)
    return target


def speak(text: str, voice: str, speed: float, out_dir: Path) -> tuple[Path, float]:
    """Return (wav path, seconds). Cached, so only changed lines are synthesised again."""
    global _tts
    out_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{MODEL_FILES[0]}|{voice}|{speed}|{text}".encode()).hexdigest()[:16]
    wav = out_dir / f"{key}.wav"
    if not wav.exists():
        if _tts is None:
            from kokoro_onnx import Kokoro

            model, voices = (_download(n) for n in MODEL_FILES)
            _tts = Kokoro(str(model), str(voices))
        samples, rate = _tts.create(text, voice=voice, speed=speed, lang="en-us")
        sf.write(wav, samples, rate)
    info = sf.info(str(wav))
    return wav, info.frames / info.samplerate


def voices() -> list[str]:
    return ["af_heart", "af_bella", "am_michael", "am_fenrir", "bf_emma", "bm_george"]


def load(wav: Path) -> tuple[np.ndarray, int]:
    data, rate = sf.read(str(wav), dtype="float32")
    return data, rate


def transcribe(path: str) -> list[dict]:
    """Words with timestamps."""
    global _stt
    if _stt is None:
        from faster_whisper import WhisperModel

        _stt = WhisperModel("base.en", device="cpu", compute_type="int8", download_root=str(model_dir()))
    # Decode with our ffmpeg: faster-whisper's own decoder breaks with newer PyAV.
    pcm = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    segments, _ = _stt.transcribe(np.frombuffer(pcm, np.float32), word_timestamps=True)
    return [
        {"word": w.word.strip(), "start": round(w.start, 2), "end": round(w.end, 2)}
        for s in segments
        for w in s.words
    ]


def words(wav: Path) -> list[dict]:
    """Word timings of a generated line, cached beside it."""
    cache = Path(wav).with_suffix(".words.json")
    if not cache.exists():
        cache.write_text(json.dumps(transcribe(str(wav))))
    return json.loads(cache.read_text())
