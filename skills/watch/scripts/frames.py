import re
import subprocess
from dataclasses import dataclass
from itertools import pairwise
from math import ceil
from pathlib import Path

from changes import find_brief_frames
from media import FIRST_SIZE_FILTER, FRAMES_PER_SECOND, KEEP_ONE_FILTER_GRAPH, STEADY_FILTER, has_stream

SCENE_CHANGE_SCORE = 0.3
MAX_SECONDS_PER_FRAME = 3
SECONDS_BEFORE_SCENE_END = 0.2
MAX_FRAMES = 60
MAX_BRIEF_FRAMES = 30
MAX_FRAME_SIDE = 1024
FRAME_TIME_REGEX = re.compile(r"\[Parsed_showinfo.*? pts_time:\s*([\d.]+)")


@dataclass(frozen=True)
class Frame:
    path: Path | None
    seconds: float


def extract_frames(video: Path, duration: float, target_dir: Path) -> list[Frame]:
    if not has_stream(video, "v"):
        return []

    numbers = choose_scene_frames(video, duration)
    return save_frames(video, numbers, target_dir)


def extract_recording_frames(video: Path, duration: float, target_dir: Path) -> list[Frame]:
    if not has_stream(video, "v"):
        return []

    scene_numbers = choose_scene_frames(video, duration)
    last_number = find_frame_number(duration)
    numbers = [*scene_numbers, last_number]
    brief_numbers = find_brief_frames(video, numbers)
    saved = save_frames(video, [*numbers, *brief_numbers[:MAX_BRIEF_FRAMES]], target_dir)
    left_out = [Frame(None, number / FRAMES_PER_SECOND) for number in brief_numbers[MAX_BRIEF_FRAMES:]]
    return sorted([*saved, *left_out], key=lambda frame: frame.seconds)


def choose_scene_frames(video: Path, duration: float) -> list[int]:
    cuts = find_scene_cuts(video)
    moments = pick_moments(cuts, duration)
    return [find_frame_number(moment) for moment in pick_evenly(moments, MAX_FRAMES)]


def find_frame_number(seconds: float) -> int:
    return int(seconds * FRAMES_PER_SECOND)


def find_scene_cuts(video: Path) -> list[float]:
    cuts_filter = f"{FIRST_SIZE_FILTER},select='gt(scene,{SCENE_CHANGE_SCORE})',showinfo"
    return run_filter(video, cuts_filter, ["-f", "null", "-"])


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


def save_frames(video: Path, numbers: list[int], target_dir: Path) -> list[Frame]:
    target_dir.mkdir()
    chosen = "+".join(f"eq(n,{number})" for number in sorted(set(numbers)))
    until_last = f"tpad=stop=-1:stop_mode=clone,trim=end_frame={max(numbers) + 1}"
    fit = f"scale='min({MAX_FRAME_SIDE},iw)':'min({MAX_FRAME_SIDE},ih)':force_original_aspect_ratio=decrease"
    output = ["-fps_mode", "vfr", "-q:v", "3", str(target_dir / "%04d.jpg")]
    times = run_filter(video, f"{STEADY_FILTER},{until_last},select='{chosen}',{fit},mpdecimate,showinfo", output)

    paths = sorted(target_dir.glob("*.jpg"))
    return [Frame(path, seconds) for path, seconds in zip(paths, times, strict=True)]


def run_filter(video: Path, video_filter: str, output: list[str]) -> list[float]:
    source = [*KEEP_ONE_FILTER_GRAPH, "-i", str(video), "-map", "0:v:0"]
    command = ["ffmpeg", "-hide_banner", "-nostats", *source, "-vf", video_filter, *output]
    result = subprocess.run(command, stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg could not read the frames:\n{result.stderr}")

    return [float(seconds) for seconds in FRAME_TIME_REGEX.findall(result.stderr)]
