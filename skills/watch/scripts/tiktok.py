from yt_dlp.extractor.tiktok import TikTokIE
from yt_dlp.utils import ExtractorError

LOGIN_REQUIRED_STATUS = 10231
LOGIN_REQUIRED_MESSAGE = "TikTok shows this post only after login"


class TikTokPostIE(TikTokIE):
    IE_NAME = "TikTokPost"
    _VALID_URL = rf"{TikTokIE._VALID_URL}|https?://www\.tiktok\.com/@[\w.-]*/photo/\d+"
    _TESTS = []

    def _real_extract(self, url):
        return super()._real_extract(url.replace("/photo/", "/video/", 1))

    def _extract_web_data_and_status(self, url, video_id, fatal=True):
        post, status = super()._extract_web_data_and_status(url, video_id, fatal)
        if status == LOGIN_REQUIRED_STATUS:
            self.raise_login_required()

        return post, status

    def raise_login_required(self, *_, **__):
        raise ExtractorError(LOGIN_REQUIRED_MESSAGE, expected=True)

    def _parse_aweme_video_web(self, post, *arguments, **options):
        info = super()._parse_aweme_video_web(post, *arguments, **options)
        return {**info, "slide_urls": find_slide_urls(post)}


def find_slide_urls(post: dict) -> list[str]:
    images = post.get("imagePost", {}).get("images", [])
    return [image["imageURL"]["urlList"][0] for image in images]
