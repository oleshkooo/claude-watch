from dataclasses import replace
from pathlib import Path

from download import Video
from frames import Frame
from report import format_report
from transcript import Segment, Transcript

VIDEO = Video(Path("video.mp4"), "https://example.com/1", "Title", "Author", "Caption", 75.5, [])


def test_lists_details_frames_and_speech_with_times():
    transcript = Transcript("uk", 0.98, [Segment(61.0, 64.2, "Привіт", is_unsure=False), Segment(65.0, 66.0, "Ла", is_unsure=True)])

    report = format_report(VIDEO, [Frame(Path("0001.jpg"), 3.0)], transcript)

    assert "- Author: Author" in report
    assert "- [00:03.0] 0001.jpg" in report
    assert "Language: uk (98%)" in report
    assert "- [01:01.0 - 01:04.2] Привіт\n- [01:05.0 - 01:06.0] Ла (unsure)" in report


def test_tells_silence_missing_sound_and_unclear_speech_apart():
    silent = Transcript(None, None, [])
    unclear = Transcript("uk", 0.5, [])

    assert "No speech found." in format_report(VIDEO, [], silent)
    assert "The file has no sound." in format_report(VIDEO, [], None)
    assert "no words were recognized" in format_report(VIDEO, [], unclear)


def test_lists_the_slides_of_a_photo_post_in_order():
    photo_post = replace(VIDEO, slides=[Path("01.jpg"), Path("02.jpg")])

    report = format_report(photo_post, [], None)

    assert "## Slides\n\n1. 01.jpg\n2. 02.jpg" in report
    assert "## Frames" not in report
