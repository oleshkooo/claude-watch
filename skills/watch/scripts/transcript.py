import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

from media import has_stream

DEFAULT_MODEL = "large-v3-turbo"
SAMPLE_RATE = 16000


@dataclass(frozen=True)
class Segment:
    start_seconds: float
    end_seconds: float
    text: str


@dataclass(frozen=True)
class Transcript:
    language: str
    language_probability: float
    segments: list[Segment]


def transcribe(video: Path, model_name: str, language: str | None) -> Transcript | None:
    if not has_stream(video, "a"):
        return None

    audio = decode_audio(video)
    model = WhisperModel(model_name, compute_type="int8")
    segments, info = model.transcribe(audio, language=language, vad_filter=True)
    return Transcript(
        language=info.language,
        language_probability=info.language_probability,
        segments=[Segment(segment.start, segment.end, segment.text.strip()) for segment in segments],
    )


def decode_audio(video: Path) -> np.ndarray:
    command = [
        "ffmpeg", "-v", "error",
        "-i", str(video),
        "-map", "0:a:0",
        "-ac", "1",
        "-ar", str(SAMPLE_RATE),
        "-f", "f32le",
        "-",
    ]
    decoded = subprocess.run(command, check=True, stdout=subprocess.PIPE)
    return np.frombuffer(decoded.stdout, dtype=np.float32)
