import subprocess
from bisect import bisect_right
from collections import deque
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from media import FIT_FILTER, FRAMES_PER_SECOND, KEEP_ONE_FILTER_GRAPH, MAX_FRAME_SIDE, STEADY_FILTER

FRAMES_PER_CHECK = 2
MIN_STILL_FRAMES = round(0.6 * FRAMES_PER_SECOND)
CLEARLY_STILL_FRAMES = round(1.4 * FRAMES_PER_SECOND)
BLOCKS_PER_SIDE = 128
BLOCK_GRID = (BLOCKS_PER_SIDE, BLOCKS_PER_SIDE)
BLOCK_COUNT = BLOCKS_PER_SIDE * BLOCKS_PER_SIDE
BRIGHTNESS_SIZE = MAX_FRAME_SIDE * MAX_FRAME_SIDE
COLOR_SIZE = BRIGHTNESS_SIZE // 4
CHANGED_BLOCK_DIFFERENCE = 12
MIN_CHANGED_BLOCKS = 10
MAX_CALM_CHANGES = 4
BUSY_WINDOW_CHECKS = 30


def find_brief_frames(video: Path, known_frames: list[int]) -> list[int]:
    changes = find_block_changes(video)
    changes_with_calm = mark_calm_blocks(changes)
    known_in_order = sorted(known_frames)
    missed_blocks_by_frame = count_missed_blocks(changes_with_calm, known_in_order)
    return sorted(missed_blocks_by_frame, key=missed_blocks_by_frame.get, reverse=True)


def mark_calm_blocks(all_changes: Iterator[np.ndarray]) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    recent_starts = deque(maxlen=BUSY_WINDOW_CHECKS)
    previous_changes = np.zeros(BLOCK_GRID, dtype=bool)
    for changes in all_changes:
        recent_starts.append(changes & ~previous_changes)
        previous_changes = changes
        is_calm = np.sum(recent_starts, axis=0) <= MAX_CALM_CHANGES
        yield changes, is_calm


def find_block_changes(video: Path) -> Iterator[np.ndarray]:
    reference = None
    for planes in read_planes(video):
        if reference is None:
            reference = planes
        differences = [measure_block_differences(*pair) for pair in zip(planes, reference)]
        has_changed = np.max(differences, axis=0) > CHANGED_BLOCK_DIFFERENCE
        if has_changed.any():
            reference = [replace_blocks(old, new, has_changed) for old, new in zip(reference, planes)]
        yield has_changed


def read_planes(video: Path) -> Iterator[list[np.ndarray]]:
    fit = f"{FIT_FILTER},pad={MAX_FRAME_SIDE}:{MAX_FRAME_SIDE}"
    checks = f"{STEADY_FILTER},select='not(mod(n,{FRAMES_PER_CHECK}))',{fit},format=yuv420p"
    source = [*KEEP_ONE_FILTER_GRAPH, "-i", str(video), "-map", "0:v:0"]
    command = ["ffmpeg", "-v", "error", *source, "-vf", checks, "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as decoder:
        while pixels := decoder.stdout.read(BRIGHTNESS_SIZE + 2 * COLOR_SIZE):
            values = np.frombuffer(pixels, dtype=np.uint8).astype(np.int16)
            planes = np.split(values, [BRIGHTNESS_SIZE, BRIGHTNESS_SIZE + COLOR_SIZE])
            yield [split_blocks(plane) for plane in planes]
    if decoder.returncode != 0:
        raise RuntimeError("ffmpeg could not read the whole picture to look for brief changes")


def split_blocks(plane: np.ndarray) -> np.ndarray:
    block_side = round((plane.size / BLOCK_COUNT) ** 0.5)
    return plane.reshape(BLOCKS_PER_SIDE, block_side, BLOCKS_PER_SIDE, block_side)


def measure_block_differences(blocks: np.ndarray, reference: np.ndarray) -> np.ndarray:
    return np.abs(blocks - reference).mean(axis=(1, 3))


def replace_blocks(old: np.ndarray, new: np.ndarray, is_replaced: np.ndarray) -> np.ndarray:
    return np.where(is_replaced[:, None, :, None], new, old)


def count_missed_blocks(
    changes_with_calm: Iterator[tuple[np.ndarray, np.ndarray]], known_frames: list[int]
) -> dict[int, int]:
    missed_blocks_by_frame = {}
    last_brief_frame = -1
    still_since = np.zeros(BLOCK_GRID, dtype=int)
    for check, (has_changed, is_calm) in enumerate(changes_with_calm):
        frame = check * FRAMES_PER_CHECK
        last_still_frame = frame - FRAMES_PER_CHECK
        last_known_frame = max([-1, *known_frames[:bisect_right(known_frames, last_still_frame)][-1:]])
        still_frames = frame - still_since
        was_still = (is_calm & (still_frames >= MIN_STILL_FRAMES)) | (still_frames >= CLEARLY_STILL_FRAMES)
        was_missed = has_changed & was_still & (still_since > max(last_known_frame, last_brief_frame))
        missed_count = np.count_nonzero(was_missed)
        if missed_count >= MIN_CHANGED_BLOCKS:
            missed_blocks_by_frame[last_still_frame] = missed_count
            last_brief_frame = last_still_frame
        still_since[has_changed] = frame
    return missed_blocks_by_frame
