import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import transcript
from transcript import SAMPLE_RATE, Span, Tracks, decode_audio, pick_tracks, transcribe


class ScriptedModel:
    def __init__(self, passes):
        self.passes = iter(passes)

    def transcribe(self, audio, **options):
        lines = [build_line(*line) for line in next(self.passes)]
        return iter(lines), SimpleNamespace(language="uk", language_probability=0.99)


def build_line(start, end, text, word_probabilities=(0.99,)):
    words = [SimpleNamespace(probability=probability) for probability in word_probabilities]
    return SimpleNamespace(start=start, end=end, text=text, words=words)


def given_recording(monkeypatch, seconds, speech, passes):
    monkeypatch.setattr(transcript, "has_stream", lambda *_: True)
    monkeypatch.setattr(transcript, "pick_tracks", lambda _: Tracks([0], skipped_count=0))
    monkeypatch.setattr(transcript, "decode_audio", lambda *_: np.zeros(seconds * SAMPLE_RATE))
    monkeypatch.setattr(transcript, "find_speech", lambda _: speech)
    monkeypatch.setattr(transcript, "WhisperModel", lambda *_, **__: ScriptedModel(passes))


def test_fills_in_skipped_speech_until_none_is_left(monkeypatch):
    first_pass = [(5, 10, "two")]
    after_two = [(0, 10, "three"), (20, 30, "five")]
    given_recording(monkeypatch, 40, [Span(0, 40)], [first_pass, [(0, 5, "one")], after_two, [(0, 10, "four")]])

    result = transcribe(Path("video.mp4"), "any", None)

    assert [(line.start_seconds, line.text) for line in result.segments] == [
        (0, "one"), (5, "two"), (10, "three"), (20, "four"), (30, "five"),
    ]
    assert result.unrecognized == []


def test_keeps_the_other_lines_and_the_gap_when_it_gives_no_words(monkeypatch):
    given_recording(monkeypatch, 30, [Span(0, 10), Span(15, 17), Span(20, 30)], [[(0, 10, "one"), (20, 30, "two")], []])

    result = transcribe(Path("video.mp4"), "any", None)

    assert [line.text for line in result.segments] == ["one", "two"]
    assert result.unrecognized == [Span(15, 17)]


def test_stops_retrying_a_gap_that_fills_too_slowly(monkeypatch):
    given_recording(monkeypatch, 60, [Span(0, 60)], [[(0, 1, "la")]] * 4)

    assert transcribe(Path("video.mp4"), "any", None).unrecognized == [Span(4, 60)]


def test_leaves_a_silent_pause_alone(monkeypatch):
    only_pass = [(0, 10, "one"), (15, 20, "two")]
    given_recording(monkeypatch, 20, [Span(0, 10), Span(15, 20)], [only_pass])

    result = transcribe(Path("video.mp4"), "any", None)

    assert [line.text for line in result.segments] == ["one", "two"]


def test_keeps_a_phrase_shorter_than_a_second(monkeypatch):
    given_recording(monkeypatch, 10, [Span(3, 3.7)], [[(3, 3.7, "wait, what")]])

    assert [line.text for line in transcribe(Path("video.mp4"), "any", None).segments] == ["wait, what"]


def test_reports_a_short_phrase_that_gave_no_words(monkeypatch):
    given_recording(monkeypatch, 10, [Span(3, 3.7)], [[]])

    assert transcribe(Path("video.mp4"), "any", None).unrecognized == [Span(3, 3.7)]


def test_writes_nothing_when_the_sound_holds_no_speech(monkeypatch):
    given_recording(monkeypatch, 30, [], [[(0, 1, "invented")]])

    assert transcribe(Path("video.mp4"), "any", None).segments == []


def test_marks_only_the_line_whose_words_are_doubtful(monkeypatch):
    only_pass = [(0, 5, "clear", (0.99, 0.95)), (5, 10, "sung", (0.9, 0.6))]
    given_recording(monkeypatch, 10, [Span(0, 10)], [only_pass])

    assert [line.is_unsure for line in transcribe(Path("video.mp4"), "any", None).segments] == [False, True]


def test_hears_every_track_at_the_time_it_plays(tmp_path):
    recording = tmp_path / "recording.mkv"
    system_sound = ["-f", "lavfi", "-i", "anullsrc=duration=5"]
    late_microphone = ["-itsoffset", "2", "-f", "lavfi", "-i", "sine=duration=1"]
    subprocess.run(["ffmpeg", "-v", "error", *system_sound, *late_microphone, "-map", "0", "-map", "1", recording], check=True)

    tracks = pick_tracks(recording)
    audio = decode_audio(recording, tracks.chosen)

    heard_seconds = np.flatnonzero(np.abs(audio) > 0.01) / SAMPLE_RATE
    assert [heard_seconds[0], heard_seconds[-1]] == pytest.approx([2, 3], abs=0.1)


def test_hears_only_the_first_of_several_translations(tmp_path):
    film = tmp_path / "film.mkv"
    voices = ["-f", "lavfi", "-i", "sine=duration=1", "-f", "lavfi", "-i", "sine=duration=1"]
    languages = ["-metadata:s:a:0", "language=eng", "-metadata:s:a:1", "language=ukr"]
    subprocess.run(["ffmpeg", "-v", "error", *voices, "-map", "0", "-map", "1", *languages, film], check=True)

    assert pick_tracks(film) == Tracks([0], skipped_count=1)


def test_counts_a_track_of_a_transport_stream_once(tmp_path):
    recording = tmp_path / "recording.ts"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", recording], check=True)

    assert pick_tracks(recording) == Tracks([0], skipped_count=0)


def test_leaves_out_a_track_that_does_not_decode(tmp_path):
    recording = tmp_path / "recording.mkv"
    sounds = ["-f", "lavfi", "-i", "sine=duration=1", "-f", "lavfi", "-i", "sine=duration=1"]
    codecs = ["-c:a:0", "flac", "-c:a:1", "libvorbis"]
    subprocess.run(["ffmpeg", "-v", "error", *sounds, "-map", "0", "-map", "1", *codecs, recording], check=True)
    recording.write_bytes(recording.read_bytes().replace(b"A_VORBIS", b"A_XXXXXX"))

    assert pick_tracks(recording) == Tracks([0], skipped_count=1)
