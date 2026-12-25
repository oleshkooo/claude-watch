from pathlib import Path

from download import Video
from frames import Frame
from transcript import Segment, Transcript


def format_report(video: Video, frames: list[Frame], transcript: Transcript | None) -> str:
    pictures = format_slides(video.slides) if video.slides else format_frames(frames)
    sections = [format_details(video), pictures, format_transcript(transcript)]
    return "\n\n".join(sections) + "\n"


def format_details(video: Video) -> str:
    duration = "unknown" if video.duration_seconds is None else format_time(video.duration_seconds)
    return "\n".join([
        "# Video",
        "",
        f"- Link: {video.url}",
        f"- Author: {video.author or 'unknown'}",
        f"- Title: {video.title or 'none'}",
        f"- Duration: {duration}",
        "",
        "## Description",
        "",
        video.description or "None.",
    ])


def format_slides(slides: list[Path]) -> str:
    lines = [f"{number}. {slide}" for number, slide in enumerate(slides, start=1)]
    return "\n".join(["## Slides", "", *lines])


def format_frames(frames: list[Frame]) -> str:
    lines = [f"- [{format_time(frame.seconds)}] {frame.path}" for frame in frames]
    return "\n".join(["## Frames", "", *(lines or ["The file has no picture."])])


def format_transcript(transcript: Transcript | None) -> str:
    if transcript is None:
        return "## Transcript\n\nThe file has no sound."
    if not transcript.segments and transcript.language:
        return "## Transcript\n\nSomething sounds like speech, but no words were recognized."
    if not transcript.segments:
        return "## Transcript\n\nNo speech found."

    language = f"Language: {transcript.language} ({transcript.language_probability:.0%})"
    lines = [format_segment(segment) for segment in transcript.segments]
    return "\n".join(["## Transcript", "", language, "", *lines])


def format_segment(segment: Segment) -> str:
    times = f"{format_time(segment.start_seconds)} - {format_time(segment.end_seconds)}"
    mark = " (unsure)" if segment.is_unsure else ""
    return f"- [{times}] {segment.text}{mark}"


def format_time(seconds: float) -> str:
    minutes, rest = divmod(seconds, 60)
    return f"{int(minutes):02d}:{rest:04.1f}"
