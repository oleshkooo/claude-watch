import os
import subprocess
from pathlib import Path

from download import Video
from media import has_stream, read_duration


class UnreadableFile(Exception):
    pass


def open_file(name: str) -> Video:
    path = Path(os.path.expanduser(name)).resolve()
    try:
        is_file = path.is_file()
    except PermissionError as error:
        raise UnreadableFile(f"No permission to read this file: {path}") from error
    if not is_file:
        raise UnreadableFile(f"No such file: {path}")
    if not os.access(path, os.R_OK):
        raise UnreadableFile(f"No permission to read this file: {path}")

    try:
        is_media = has_stream(path, "v") or has_stream(path, "a")
    except subprocess.CalledProcessError as error:
        raise UnreadableFile(f"ffmpeg cannot read this file, it is damaged or not a video: {path}") from error
    if not is_media:
        raise UnreadableFile(f"This file has neither picture nor sound: {path}")

    return Video(
        path=path,
        source=str(path),
        title=path.name,
        author="",
        description="",
        duration_seconds=read_duration(path),
        slides=[],
    )
