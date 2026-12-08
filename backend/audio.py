"""Optional local whisper.cpp transcription of short, synthetic PCM WAV recordings."""

import io
import json
from array import array
from sys import byteorder
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import wave


def transcribe(wav: bytes) -> str:
    return _transcribe(wav, False)


def whisper_model(live: bool) -> Path:
    configured = (os.getenv("MEDLINK_WHISPER_LIVE_MODEL") if live else None) or os.getenv(
        "MEDLINK_WHISPER_MODEL"
    )
    if configured:
        return Path(configured).expanduser()
    cache = Path.home() / ".cache" / "medlink"
    small = cache / "ggml-small.en.bin"
    return small if live and small.is_file() else cache / "ggml-base.en.bin"


def _transcribe(wav: bytes, timestamps: bool):
    binary = shutil.which("whisper-cli")
    model = whisper_model(live=timestamps)
    if not binary or not model.is_file():
        raise RuntimeError(
            "Local Whisper is unavailable. Use transcript paste or the synthetic replay."
        )
    try:
        with wave.open(io.BytesIO(wav), "rb") as source:
            if (
                source.getnchannels(),
                source.getframerate(),
                source.getsampwidth(),
            ) != (1, 16000, 2):
                raise ValueError("Use a mono 16 kHz, 16-bit PCM WAV file.")
            if not 0 < source.getnframes() <= 16000 * 120:
                raise ValueError("Synthetic recordings must be at most two minutes.")
            if len(source.readframes(source.getnframes())) != source.getnframes() * 2:
                raise ValueError("The WAV recording is truncated.")
    except (EOFError, wave.Error) as error:
        raise ValueError("A valid PCM WAV recording is required.") from error
    with TemporaryDirectory(prefix="medlink-audio-") as directory:
        path = Path(directory) / "consult.wav"
        path.write_bytes(wav)
        run = subprocess.run(
            [
                binary,
                "-m",
                str(model),
                "-f",
                str(path),
                "-l",
                "en",
                "-oj" if timestamps else "-otxt",
                "-of",
                str(path.with_suffix("")),
                "-t",
                "4",
            ],
            capture_output=True,
            timeout=90,
            check=False,
        )
        output = path.with_suffix(".json" if timestamps else ".txt")
        if run.returncode or not output.exists():
            raise RuntimeError(
                "Local transcription failed. Retry or use the transcript input."
            )
        if timestamps:
            return json.loads(output.read_text())["transcription"]
        return output.read_text().strip()[:10000]

def transcribe_call(wav: bytes) -> list[dict]:
    """Decode separate Doctor/Patient PCM channels and merge Whisper turns by time."""
    try:
        with wave.open(io.BytesIO(wav), "rb") as source:
            if (source.getnchannels(), source.getframerate(), source.getsampwidth()) != (2, 16000, 2):
                raise ValueError("Live call audio must be two-channel 16 kHz PCM WAV.")
            count = source.getnframes()
            if not 0 < count <= 16000 * 120:
                raise ValueError("Live transcription accepts up to two minutes of audio.")
            frames = source.readframes(count)
            if len(frames) != count * 4:
                raise ValueError("The call audio is truncated.")
    except (EOFError, wave.Error) as error:
        raise ValueError("Invalid call audio.") from error
    samples = array("h", frames)
    if byteorder != "little":
        samples.byteswap()

    rows = []
    for channel, speaker in enumerate(("Clinician", "Patient")):
        pcm = samples[channel::2]
        # Skip a silent channel and silence-only Whisper segments.
        first_signal = next((i for i, sample in enumerate(pcm) if abs(sample) >= 32), None)
        if first_signal is None:
            continue
        # Keep some leading context while preserving the shared call clock.
        origin = max(0, first_signal - 1920)
        pcm = pcm[origin:]
        clip = io.BytesIO()
        with wave.open(clip, "wb") as target:
            target.setparams((1, 2, 16000, 0, "NONE", ""))
            encoded = pcm[:]
            if byteorder != "little":
                encoded.byteswap()
            target.writeframes(encoded.tobytes())
        for part in _transcribe(clip.getvalue(), True):
            offsets = part["offsets"]
            start = max(0, int(offsets["from"] * 16))
            end = max(start, int(offsets["to"] * 16))
            text = " ".join(part["text"].split())
            if text and max(map(abs, pcm[start:end]), default=0) >= 32:
                if text.startswith(("[", "(")) and text.endswith(("]", ")")):
                    continue
                rows.append({"at": (origin + start) / 16000, "speaker": speaker, "text": text})
    rows.sort(key=lambda row: row["at"])
    if not rows:
        raise ValueError("Whisper found no speech. Paste a speaker-labelled transcript to continue.")
    return rows
