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
from report import format_report
from transcript import DEFAULT_MODEL, transcribe

LINK_REGEX = re.compile(r"https?://|[\w-]+(\.[\w-]+)+/", re.IGNORECASE)


def main() -> None:
    arguments = parse_arguments()
    work_dir = Path(tempfile.mkdtemp(prefix="claude-watch-"))
    is_link = LINK_REGEX.match(arguments.source) is not None

    try:
        video = download_video(arguments.source, work_dir) if is_link else open_file(arguments.source)
    except DownloadError:
        sys.exit(1)
    except UnreadableFile as error:
        sys.exit(f"ERROR: {error}")

    extract = extract_frames if is_link else extract_recording_frames
    frames = [] if video.slides else extract(video.path, work_dir / "frames")
    transcript = transcribe(video.path, arguments.model, arguments.language)

    report_path = work_dir / "report.md"
    report = format_report(video, frames, transcript)
    report_path.write_text(report, encoding="utf-8")
    print(report_path)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Turn a video link or file into frames and a transcript.")
    parser.add_argument("source", help="link to a video, or path of a video file")
    parser.add_argument("--language", help="spoken language code, such as uk, en or ru; detected when omitted")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="faster-whisper model name (default: %(default)s)")
    return parser.parse_args()


if __name__ == "__main__":
    main()
