"""Optional local whisper.cpp transcription of short, synthetic PCM WAV recordings."""

import io
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import wave


def transcribe(wav: bytes) -> str:
    binary = shutil.which("whisper-cli")
    model = Path(
        os.getenv("MEDLINK_WHISPER_MODEL", "~/.cache/medlink/ggml-base.en.bin")
    ).expanduser()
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
                "-otxt",
                "-of",
                str(path.with_suffix("")),
                "-t",
                "4",
            ],
            capture_output=True,
            timeout=90,
            check=False,
        )
        output = path.with_suffix(".txt")
        if run.returncode or not output.exists():
            raise RuntimeError(
                "Local transcription failed. Retry or use the transcript input."
            )
        return output.read_text().strip()[:10000]
