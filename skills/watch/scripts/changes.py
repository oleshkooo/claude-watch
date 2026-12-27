import subprocess
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from media import FRAMES_PER_SECOND, KEEP_ONE_FILTER_GRAPH, STEADY_FILTER

FRAMES_PER_CHECK = 2
MIN_STILL_FRAMES = round(0.6 * FRAMES_PER_SECOND)
CANVAS_SIDE = 1024
BLOCK_SIDE = 8
BLOCKS_PER_SIDE = CANVAS_SIDE // BLOCK_SIDE
CHANGED_BLOCK_DIFFERENCE = 12
MIN_CHANGED_BLOCKS = 10
MIN_BUSY_CHANGES = 4
CHECKS_PER_CALM_CHANGE = 10


def find_brief_frames(video: Path, known_frames: list[int]) -> list[int]:
    changes = find_changed_blocks(video)
    change_starts = changes[1:] & ~changes[:-1]
    is_calm = change_starts.sum(axis=0) <= max(MIN_BUSY_CHANGES, len(changes) / CHECKS_PER_CALM_CHANGE)
    return pick_brief_frames(changes & is_calm, known_frames)


def find_changed_blocks(video: Path) -> np.ndarray:
    changes = []
    reference = None
    for canvas in read_canvases(video):
        if reference is None:
            reference = canvas
        has_changed = measure_block_differences(canvas, reference) > CHANGED_BLOCK_DIFFERENCE
        changes.append(has_changed)
        if not has_changed.any():
            continue

        changed_pixels = has_changed.repeat(BLOCK_SIDE, axis=0).repeat(BLOCK_SIDE, axis=1)
        reference = np.where(changed_pixels, canvas, reference)
    return np.array(changes, dtype=bool).reshape(-1, BLOCKS_PER_SIDE, BLOCKS_PER_SIDE)


def pick_brief_frames(changes: np.ndarray, known_frames: list[int]) -> list[int]:
    brief_frames = []
    still_since = np.zeros(changes.shape[1:], dtype=int)
    for check, has_changed in enumerate(changes):
        frame = check * FRAMES_PER_CHECK
        last_still_frame = frame - FRAMES_PER_CHECK
        seen_frames = [seen for seen in [*known_frames, *brief_frames] if seen <= last_still_frame]
        was_still = frame - still_since >= MIN_STILL_FRAMES
        was_missed = has_changed & was_still & (still_since > max(seen_frames, default=-1))
        if np.count_nonzero(was_missed) >= MIN_CHANGED_BLOCKS:
            brief_frames.append(last_still_frame)
        still_since[has_changed] = frame
    return brief_frames


def read_canvases(video: Path) -> Iterator[np.ndarray]:
    fit = f"scale={CANVAS_SIDE}:{CANVAS_SIDE}:force_original_aspect_ratio=decrease,pad={CANVAS_SIDE}:{CANVAS_SIDE}"
    checks = f"{STEADY_FILTER},select='not(mod(n,{FRAMES_PER_CHECK}))',{fit},format=gray"
    output = ["-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    command = ["ffmpeg", "-v", "error", *KEEP_ONE_FILTER_GRAPH, "-i", str(video), "-map", "0:v:0", "-vf", checks, *output]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as decoder:
        while pixels := decoder.stdout.read(CANVAS_SIDE * CANVAS_SIDE):
            yield np.frombuffer(pixels, dtype=np.uint8).reshape(CANVAS_SIDE, CANVAS_SIDE).astype(np.int16)
    if decoder.returncode != 0:
        raise RuntimeError("ffmpeg could not read the whole picture to look for brief changes")


def measure_block_differences(canvas: np.ndarray, reference: np.ndarray) -> np.ndarray:
    blocks = np.abs(canvas - reference).reshape(BLOCKS_PER_SIDE, BLOCK_SIDE, BLOCKS_PER_SIDE, BLOCK_SIDE)
    return blocks.mean(axis=(1, 3))
