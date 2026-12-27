import subprocess
from pathlib import Path

FRAMES_PER_SECOND = 10
FIRST_SIZE_FILTER = "scale=iw:ih"
STEADY_FILTER = f"{FIRST_SIZE_FILTER},fps={FRAMES_PER_SECOND}:start_time=0"
MAX_FRAME_SIDE = 1024
FIT_FILTER = f"scale='min({MAX_FRAME_SIDE},iw)':'min({MAX_FRAME_SIDE},ih)':force_original_aspect_ratio=decrease"
KEEP_ONE_FILTER_GRAPH = ["-reinit_filter", "0"]


def has_stream(media: Path, stream_type: str) -> bool:
    return bool(probe(media, "-select_streams", stream_type, "-show_entries", "stream=index"))


def can_decode(media: Path, stream: str) -> bool:
    first_frame = ["-map", f"0:{stream}", "-frames", "1", "-f", "null", "-"]
    return subprocess.run(["ffmpeg", "-v", "quiet", "-i", str(media), *first_frame]).returncode == 0


def read_duration(media: Path) -> float:
    stated = probe(media, "-show_entries", "format=duration")
    played = measure_packet_span(media)
    return played if stated == "N/A" else max(float(stated), played)


def measure_packet_span(media: Path) -> float:
    packets = probe(media, "-show_entries", "packet=pts_time,flags")
    fields = [line.split(",") for line in packets.splitlines() if line]
    times = [float(time) for time, flags, *_ in fields if time != "N/A" and "D" not in flags]
    return max(times, default=0) - min(times, default=0)


def probe(media: Path, *query: str) -> str:
    command = ["ffprobe", "-v", "error", *query, "-of", "csv=p=0", str(media)]
    result = subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True)
    return result.stdout.strip()
