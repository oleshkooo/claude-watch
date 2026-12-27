from dataclasses import replace
from pathlib import Path

from download import Video
from frames import Frame
from report import format_report, format_time
from transcript import Segment, Span, Transcript

VIDEO = Video(Path("video.mp4"), "https://example.com/1", "Title", "Author", "Caption", 75.5, [])


def test_lists_details_frames_and_speech_with_times():
    transcript = Transcript("uk", 0.98, [Segment(61.0, 64.2, "Привіт", is_unsure=False), Segment(65.0, 66.0, "Ла", is_unsure=True)], [Span(70.0, 72.0)])

    report = format_report(VIDEO, [Frame(Path("0001.jpg"), 3.0)], transcript)

    assert "- Author: Author" in report
    assert "- [00:03.0] 0001.jpg" in report
    assert "Language: uk (98%)" in report
    assert "- [01:01.0 - 01:04.2] Привіт\n- [01:05.0 - 01:06.0] Ла (unsure)\n- [01:10.0 - 01:12.0] (speech not recognized)" in report


def test_tells_silence_missing_sound_and_unrecognized_speech_apart():
    silent = Transcript(None, None, [], [])
    unreadable = Transcript(None, None, [], [], is_sound_readable=False)
    unrecognized = Transcript("uk", 0.5, [], [Span(0, 5)])

    assert "No speech found." in format_report(VIDEO, [], silent)
    assert "ffmpeg cannot read it" in format_report(VIDEO, [], unreadable)
    assert "not transcribed: 1.\n\nNo speech found." in format_report(VIDEO, [], replace(silent, skipped_track_count=1))
    assert "The file has no sound." in format_report(VIDEO, [], None)
    assert "No speech found." not in format_report(VIDEO, [], unrecognized)


def test_rounds_a_time_up_to_the_next_minute():
    assert format_time(59.97) == "01:00.0"


def test_lists_the_slides_of_a_photo_post_in_order():
    photo_post = replace(VIDEO, slides=[Path("01.jpg"), Path("02.jpg")])

    report = format_report(photo_post, [], None)

    assert "## Slides\n\n1. 01.jpg\n2. 02.jpg" in report
    assert "## Frames" not in report


def test_says_that_the_site_gave_no_sound_for_a_photo_post():
    photo_post = replace(VIDEO, path=None, duration_seconds=None, slides=[Path("01.jpg")])

    report = format_report(photo_post, [], None)

    assert "1. 01.jpg" in report
    assert "The site gave no sound for this post." in report
    assert "Duration" not in report


def test_names_the_time_of_a_brief_change_that_has_no_frame():
    assert "- [00:04.0] brief change, no frame saved" in format_report(VIDEO, [Frame(None, 4.0)], None)
