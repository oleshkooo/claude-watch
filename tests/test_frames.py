import subprocess
from pathlib import Path

import pytest

from frames import extract_frames, pick_evenly, pick_moments


def given_video(path: Path, *colors_with_seconds: tuple[str, int]) -> Path:
    inputs = [
        argument
        for color, seconds in colors_with_seconds
        for argument in ("-f", "lavfi", "-i", f"color={color}:size=360x640:rate=10:duration={seconds}")
    ]
    joined = f"concat=n={len(colors_with_seconds)}"
    subprocess.run(["ffmpeg", "-v", "error", *inputs, "-filter_complex", joined, str(path)], check=True)
    return path


def test_keeps_one_frame_per_scene_and_drops_repeats(tmp_path):
    video = given_video(tmp_path / "video.mp4", ("red", 7), ("blue", 2), ("green", 4))

    frames = extract_frames(video, tmp_path / "frames")

    assert [frame.seconds for frame in frames] == pytest.approx([2.1, 8.8, 10.8], abs=0.15)
    assert all(frame.path.exists() for frame in frames)


def test_thins_out_a_long_list_from_first_to_last():
    assert pick_evenly(list(range(100)), 4) == [0, 33, 66, 99]


def test_looks_at_the_end_of_a_scene_when_its_text_is_complete():
    assert pick_moments([1.0, 2.0], 8.0) == pytest.approx([0.8, 1.8, 4.8, 7.8])
