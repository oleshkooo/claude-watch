import subprocess
from pathlib import Path

import pytest

from frames import extract_frames, extract_recording_frames, pick_evenly, pick_moments


def given_video(path: Path, *colors_with_seconds: tuple[str, int]) -> Path:
    inputs = [
        argument
        for color, seconds in colors_with_seconds
        for argument in ("-f", "lavfi", "-i", f"color={color}:size=360x640:rate=10:duration={seconds}")
    ]
    joined = f"concat=n={len(colors_with_seconds)}"
    subprocess.run(["ffmpeg", "-v", "error", *inputs, "-filter_complex", joined, str(path)], check=True)
    return path


def given_recording_with_message(path: Path, start: float, end: float) -> Path:
    screen = "color=white:size=1280x720:rate=10:duration=9"
    message = f"drawbox=x=900:y=40:w=340:h=60:color=red:t=fill:enable='between(t,{start},{end})'"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", screen, "-vf", message, str(path)], check=True)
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


def test_catches_a_message_between_two_frames_while_something_else_keeps_moving(tmp_path):
    still = given_recording_with_message(tmp_path / "still.mp4", start=3.5, end=4.9)
    recording = tmp_path / "recording.mp4"
    moving_corner = ["-f", "lavfi", "-i", "testsrc2=size=160x120:rate=10:duration=9"]
    in_corner = ["-filter_complex", "[0][1]overlay=x=0:y=600"]
    subprocess.run(["ffmpeg", "-v", "error", "-i", still, *moving_corner, *in_corner, recording], check=True)

    frames = extract_recording_frames(recording, tmp_path / "frames")

    assert [frame.seconds for frame in frames] == pytest.approx([2.8, 4.8, 5.8, 8.8, 9.0], abs=0.15)


def test_shows_the_last_state_of_a_recording_that_stores_only_changes(tmp_path):
    steady = given_recording_with_message(tmp_path / "steady.mp4", start=6, end=9)
    recording = tmp_path / "recording.mkv"
    only_changes = "select='eq(n,0)+eq(n,60)'"
    subprocess.run(["ffmpeg", "-v", "error", "-i", steady, "-vf", only_changes, "-fps_mode", "vfr", recording], check=True)

    frames = extract_recording_frames(recording, tmp_path / "frames")

    assert [frame.seconds for frame in frames][-1] == pytest.approx(6, abs=0.15)
    assert len(frames) == 2
