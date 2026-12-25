from pathlib import Path
from types import SimpleNamespace

import numpy as np

import transcript
from transcript import SAMPLE_RATE, Span, transcribe


class ScriptedModel:
    def __init__(self, passes):
        self.passes = iter(passes)

    def transcribe(self, audio, **options):
        lines = [SimpleNamespace(start=start, end=end, text=text, avg_logprob=-0.1) for start, end, text in next(self.passes)]
        return iter(lines), SimpleNamespace(language="uk", language_probability=0.99)


def given_recording(monkeypatch, seconds, speech, passes):
    monkeypatch.setattr(transcript, "has_stream", lambda *_: True)
    monkeypatch.setattr(transcript, "decode_audio", lambda _: np.zeros(seconds * SAMPLE_RATE))
    monkeypatch.setattr(transcript, "find_speech", lambda _: speech)
    monkeypatch.setattr(transcript, "WhisperModel", lambda *_, **__: ScriptedModel(passes))


def test_resumes_where_the_model_skipped_speech(monkeypatch):
    first_pass = [(0, 27, "one"), (30, 36, "cut off")]
    second_pass = [(0, 4, "two"), (4, 9, "three")]
    given_recording(monkeypatch, 36, [Span(0, 36)], [first_pass, second_pass])

    result = transcribe(Path("video.mp4"), "any", None)

    assert [(line.start_seconds, line.text) for line in result.segments] == [(0, "one"), (27, "two"), (31, "three")]


def test_leaves_a_silent_pause_alone(monkeypatch):
    only_pass = [(0, 10, "one"), (15, 20, "two")]
    given_recording(monkeypatch, 20, [Span(0, 10), Span(15, 20)], [only_pass])

    result = transcribe(Path("video.mp4"), "any", None)

    assert [line.text for line in result.segments] == ["one", "two"]


def test_writes_nothing_when_the_sound_holds_less_than_a_second_of_speech(monkeypatch):
    given_recording(monkeypatch, 30, [Span(0.2, 0.5)], [[(0, 1, "invented")]])

    assert transcribe(Path("video.mp4"), "any", None).segments == []
