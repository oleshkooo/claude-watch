import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from faster_whisper.vad import VadOptions, get_speech_timestamps

from media import has_stream

DEFAULT_MODEL = "large-v3-turbo"
SAMPLE_RATE = 16000
MIN_PAUSE_MS = 300
MIN_SKIPPED_SPEECH_SECONDS = 1


@dataclass(frozen=True)
class Span:
    start_seconds: float
    end_seconds: float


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
    speech = find_speech(audio)
    model = WhisperModel(model_name, compute_type="int8")
    raw_segments, info = model.transcribe(audio, language=language, vad_filter=True)
    segments = take_until_skipped_speech(raw_segments, 0, speech)

    audio_end = len(audio) / SAMPLE_RATE
    while segments and skips_speech(speech, segments[-1].end_seconds, audio_end):
        resume_at = segments[-1].end_seconds
        rest = audio[int(resume_at * SAMPLE_RATE):]
        raw_segments, _ = model.transcribe(rest, language=info.language, vad_filter=True)
        found = take_until_skipped_speech(raw_segments, resume_at, speech)
        if not found:
            break
        segments += found

    return Transcript(info.language, info.language_probability, segments)


def find_speech(audio: np.ndarray) -> list[Span]:
    options = VadOptions(min_silence_duration_ms=MIN_PAUSE_MS, speech_pad_ms=0)
    spans = get_speech_timestamps(audio, options)
    return [Span(span["start"] / SAMPLE_RATE, span["end"] / SAMPLE_RATE) for span in spans]


def take_until_skipped_speech(raw_segments: Iterable, offset: float, speech: list[Span]) -> list[Segment]:
    taken = []
    for raw in raw_segments:
        segment = Segment(raw.start + offset, raw.end + offset, raw.text.strip())
        if taken and skips_speech(speech, taken[-1].end_seconds, segment.start_seconds):
            break
        taken.append(segment)
    return taken


def skips_speech(speech: list[Span], start: float, end: float) -> bool:
    overlaps = [min(span.end_seconds, end) - max(span.start_seconds, start) for span in speech]
    return sum(overlap for overlap in overlaps if overlap > 0) >= MIN_SKIPPED_SPEECH_SECONDS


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
