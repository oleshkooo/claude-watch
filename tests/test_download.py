import pytest

from download import OneVideoDownloader, SeveralVideos


def test_refuses_a_link_to_several_videos_before_opening_any():
    def open_videos():
        pytest.fail("opened a video of the playlist")
        yield

    with OneVideoDownloader({"quiet": True}, auto_init=False) as downloader:
        with pytest.raises(SeveralVideos):
            downloader.process_ie_result({"_type": "playlist", "id": "1", "entries": open_videos()})
