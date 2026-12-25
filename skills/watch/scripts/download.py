from dataclasses import dataclass
from pathlib import Path

from yt_dlp import YoutubeDL

PREFERRED_RESOLUTION = 720


@dataclass(frozen=True)
class Video:
    path: Path
    url: str
    title: str
    author: str
    description: str
    duration_seconds: float | None


def download_video(url: str, target_dir: Path) -> Video:
    options = {
        "outtmpl": str(target_dir / "video.%(ext)s"),
        "format_sort": [f"res:{PREFERRED_RESOLUTION}"],
        "noplaylist": True,
        "quiet": True,
        "noprogress": True,
        "logtostderr": True,
    }
    with YoutubeDL(options) as downloader:
        info = downloader.extract_info(url)

    return Video(
        path=Path(info["requested_downloads"][0]["filepath"]),
        url=info.get("webpage_url") or url,
        title=info.get("title") or "",
        author=describe_author(info),
        description=info.get("description") or "",
        duration_seconds=info.get("duration"),
    )


def describe_author(info: dict) -> str:
    names = [info.get("channel"), info.get("uploader")]
    return " / ".join(dict.fromkeys(name for name in names if name))
