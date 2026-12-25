import pytest
from yt_dlp.extractor.tiktok import TikTokIE
from yt_dlp.utils import ExtractorError

from tiktok import TikTokPostIE, find_slide_urls


def test_opens_photo_links_as_well_as_video_links():
    assert TikTokPostIE.suitable("https://www.tiktok.com/@someone/photo/123")
    assert TikTokPostIE.suitable("https://www.tiktok.com/@someone/video/123")


def test_finds_slides_only_in_a_photo_post():
    slide = {"imageURL": {"urlList": ["https://example.com/1.jpeg", "https://example.com/spare.jpeg"]}}

    assert find_slide_urls({"imagePost": {"images": [slide]}}) == ["https://example.com/1.jpeg"]
    assert find_slide_urls({"video": {}}) == []


def test_says_that_a_post_needs_login(monkeypatch):
    monkeypatch.setattr(TikTokIE, "_extract_web_data_and_status", lambda *_: ({}, 10231))

    with pytest.raises(ExtractorError, match="only after login"):
        TikTokPostIE()._extract_web_data_and_status("https://www.tiktok.com/@someone/video/123", "123")
