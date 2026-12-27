import pytest
from yt_dlp.extractor.instagram import InstagramIE
from yt_dlp.utils import ExtractorError

from instagram import InstagramPostIE

REEL = "https://www.instagram.com/reel/abc/"


def given_answer(monkeypatch, answer):
    def answer_or_fail(*_):
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(InstagramIE, "_real_extract", answer_or_fail)


def test_says_that_a_post_is_not_shown_without_offering_cookies(monkeypatch):
    given_answer(monkeypatch, ExtractorError("Instagram sent an empty media response. Use --cookies", expected=True))

    with pytest.raises(ExtractorError) as raised:
        InstagramPostIE()._real_extract(REEL)

    assert "does not show this post here" in raised.value.orig_msg
    assert "cookies" not in raised.value.orig_msg


def test_says_that_a_post_with_several_items_does_not_open(monkeypatch):
    given_answer(monkeypatch, {"_type": "playlist", "entries": []})

    with pytest.raises(ExtractorError, match="several photos or videos"):
        InstagramPostIE()._real_extract(REEL)


@pytest.mark.parametrize("reason, message", [
    ("This content is only available for registered users who follow this account", "is private"),
    ("You have exceeded the rate-limit for accessing posts anonymously", "too many requests"),
    ("Restricted Video: You must be 18", "only after login"),
])
def test_says_why_instagram_asks_for_login(reason, message):
    with pytest.raises(ExtractorError, match=message):
        InstagramPostIE().raise_login_required(reason)


def test_leaves_posts_embedded_in_pages_to_the_original_extractor():
    page = '<blockquote class="instagram-media" data-instgrm-permalink="https://www.instagram.com/reel/abc/"></blockquote>'

    assert list(InstagramPostIE._extract_embed_urls("https://example.com", page)) == []
