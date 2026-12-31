"""Speech: local text-to-speech (Kokoro) and local transcription (Whisper)."""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

from media import FFMPEG

RELEASES = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
# Local name -> release file. The v1.1 export also reports how long each sound lasts, which gives word timings.
MODEL_FILES = {"kokoro-v1.1-timed.onnx": "model-files-v1.1/kokoro-v1.0.onnx",
               "voices-v1.0.bin": "model-files-v1.0/voices-v1.0.bin"}
_tts = None
_stt = None


def model_dir() -> Path:
    base = os.environ.get("STYLECAST_DATA_DIR") or str(Path.home() / ".cache" / "stylecast")
    path = Path(base)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _download(name: str) -> Path:
    target = model_dir() / name
    if not target.exists():
        part = target.with_suffix(target.suffix + ".part")
        urllib.request.urlretrieve(RELEASES + MODEL_FILES[name], part)
        part.rename(target)
    return target


def said(text: str, pronounce: dict[str, str] | None) -> list[str]:
    """How each written word of `text` is spoken. `pronounce` maps a written word to its spoken form."""
    for written, spoken in (pronounce or {}).items():
        if not re.fullmatch(r"\S*\w\S*", written) or not isinstance(spoken, str) or not re.search(r"\w", spoken):
            raise ValueError(f"pronounce: {written!r} must be one written word and its spoken form some words")
    if not pronounce:
        return text.split()
    # Longest first, so "HNSW-PQ" wins over "HNSW". Case matters: "IT" is not "it".
    keys = "|".join(re.escape(k) for k in sorted(pronounce, key=len, reverse=True))
    whole = re.compile(rf"(?<!\w)(?:{keys})(?!\w)")
    return [whole.sub(lambda m: pronounce[m[0]], word) for word in text.split()]


def speak(text: str, voice: str, speed: float, out_dir: Path,
          pronounce: dict[str, str] | None = None) -> tuple[Path, float]:
    """Return (wav path, seconds). Cached, so only changed lines are synthesised again.

    `text` is as it should be read on screen; word timings are kept for its words, however they are spoken.
    """
    global _tts
    out_dir.mkdir(parents=True, exist_ok=True)
    forms = said(text, pronounce)
    spoken = text if forms == text.split() else " ".join(forms)
    stamp = f"{next(iter(MODEL_FILES))}|{voice}|{speed}|{text}" + (f"|{spoken}" if spoken != text else "")
    key = hashlib.sha1(stamp.encode()).hexdigest()[:16]
    wav = out_dir / f"{key}.wav"
    if not wav.exists():
        if _tts is None:
            from kokoro_onnx import Kokoro

            model, voices = (_download(n) for n in MODEL_FILES)
            _tts = Kokoro(str(model), str(voices))
        samples, rate, sounds = _tts.create_timed(spoken, voice=voice, speed=speed, lang="en-us")
        sf.write(wav, samples, rate)
        timed = _word_times(text.split(), forms, sounds)
        if timed:  # otherwise words() listens to the file instead
            wav.with_suffix(".words.json").write_text(json.dumps(timed))
    info = sf.info(str(wav))
    return wav, info.frames / info.samplerate


def _word_times(words: list[str], forms: list[str], sounds: list) -> list[dict]:
    """When each written word is spoken, from the voice model's own sound timings. `forms` is how each is said."""
    def letters(symbols: str) -> list[int]:
        return [i for i, c in enumerate(symbols) if c.isalpha() and c not in "ˈˌː"]

    if not sounds:
        return []
    heard = "".join(s.phoneme[:1] for s in sounds)
    keep = letters(heard)
    spoken, sounds = "".join(heard[i] for i in keep), [sounds[i] for i in keep]
    script, firsts = "", []
    for form in forms:
        own = _tts.tokenizer.phonemize(form, "en-us")
        firsts.append(len(script))
        script += "".join(own[i] for i in letters(own))
    if not script or not spoken:
        return []
    # Words said together ("of the") or expanded ("60") differ slightly, so line the two strings up.
    at = [0] * (len(script) + 1)
    for _, a, b, c, d in difflib.SequenceMatcher(None, script, spoken, autojunk=False).get_opcodes():
        for k in range(a, b):
            at[k] = c + (k - a) * (d - c) // (b - a)
    at[len(script)] = len(spoken)
    out = []
    for n, word in enumerate(words):
        a = min(at[firsts[n]], len(spoken) - 1)
        b = at[firsts[n + 1]] if n + 1 < len(words) else len(spoken)
        out.append({"word": word, "start": round(sounds[a].start, 2), "end": round(sounds[max(a, b - 1)].end, 2)})
    return out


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
