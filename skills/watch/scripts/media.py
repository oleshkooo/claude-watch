import subprocess
from pathlib import Path


def has_stream(media: Path, stream_type: str) -> bool:
    return bool(probe(media, "-select_streams", stream_type, "-show_entries", "stream=index"))


def read_duration(media: Path) -> float:
    return float(probe(media, "-show_entries", "format=duration"))


def probe(media: Path, *query: str) -> str:
    command = ["ffprobe", "-v", "error", *query, "-of", "csv=p=0", str(media)]
    result = subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True)
    return result.stdout.strip()
