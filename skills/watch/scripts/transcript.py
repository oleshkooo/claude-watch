import subprocess
from dataclasses import dataclass
from pathlib import Path
from statistics import mean

import numpy as np
from faster_whisper import WhisperModel
from faster_whisper.transcribe import TranscriptionInfo
from faster_whisper.vad import VadOptions, get_speech_timestamps

from media import has_stream

DEFAULT_MODEL = "large-v3-turbo"
SAMPLE_RATE = 16000
MIN_PAUSE_MS = 300
MIN_SPEECH_SECONDS = 1
UNSURE_WORD_PROBABILITY = 0.85


@dataclass(frozen=True)
class Span:
    start_seconds: float
    end_seconds: float


@dataclass(frozen=True)
class Segment:
    start_seconds: float
    end_seconds: float
    text: str
    is_unsure: bool


@dataclass(frozen=True)
class Transcript:
    language: str | None
    language_probability: float | None
    segments: list[Segment]


def transcribe(video: Path, model_name: str, language: str | None) -> Transcript | None:
    if not has_stream(video, "a"):
        return None

    audio = decode_audio(video)
    audio_end = len(audio) / SAMPLE_RATE
    speech = find_speech(audio)
    if not speech:
        return Transcript(language=None, language_probability=None, segments=[])

    model = WhisperModel(model_name, compute_type="int8")
    segments, info = recognize(model, audio, Span(0, audio_end), language)
    gaps = find_skipped_speech(segments, speech, Span(0, audio_end))
    while gaps:
        gap = gaps.pop()
        found, _ = recognize(model, audio, gap, info.language)
        segments += found
        gaps += find_skipped_speech(found, speech, gap)

    in_order = sorted(segments, key=lambda segment: segment.start_seconds)
    return Transcript(info.language, info.language_probability, in_order)


def find_speech(audio: np.ndarray) -> list[Span]:
    options = VadOptions(min_silence_duration_ms=MIN_PAUSE_MS, speech_pad_ms=0)
    spans = get_speech_timestamps(audio, options)
    return [Span(span["start"] / SAMPLE_RATE, span["end"] / SAMPLE_RATE) for span in spans]


def recognize(
    model: WhisperModel, audio: np.ndarray, span: Span, language: str | None
) -> tuple[list[Segment], TranscriptionInfo]:
    piece = audio[int(span.start_seconds * SAMPLE_RATE):int(span.end_seconds * SAMPLE_RATE)]
    raw_segments, info = model.transcribe(piece, language=language, vad_filter=True, word_timestamps=True)
    segments = [
        Segment(
            start_seconds=raw.start + span.start_seconds,
            end_seconds=raw.end + span.start_seconds,
            text=raw.text.strip(),
            is_unsure=not raw.words or mean(word.probability for word in raw.words) < UNSURE_WORD_PROBABILITY,
        )
        for raw in raw_segments
    ]
    return segments, info


def find_skipped_speech(segments: list[Segment], speech: list[Span], span: Span) -> list[Span]:
    if not segments:
        return []

    starts = [span.start_seconds, *(segment.end_seconds for segment in segments)]
    ends = [*(segment.start_seconds for segment in segments), span.end_seconds]
    return [Span(start, end) for start, end in zip(starts, ends) if holds_speech(speech, start, end)]


def holds_speech(speech: list[Span], start: float, end: float) -> bool:
    overlaps = [min(span.end_seconds, end) - max(span.start_seconds, start) for span in speech]
    return sum(overlap for overlap in overlaps if overlap > 0) >= MIN_SPEECH_SECONDS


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
