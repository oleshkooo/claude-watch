# /// script
# requires-python = ">=3.10"
# dependencies = ["faster-whisper>=1.2.1", "yt-dlp[default,curl-cffi]"]
# ///
import argparse
import sys
import tempfile
from pathlib import Path

from yt_dlp.utils import DownloadError

from download import download_video
from frames import extract_frames
from report import format_report
from transcript import DEFAULT_MODEL, transcribe


def main() -> None:
    arguments = parse_arguments()
    work_dir = Path(tempfile.mkdtemp(prefix="claude-watch-"))

    try:
        video = download_video(arguments.url, work_dir)
    except DownloadError:
        sys.exit(1)

    frames = [] if video.slides else extract_frames(video.path, work_dir / "frames")
    transcript = transcribe(video.path, arguments.model, arguments.language)

    report_path = work_dir / "report.md"
    report = format_report(video, frames, transcript)
    report_path.write_text(report, encoding="utf-8")
    print(report_path)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Turn a video link into frames and a transcript.")
    parser.add_argument("url")
    parser.add_argument("--language", help="spoken language code, such as uk, en or ru; detected when omitted")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="faster-whisper model name (default: %(default)s)")
    return parser.parse_args()


if __name__ == "__main__":
    main()
