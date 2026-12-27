import subprocess
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from media import FRAMES_PER_SECOND, KEEP_ONE_FILTER_GRAPH, STEADY_FILTER

FRAMES_PER_CHECK = 2
MIN_STILL_FRAMES = round(0.6 * FRAMES_PER_SECOND)
CANVAS_SIDE = 1024
BLOCKS_PER_SIDE = 128
BLOCK_GRID = (BLOCKS_PER_SIDE, BLOCKS_PER_SIDE)
BLOCK_COUNT = BLOCKS_PER_SIDE * BLOCKS_PER_SIDE
BRIGHTNESS_SIZE = CANVAS_SIDE * CANVAS_SIDE
COLOR_SIZE = BRIGHTNESS_SIZE // 4
CHANGED_BLOCK_DIFFERENCE = 12
MIN_CHANGED_BLOCKS = 10
MIN_BUSY_CHANGES = 4
CHECKS_PER_CALM_CHANGE = 10


def find_brief_frames(video: Path, known_frames: list[int]) -> list[int]:
    change_starts = np.zeros(BLOCK_GRID, dtype=int)
    previous_changes = np.zeros(BLOCK_GRID, dtype=bool)
    packed_changes = []
    for changes in find_block_changes(video):
        change_starts += changes & ~previous_changes
        previous_changes = changes
        packed_changes.append(np.packbits(changes))

    is_calm = change_starts <= max(MIN_BUSY_CHANGES, len(packed_changes) / CHECKS_PER_CALM_CHANGE)
    calm_changes = (unpack_blocks(packed) & is_calm for packed in packed_changes)
    return pick_brief_frames(calm_changes, known_frames)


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
    fit = f"scale={CANVAS_SIDE}:{CANVAS_SIDE}:force_original_aspect_ratio=decrease,pad={CANVAS_SIDE}:{CANVAS_SIDE}"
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


def unpack_blocks(packed: np.ndarray) -> np.ndarray:
    return np.unpackbits(packed).reshape(BLOCK_GRID).astype(bool)


def pick_brief_frames(changes: Iterator[np.ndarray], known_frames: list[int]) -> list[int]:
    brief_frames = []
    still_since = np.zeros(BLOCK_GRID, dtype=int)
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
