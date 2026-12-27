from yt_dlp.extractor.tiktok import TikTokIE
from yt_dlp.utils import ExtractorError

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
        formats = drop_added_music(info["formats"] or [], post)
        return {**info, "formats": formats, "slide_urls": find_slide_urls(post)}


def drop_added_music(formats: list[dict], post: dict) -> list[dict]:
    videos = [each for each in formats if each["vcodec"] != "none"]
    has_video_with_sound = any(video["acodec"] != "none" for video in videos)
    is_original_sound = (post.get("music") or {}).get("original", False)
    if is_original_sound and not has_video_with_sound:
        return formats

    return videos or formats


def find_slide_urls(post: dict) -> list[str]:
    images = post.get("imagePost", {}).get("images", [])
    return [image["imageURL"]["urlList"][0] for image in images]
