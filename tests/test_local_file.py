import subprocess

import pytest

from local_file import UnreadableFile, open_file
from watch import is_link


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
    unknown_codec = tmp_path / "unknown.mkv"
    source = ["-f", "lavfi", "-i", "color=white:size=320x240:duration=1", "-c:v", "libx264"]
    subprocess.run(["ffmpeg", "-v", "error", *source, unknown_codec], check=True)
    unknown_codec.write_bytes(unknown_codec.read_bytes().replace(b"V_MPEG4/ISO/AVC", b"V_XXXXX/XXX/XXX"))
    with pytest.raises(UnreadableFile, match="cannot decode the picture"):
        open_file(str(unknown_codec))
    with pytest.raises(UnreadableFile, match="No such file"):
        open_file(str(tmp_path / "missing.mp4"))


def test_tells_a_file_in_a_folder_with_a_dot_from_a_link_without_a_scheme(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "recordings.v2").mkdir()

    assert not is_link("recordings.v2/mistyped.mp4")
    assert is_link("example.com/video/1")
