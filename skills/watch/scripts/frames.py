import re
import subprocess
from dataclasses import dataclass
from itertools import pairwise
from math import ceil
from pathlib import Path

from media import has_stream, read_duration

SCENE_CHANGE_SCORE = 0.3
MAX_SECONDS_PER_FRAME = 3
SECONDS_BEFORE_SCENE_END = 0.2
MAX_FRAMES = 60
MAX_FRAME_SIDE = 1024
FRAME_TIME_REGEX = re.compile(r"\[Parsed_showinfo.*? pts_time:\s*([\d.]+)")


@dataclass(frozen=True)
class Frame:
    path: Path
    seconds: float


def extract_frames(video: Path, target_dir: Path) -> list[Frame]:
    if not has_stream(video, "v"):
        return []

    cuts = find_scene_cuts(video)
    duration = read_duration(video)
    moments = pick_moments(cuts, duration)
    chosen_moments = pick_evenly(moments, MAX_FRAMES)
    return save_frames(video, chosen_moments, target_dir)


def find_scene_cuts(video: Path) -> list[float]:
    return run_filter(video, f"select='gt(scene,{SCENE_CHANGE_SCORE})',showinfo", ["-f", "null", "-"])


def pick_moments(cuts: list[float], duration: float) -> list[float]:
    moments = []
    for start, end in pairwise([0, *cuts, duration]):
        part_count = max(1, ceil((end - start) / MAX_SECONDS_PER_FRAME))
        part_length = (end - start) / part_count
        lead = min(SECONDS_BEFORE_SCENE_END, part_length / 2)
        moments += [start + part_length * part - lead for part in range(1, part_count + 1)]
    return moments


def pick_evenly(moments: list[float], limit: int) -> list[float]:
    if len(moments) <= limit:
        return moments

    step = (len(moments) - 1) / (limit - 1)
    return [moments[round(index * step)] for index in range(limit)]


def save_frames(video: Path, moments: list[float], target_dir: Path) -> list[Frame]:
    target_dir.mkdir()
    is_chosen = "+".join(f"gte(t,{moment:.3f})*lt(prev_t,{moment:.3f})" for moment in moments)
    fit = f"scale='min({MAX_FRAME_SIDE},iw)':'min({MAX_FRAME_SIDE},ih)':force_original_aspect_ratio=decrease"
    output = ["-fps_mode", "vfr", "-q:v", "3", str(target_dir / "%04d.jpg")]
    times = run_filter(video, f"select='{is_chosen}',{fit},mpdecimate,showinfo", output)

    paths = sorted(target_dir.glob("*.jpg"))
    return [Frame(path, seconds) for path, seconds in zip(paths, times, strict=True)]


def run_filter(video: Path, video_filter: str, output: list[str]) -> list[float]:
    command = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-map", "0:v:0", "-vf", video_filter, *output]
    result = subprocess.run(command, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg could not read the frames:\n{result.stderr}")

    return [float(seconds) for seconds in FRAME_TIME_REGEX.findall(result.stderr)]
