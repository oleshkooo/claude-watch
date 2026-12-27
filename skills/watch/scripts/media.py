import re
import subprocess
from pathlib import Path

NUMBER_REGEX = re.compile(r"-?\d+\.\d+")


def has_stream(media: Path, stream_type: str) -> bool:
    return bool(probe(media, "-select_streams", stream_type, "-show_entries", "stream=index"))


def read_duration(media: Path) -> float:
    stated_duration = read_numbers(probe(media, "-show_entries", "format=duration"))
    packet_times = read_numbers(probe(media, "-show_entries", "packet=pts_time"))
    packet_span = max(packet_times, default=0) - min(packet_times, default=0)
    return max([*stated_duration, packet_span])


def read_numbers(probed: str) -> list[float]:
    return [float(number) for number in NUMBER_REGEX.findall(probed)]


def probe(media: Path, *query: str) -> str:
    command = ["ffprobe", "-v", "error", *query, "-of", "csv=p=0", str(media)]
    result = subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True)
    return result.stdout.strip()
