import pytest
from yt_dlp.extractor.tiktok import TikTokIE
from yt_dlp.utils import ExtractorError

from tiktok import TikTokPostIE, drop_added_music, find_slide_urls

COMPLETE = {"format_id": "h264", "vcodec": "h264", "acodec": "aac"}
SILENT = {"format_id": "bytevc1", "vcodec": "h265", "acodec": "none"}
MUSIC = {"format_id": "audio", "vcodec": "none", "acodec": "aac"}
ADDED_MUSIC = {"music": {"original": False}}
ORIGINAL_SOUND = {"music": {"original": True}}


def test_opens_photo_links_as_well_as_video_links():
    assert TikTokPostIE.suitable("https://www.tiktok.com/@someone/photo/123")
    assert TikTokPostIE.suitable("https://www.tiktok.com/@someone/video/123")


def test_finds_slides_only_in_a_photo_post():
    slide = {"imageURL": {"urlList": ["https://example.com/1.jpeg", "https://example.com/spare.jpeg"]}}

    assert find_slide_urls({"imagePost": {"images": [slide]}}) == ["https://example.com/1.jpeg"]
    assert find_slide_urls({"video": {}}) == []


def test_drops_added_music_but_keeps_the_only_sound_of_a_post():
    assert drop_added_music([SILENT, COMPLETE, MUSIC], ADDED_MUSIC) == [SILENT, COMPLETE]
    assert drop_added_music([SILENT, COMPLETE, MUSIC], ORIGINAL_SOUND) == [SILENT, COMPLETE]
    assert drop_added_music([SILENT, MUSIC], ADDED_MUSIC) == [SILENT]
    assert drop_added_music([SILENT, MUSIC], ORIGINAL_SOUND) == [SILENT, MUSIC]
    assert drop_added_music([MUSIC], ADDED_MUSIC) == [MUSIC]


@pytest.mark.parametrize("status, reason", [
    (10204, "may be removed"),
    (10216, "is private"),
    (10222, "is private"),
    (10231, "only after login"),
    (10999, "status 10999"),
])
def test_says_why_tiktok_refuses_a_post(monkeypatch, status, reason):
    monkeypatch.setattr(TikTokIE, "_extract_web_data_and_status", lambda *_: ({}, status))

    with pytest.raises(ExtractorError, match=reason):
        TikTokPostIE()._extract_web_data_and_status("https://www.tiktok.com/@someone/video/123", "123")


def test_gives_the_same_message_for_every_login_wall():
    with pytest.raises(ExtractorError) as raised:
        TikTokPostIE().raise_login_required("Log in for access")

    assert raised.value.orig_msg == "TikTok shows this post only after login"
