import subprocess

import pytest

from local_file import UnreadableFile, open_file


def test_opens_a_recording_that_states_no_duration(tmp_path):
    recording = tmp_path / "recording.webm"
    source = ["-f", "lavfi", "-i", "color=white:size=320x240:rate=10:duration=4"]
    streamed = subprocess.run(["ffmpeg", "-v", "error", *source, "-f", "webm", "-"], check=True, stdout=subprocess.PIPE)
    recording.write_bytes(streamed.stdout)

    video = open_file(str(recording))

    assert video.title == "recording.webm"
    assert video.duration_seconds == pytest.approx(4, abs=0.15)


def test_says_why_a_file_does_not_open(tmp_path):
    note = tmp_path / "note.txt"
    note.write_text("not a video")

    with pytest.raises(UnreadableFile, match="not a video"):
        open_file(str(note))
    with pytest.raises(UnreadableFile, match="No such file"):
        open_file(str(tmp_path / "missing.mp4"))
