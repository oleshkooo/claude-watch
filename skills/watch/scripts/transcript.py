import subprocess
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import mean

import numpy as np
from faster_whisper import WhisperModel
from faster_whisper.transcribe import TranscriptionInfo
from faster_whisper.vad import VadOptions, get_speech_timestamps

from media import has_stream, probe

DEFAULT_MODEL = "large-v3-turbo"
SAMPLE_RATE = 16000
MIN_PAUSE_MS = 300
MIN_SPEECH_SECONDS = 1
MAX_GAP_ROUNDS = 3
UNSURE_WORD_PROBABILITY = 0.85
UNREADABLE_CODECS = {"unknown", "none"}
UNKNOWN_LANGUAGE = "und"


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
    unrecognized: list[Span]
    is_sound_readable: bool = True
    skipped_track_count: int = 0


@dataclass(frozen=True)
class Tracks:
    chosen: list[int]
    skipped_count: int


class Recognizer:
    def __init__(self, model_name: str, audio: np.ndarray):
        self.model = WhisperModel(model_name, compute_type="int8")
        self.audio = audio

    def recognize(self, span: Span, language: str | None) -> tuple[list[Segment], TranscriptionInfo]:
        piece = self.audio[int(span.start_seconds * SAMPLE_RATE):int(span.end_seconds * SAMPLE_RATE)]
        raw_segments, info = self.model.transcribe(piece, language=language, vad_filter=True, word_timestamps=True)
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


def transcribe(video: Path, model_name: str, language: str | None) -> Transcript | None:
    if not has_stream(video, "a"):
        return None

    unreadable = Transcript(None, None, segments=[], unrecognized=[], is_sound_readable=False)
    tracks = pick_tracks(video)
    if not tracks.chosen:
        return unreadable

    try:
        audio = decode_audio(video, tracks.chosen)
    except subprocess.CalledProcessError:
        return unreadable

    transcript = transcribe_audio(audio, model_name, language)
    return replace(transcript, skipped_track_count=tracks.skipped_count)


def transcribe_audio(audio: np.ndarray, model_name: str, language: str | None) -> Transcript:
    speech = find_speech(audio)
    if not speech:
        return Transcript(language=None, language_probability=None, segments=[], unrecognized=[])

    recognizer = Recognizer(model_name, audio)
    whole = Span(0, len(audio) / SAMPLE_RATE)
    segments, info = recognizer.recognize(whole, language)
    if not segments:
        return Transcript(info.language, info.language_probability, segments=[], unrecognized=speech)

    gaps = find_skipped_speech(segments, speech, whole)
    wordless_gaps = []
    for _ in range(MAX_GAP_ROUNDS):
        smaller_gaps = []
        for gap in gaps:
            found, _ = recognizer.recognize(gap, info.language)
            if not found:
                wordless_gaps.append(gap)
                continue
            segments += found
            smaller_gaps += find_skipped_speech(found, speech, gap)
        gaps = smaller_gaps

    in_order = sorted(segments, key=lambda segment: segment.start_seconds)
    unrecognized = [part for gap in wordless_gaps + gaps for part in find_speech_inside(speech, gap)]
    return Transcript(info.language, info.language_probability, in_order, unrecognized)


def find_speech(audio: np.ndarray) -> list[Span]:
    options = VadOptions(min_silence_duration_ms=MIN_PAUSE_MS, speech_pad_ms=0)
    spans = get_speech_timestamps(audio, options)
    return [Span(span["start"] / SAMPLE_RATE, span["end"] / SAMPLE_RATE) for span in spans]


def find_skipped_speech(segments: list[Segment], speech: list[Span], span: Span) -> list[Span]:
    starts = [span.start_seconds, *(segment.end_seconds for segment in segments)]
    ends = [*(segment.start_seconds for segment in segments), span.end_seconds]
    between = [Span(start, end) for start, end in zip(starts, ends)]
    return [gap for gap in between if count_speech_seconds(speech, gap) >= MIN_SPEECH_SECONDS]


def count_speech_seconds(speech: list[Span], span: Span) -> float:
    return sum(part.end_seconds - part.start_seconds for part in find_speech_inside(speech, span))


def find_speech_inside(speech: list[Span], span: Span) -> list[Span]:
    clipped = [
        Span(max(part.start_seconds, span.start_seconds), min(part.end_seconds, span.end_seconds)) for part in speech
    ]
    return [part for part in clipped if part.end_seconds > part.start_seconds]


def pick_tracks(video: Path) -> Tracks:
    query = ["-select_streams", "a", "-show_entries", "stream=index,codec_name:stream_tags=language"]
    lines = [line.strip(",").split(",") for line in probe(video, *query).splitlines() if line]
    details_by_stream = {stream: details for stream, *details in lines}
    languages_by_track = {}
    for track, (codec, *language) in enumerate(details_by_stream.values()):
        if codec not in UNREADABLE_CODECS:
            languages_by_track[track] = language[0] if language else UNKNOWN_LANGUAGE

    tracks = list(languages_by_track)
    may_be_translations = any(language != UNKNOWN_LANGUAGE for language in languages_by_track.values())
    chosen = tracks[:1] if may_be_translations else tracks
    return Tracks(chosen, skipped_count=len(details_by_stream) - len(chosen))


def decode_audio(video: Path, tracks: list[int]) -> np.ndarray:
    aligned = [f"[0:a:{track}]aresample=async=1:first_pts=0[track{track}]" for track in tracks]
    labels = "".join(f"[track{track}]" for track in tracks)
    mix = ";".join([*aligned, f"{labels}amix=inputs={len(tracks)}:normalize=0"])
    command = [
        "ffmpeg", "-v", "error",
        "-i", str(video),
        "-filter_complex", mix,
        "-ac", "1",
        "-ar", str(SAMPLE_RATE),
        "-f", "f32le",
        "-",
    ]
    decoded = subprocess.run(command, check=True, stdout=subprocess.PIPE)
    return np.frombuffer(decoded.stdout, dtype=np.float32)
