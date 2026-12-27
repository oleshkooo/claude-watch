from pathlib import Path

from download import Video
from frames import Frame
from transcript import Segment, Span, Transcript

NO_SOUND_GIVEN = "## Transcript\n\nThe site gave no sound for this post."


def format_report(video: Video, frames: list[Frame], transcript: Transcript | None) -> str:
    pictures = format_slides(video.slides) if video.slides else format_frames(frames)
    sound = format_transcript(transcript) if video.path else NO_SOUND_GIVEN
    sections = [format_details(video), pictures, sound]
    return "\n\n".join(sections) + "\n"


def format_details(video: Video) -> str:
    return "\n".join([
        "# Video",
        "",
        f"- Source: {video.source}",
        f"- Author: {video.author or 'unknown'}",
        f"- Title: {video.title or 'none'}",
        *format_duration(video),
        "",
        "## Description",
        "",
        video.description or "None.",
    ])


def format_duration(video: Video) -> list[str]:
    if video.duration_seconds is None:
        return []

    return [f"- Duration: {format_time(video.duration_seconds)}"]


def format_slides(slides: list[Path]) -> str:
    lines = [f"{number}. {slide}" for number, slide in enumerate(slides, start=1)]
    return "\n".join(["## Slides", "", *lines])


def format_frames(frames: list[Frame]) -> str:
    lines = [f"- [{format_time(frame.seconds)}] {frame.path or 'brief change, no frame saved'}" for frame in frames]
    return "\n".join(["## Frames", "", *(lines or ["The file has no picture."])])


def format_transcript(transcript: Transcript | None) -> str:
    if transcript is None:
        return "## Transcript\n\nThe file has no sound."
    if not transcript.is_sound_readable:
        return "## Transcript\n\nThe file has sound, but ffmpeg cannot read it."

    lines = format_speech(transcript)
    if transcript.skipped_track_count > 0:
        lines = [f"Sound tracks not transcribed: {transcript.skipped_track_count}.", "", *lines]
    return "\n".join(["## Transcript", "", *lines])


def format_speech(transcript: Transcript) -> list[str]:
    if not transcript.segments and not transcript.unrecognized:
        return ["No speech found."]

    language = f"Language: {transcript.language} ({transcript.language_probability:.0%})"
    parts = sorted([*transcript.segments, *transcript.unrecognized], key=lambda part: part.start_seconds)
    lines = [format_segment(part) if isinstance(part, Segment) else format_unrecognized(part) for part in parts]
    return [language, "", *lines]


def format_segment(segment: Segment) -> str:
    mark = " (unsure)" if segment.is_unsure else ""
    return f"- [{format_times(segment)}] {segment.text}{mark}"


def format_unrecognized(span: Span) -> str:
    return f"- [{format_times(span)}] (speech not recognized)"


def format_times(part: Segment | Span) -> str:
    return f"{format_time(part.start_seconds)} - {format_time(part.end_seconds)}"


def format_time(seconds: float) -> str:
    minutes, rest = divmod(round(seconds, 1), 60)
    return f"{int(minutes):02d}:{rest:04.1f}"
