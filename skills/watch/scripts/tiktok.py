from yt_dlp.extractor.tiktok import TikTokIE
from yt_dlp.utils import ExtractorError

UNPLAYABLE_CODEC = "bytevc2"
LOGIN_REQUIRED_MESSAGE = "TikTok shows this post only after login"
PRIVATE_MESSAGE = "This TikTok post or its account is private"
UNAVAILABLE_MESSAGE = "TikTok does not show this post here: it may be removed, or closed to this region or network"
REFUSAL_MESSAGES = {
    10204: UNAVAILABLE_MESSAGE,
    10216: PRIVATE_MESSAGE,
    10222: PRIVATE_MESSAGE,
    10231: LOGIN_REQUIRED_MESSAGE,
}


class TikTokPostIE(TikTokIE):
    IE_NAME = "TikTokPost"
    _VALID_URL = rf"{TikTokIE._VALID_URL}|https?://www\.tiktok\.com/@[\w.-]*/photo/\d+"
    _TESTS = []

    def _real_extract(self, url):
        return super()._real_extract(url.replace("/photo/", "/video/", 1))

    def _extract_web_data_and_status(self, url, video_id, fatal=True):
        post, status = super()._extract_web_data_and_status(url, video_id, fatal)
        if status:
            message = REFUSAL_MESSAGES.get(status, f"TikTok refuses to show this post, status {status}")
            raise ExtractorError(message, expected=True)

        return post, status

    def raise_login_required(self, *_, **__):
        raise ExtractorError(LOGIN_REQUIRED_MESSAGE, expected=True)

    def _parse_aweme_video_web(self, post, *arguments, **options):
        info = super()._parse_aweme_video_web(post, *arguments, **options)
        formats = drop_music_track(info["formats"] or [])
        return {**info, "formats": formats, "slide_urls": find_slide_urls(post)}


def drop_music_track(formats: list[dict]) -> list[dict]:
    videos = [each for each in formats if each["vcodec"] != "none"]
    has_own_sound = any(plays_with_sound(video) for video in videos)
    return videos if has_own_sound else formats


def plays_with_sound(video: dict) -> bool:
    may_be_dead = video.get("__needs_testing", False)
    return video["acodec"] != "none" and video["vcodec"] != UNPLAYABLE_CODEC and not may_be_dead


def find_slide_urls(post: dict) -> list[str]:
    images = post.get("imagePost", {}).get("images", [])
    return [image["imageURL"]["urlList"][0] for image in images]
