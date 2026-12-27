from dataclasses import dataclass
from pathlib import Path

from yt_dlp import YoutubeDL

from instagram import InstagramPostIE
from media import read_duration
from tiktok import TikTokPostIE

PREFERRED_RESOLUTION = 720
SEVERAL_VIDEOS_TYPES = {"playlist", "multi_video"}


class SeveralVideos(Exception):
    pass


@dataclass(frozen=True)
class Video:
    path: Path | None
    source: str
    title: str
    author: str
    description: str
    duration_seconds: float | None
    slides: list[Path]


class OneVideoDownloader(YoutubeDL):
    def process_ie_result(self, ie_result, *args, **options):
        if ie_result.get("_type") in SEVERAL_VIDEOS_TYPES:
            raise SeveralVideos("This link leads to several videos, send a link to one of them")

        return super().process_ie_result(ie_result, *args, **options)

    def process_video_result(self, info, *args, **options):
        is_silent_photo_post = info.get("slide_urls") and not info.get("formats")
        if is_silent_photo_post:
            return info

        return super().process_video_result(info, *args, **options)


def download_video(url: str, target_dir: Path) -> Video:
    options = {
        "outtmpl": str(target_dir / "video.%(ext)s"),
        "format_sort": [f"res:{PREFERRED_RESOLUTION}"],
        "noplaylist": True,
        "quiet": True,
        "noprogress": True,
        "logtostderr": True,
    }
    with OneVideoDownloader(options, auto_init=False) as downloader:
        downloader.add_info_extractor(TikTokPostIE())
        downloader.add_info_extractor(InstagramPostIE())
        downloader.add_default_info_extractors()
        info = downloader.extract_info(url)
        slides = save_slides(downloader, info.get("slide_urls", []), target_dir / "slides")

    downloads = info.get("requested_downloads")
    path = Path(downloads[0]["filepath"]) if downloads else None
    return Video(
        path=path,
        source=info.get("webpage_url") or url,
        title=info.get("title") or "",
        author=describe_author(info),
        description=info.get("description") or "",
        duration_seconds=read_duration(path) if path else None,
        slides=slides,
    )


def save_slides(downloader: YoutubeDL, urls: list[str], target_dir: Path) -> list[Path]:
    target_dir.mkdir()
    slides = []
    for number, url in enumerate(urls, start=1):
        slide = target_dir / f"{number:02d}.jpg"
        slide.write_bytes(downloader.urlopen(url).read())
        slides.append(slide)
    return slides


def describe_author(info: dict) -> str:
    names = [info.get("channel"), info.get("uploader")]
    return " / ".join(dict.fromkeys(name for name in names if name))
