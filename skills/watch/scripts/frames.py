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
MAX_BRIEF_FRAMES = 30
MIN_STILL_SECONDS = 0.6
SECONDS_BEFORE_STILL_END = 0.3
CHANGE_CHECKS_PER_SECOND = 5
CHANGED_BLOCK_DIFFERENCE = 64 * 12
LARGEST_BLOCK_DIFFERENCE = 64 * 255
CHANGED_PICTURE_SHARE = 0.02
FRAMES_PER_SECOND = 10
MAX_FRAME_SIDE = 1024
FIT_FILTER = f"scale='min({MAX_FRAME_SIDE},iw)':'min({MAX_FRAME_SIDE},ih)':force_original_aspect_ratio=decrease"
FRAME_TIME_REGEX = re.compile(r"\[Parsed_showinfo.*? pts_time:\s*([\d.]+)")


@dataclass(frozen=True)
class Frame:
    path: Path
    seconds: float


def extract_frames(video: Path, target_dir: Path) -> list[Frame]:
    if not has_stream(video, "v"):
        return []

    duration = read_duration(video)
    moments = choose_scene_moments(video, duration)
    return save_frames(video, moments, target_dir)


def extract_recording_frames(video: Path, target_dir: Path) -> list[Frame]:
    if not has_stream(video, "v"):
        return []

    duration = read_duration(video)
    moments = choose_scene_moments(video, duration)
    changes = find_picture_changes(video)
    brief_moments = pick_brief_moments(changes, duration, moments)
    chosen_brief_moments = pick_evenly(brief_moments, MAX_BRIEF_FRAMES)
    return save_frames(video, [*moments, *chosen_brief_moments, duration], target_dir)


def choose_scene_moments(video: Path, duration: float) -> list[float]:
    cuts = find_scene_cuts(video)
    moments = pick_moments(cuts, duration)
    return pick_evenly(moments, MAX_FRAMES)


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


def find_picture_changes(video: Path) -> list[float]:
    drop_unchanged = (
        f"mpdecimate=hi={LARGEST_BLOCK_DIFFERENCE}:lo={CHANGED_BLOCK_DIFFERENCE}:frac={CHANGED_PICTURE_SHARE}"
    )
    checks = f"fps={CHANGE_CHECKS_PER_SECOND}:start_time=0"
    return run_filter(video, f"{checks},{FIT_FILTER},{drop_unchanged},showinfo", ["-f", "null", "-"])


def pick_brief_moments(changes: list[float], duration: float, known_moments: list[float]) -> list[float]:
    return [
        end - SECONDS_BEFORE_STILL_END
        for start, end in pairwise([*changes, duration])
        if end - start >= MIN_STILL_SECONDS and not any(start <= moment < end for moment in known_moments)
    ]


def pick_evenly(moments: list[float], limit: int) -> list[float]:
    if len(moments) <= limit:
        return moments

    step = (len(moments) - 1) / (limit - 1)
    return [moments[round(index * step)] for index in range(limit)]


def save_frames(video: Path, moments: list[float], target_dir: Path) -> list[Frame]:
    target_dir.mkdir()
    numbers = {int(moment * FRAMES_PER_SECOND) for moment in moments}
    is_chosen = "+".join(f"eq(n,{number})" for number in sorted(numbers))
    steady = f"fps={FRAMES_PER_SECOND}:start_time=0,tpad=stop_mode=clone:stop_duration={max(moments) + 1:.1f}"
    output = ["-fps_mode", "vfr", "-q:v", "3", str(target_dir / "%04d.jpg")]
    times = run_filter(video, f"{steady},select='{is_chosen}',{FIT_FILTER},mpdecimate,showinfo", output)

    paths = sorted(target_dir.glob("*.jpg"))
    return [Frame(path, seconds) for path, seconds in zip(paths, times, strict=True)]


def run_filter(video: Path, video_filter: str, output: list[str]) -> list[float]:
    command = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-map", "0:v:0", "-vf", video_filter, *output]
    result = subprocess.run(command, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg could not read the frames:\n{result.stderr}")

    return [float(seconds) for seconds in FRAME_TIME_REGEX.findall(result.stderr)]
