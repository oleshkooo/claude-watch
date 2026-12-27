from yt_dlp.extractor.instagram import InstagramIE
from yt_dlp.utils import ExtractorError

LOGIN_REQUIRED_MESSAGE = "Instagram shows this post only after login"
FOLLOWERS_ONLY_MESSAGE = "This Instagram post or its account is private"
TOO_MANY_REQUESTS_MESSAGE = "Instagram asks for login here, likely after too many requests from this network; try again later"
UNAVAILABLE_MESSAGE = "Instagram does not show this post here: it may be removed, private or shown only after login"
SEVERAL_ITEMS_MESSAGE = "This Instagram post holds several photos or videos; only reels and posts with one video open"
EMPTY_RESPONSE_SIGN = "empty media response"
MESSAGES_BY_LOGIN_REASON = {
    "who follow this account": FOLLOWERS_ONLY_MESSAGE,
    "exceeded the rate-limit": TOO_MANY_REQUESTS_MESSAGE,
}


class InstagramPostIE(InstagramIE):
    IE_NAME = "InstagramPost"
    _TESTS = []
    _EMBED_REGEX = []

    def _real_extract(self, url):
        try:
            info = super()._real_extract(url)
        except ExtractorError as error:
            if EMPTY_RESPONSE_SIGN not in error.orig_msg:
                raise
            raise ExtractorError(UNAVAILABLE_MESSAGE, expected=True) from error

        if info.get("_type") == "playlist":
            raise ExtractorError(SEVERAL_ITEMS_MESSAGE, expected=True)

        return info

    @classmethod
    def _extract_embed_urls(cls, *_):
        return []

    def raise_login_required(self, reason="", *_, **__):
        messages = [message for sign, message in MESSAGES_BY_LOGIN_REASON.items() if sign in reason]
        raise ExtractorError(next(iter(messages), LOGIN_REQUIRED_MESSAGE), expected=True)
