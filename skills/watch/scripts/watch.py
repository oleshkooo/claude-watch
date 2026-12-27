# /// script
# requires-python = ">=3.10"
# dependencies = ["faster-whisper>=1.2.1", "yt-dlp[default,curl-cffi]"]
# ///
import argparse
import re
import sys
import tempfile
from pathlib import Path

from yt_dlp.utils import DownloadError

from download import download_video
from frames import extract_frames, extract_recording_frames
from local_file import UnreadableFile, open_file
from media import read_duration
from report import format_report
from transcript import DEFAULT_MODEL, transcribe

LINK_REGEX = re.compile(r"https?://", re.IGNORECASE)
BARE_LINK_REGEX = re.compile(r"[\w-]+(\.[\w-]+)+/")


def main() -> None:
    arguments = parse_arguments()
    work_dir = Path(tempfile.mkdtemp(prefix="claude-watch-"))
    from_link = is_link(arguments.source)

    try:
        video = download_video(arguments.source, work_dir) if from_link else open_file(arguments.source)
    except DownloadError:
        sys.exit(1)
    except UnreadableFile as error:
        sys.exit(f"ERROR: {error}")

    extract = extract_frames if from_link else extract_recording_frames
    duration = read_duration(video.path) if from_link else video.duration_seconds
    frames = [] if video.slides else extract(video.path, duration, work_dir / "frames")
    transcript = transcribe(video.path, arguments.model, arguments.language)

    report_path = work_dir / "report.md"
    report = format_report(video, frames, transcript)
    report_path.write_text(report, encoding="utf-8", errors="replace")
    print(report_path)


def is_link(source: str) -> bool:
    if LINK_REGEX.match(source):
        return True

    first_folder = Path(source.split("/")[0])
    return BARE_LINK_REGEX.match(source) is not None and not first_folder.exists()


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Turn a video link or file into frames and a transcript.")
    parser.add_argument("source", help="link to a video, or path of a video file")
    parser.add_argument("--language", help="spoken language code, such as uk, en or ru; detected when omitted")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="faster-whisper model name (default: %(default)s)")
    return parser.parse_args()


if __name__ == "__main__":
    main()
