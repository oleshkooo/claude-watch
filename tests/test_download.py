import pytest
from yt_dlp.networking.exceptions import RequestError

from download import OneVideoDownloader, SeveralVideos, SlideRefused, save_slides


def test_opens_a_photo_post_that_has_no_sound():
    post = {"id": "1", "title": "Post", "formats": [], "slide_urls": ["https://example.com/1.jpeg"]}

    with OneVideoDownloader({"quiet": True}, auto_init=False) as downloader:
        assert downloader.process_ie_result(post)["slide_urls"] == ["https://example.com/1.jpeg"]


def test_names_the_host_that_refuses_a_slide(monkeypatch, tmp_path):
    def refuse(*_):
        raise RequestError("Tunnel connection failed: 403 Forbidden")

    monkeypatch.setattr(OneVideoDownloader, "urlopen", refuse)

    with OneVideoDownloader({"quiet": True}, auto_init=False) as downloader:
        with pytest.raises(SlideRefused, match="slides.example.com: Tunnel connection failed: 403"):
            save_slides(downloader, ["https://slides.example.com/1.jpeg"], tmp_path / "slides")


def test_refuses_a_link_to_several_videos_before_opening_any():
    def open_videos():
        pytest.fail("opened a video of the playlist")
        yield

    with OneVideoDownloader({"quiet": True}, auto_init=False) as downloader:
        with pytest.raises(SeveralVideos):
            downloader.process_ie_result({"_type": "playlist", "id": "1", "entries": open_videos()})
