# claude-watch

A Claude plugin that lets Claude watch a video by its link, TikTok first, or from a file, such as a screen recording of a bug.
Send a link or a file, and Claude looks at the frames, reads what was said, and tells you what the video is about.

It is a plugin with one skill and a script, not an MCP server, and it needs no API keys.

## Example

You send a link to a 21-second TikTok and ask what it is about.
The script writes a report for Claude, shortened here:

```text
- Author: Jane Doe / jane.doe
- Duration: 00:21.0

## Frames
- [00:00.8] frames/0001.jpg
- [00:02.2] frames/0002.jpg
  ... 14 frames in all

## Transcript
No speech found.
```

Nobody speaks in this video, so Claude answers from the frames:

> Jane Doe shows how to build your own CRM in 10 minutes.
> She gives Claude a link to a free repository (0:05), connects a database (0:08), adds a page and a search bar with one prompt each (0:12 - 0:18), and puts the result on Vercel (0:19).

When there is speech, the report also lists each phrase with its start and end time, and marks the doubtful phrases and the speech it could not recognize.

## How it works

1. [yt-dlp](https://github.com/yt-dlp/yt-dlp) downloads the video and reads the author and the description.
   A file from your disk skips this step.
2. ffmpeg finds the scene changes and takes a frame at the end of each scene, when its on-screen text is complete, and at least one every 3 seconds.
   Then it drops the frames that look almost the same, and keeps at most 60.
   For a file it also takes up to 30 frames of things that show only briefly, such as an error message that disappears after two seconds, and lists the times of up to 60 more.
3. [faster-whisper](https://github.com/SYSTRAN/faster-whisper) turns the speech into text with times, on your own machine.
4. Claude reads the frames and the text, and answers.

## What you need

- [uv](https://docs.astral.sh/uv/), which installs Python packages on the first run.
- ffmpeg with ffprobe, version 5.1 or newer.

## Install

On claude.ai, for your whole account:

1. Open Customize > Plugins.
2. Choose Add marketplace > Add from a repository, and enter `oleshkooo/claude-watch`.
3. Install `video-watch`.

In Claude Code:

```text
/plugin marketplace add oleshkooo/claude-watch
/plugin install video-watch@claude-watch
```

Then send a link, attach a video file or give its path, or run `/video-watch:watch LINK_OR_PATH` in Claude Code.
In the cloud, allow the hosts listed under [Network access](#network-access-in-the-cloud) first.

## Network access in the cloud

A cloud session reaches only the hosts its environment allows.
Open the environment's settings, find Network access, and add these under Allowed domains.
Leave the package managers box ticked, since uv downloads from PyPI.

A video file needs no video hosts, only the speech models, and those only when someone speaks in it.

For TikTok:

```text
*.tiktok.com
*.tiktokcdn-us.com
```

The first line covers the pages and the video files, nested hosts included.
The second is for photo posts: it serves their slides and sound.
A cloud session in the US needs only these two; TikTok may use other hosts elsewhere.

For Instagram reels:

```text
*.instagram.com
*.cdninstagram.com
*.fbcdn.net
```

The first line covers the pages, the other two the video files.
In our tests from a US cloud, the videos came from `*.cdninstagram.com` only; Instagram may use `*.fbcdn.net` elsewhere.

For the speech models, the [list Hugging Face gives for firewalls](https://github.com/huggingface/hub-docs/blob/main/docs/hub/models-downloading.md#downloading-behind-a-proxy-or-firewall):

```text
huggingface.co
cas-server.xethub.hf.co
cas-server.xethub-eu.hf.co
transfer.xethub.hf.co
transfer.xethub-eu.hf.co
us.aws.cdn.hf.co
us.gcp.cdn.hf.co
cdn-lfs-us-1.hf.co
cdn-lfs-eu-1.hf.co
```

## Limits

- Tested on TikTok videos and photo posts, public Instagram reels, and Ukrainian and Russian speech.
  yt-dlp supports many other sites, but YouTube is not tested yet.
- Private posts, and posts that TikTok or Instagram shows only after login, do not open; the script says why when the site tells it.
- From Instagram, only reels and posts with one video open, not posts with several photos or videos.
  Instagram can limit how many posts one network opens without login; then try again later.
- In a screen recording, a change that shows for less than about a second, a very small one, or one inside a part of the screen that keeps moving can be missed.
  A recording longer than a few minutes gets fewer frames per minute, so cut it to the part that matters.
- When the recorded window changes size, the frames keep the size it had at the start, so later text can look squeezed.
- When a file has sound tracks marked with a language, only the first one is transcribed, and the report says how many were left out.
  Tracks with no language set, such as a microphone and system sound, are heard together.
- Speech recognition makes mistakes, most often in names and terms.
  It can also miss a phrase, above all one shorter than a second.
- The first run is slower, since it downloads the packages and the speech model.

## Run the script by hand

```bash
uv run skills/watch/scripts/watch.py 'https://vt.tiktok.com/...'
uv run skills/watch/scripts/watch.py recording.mp4
```

It prints the path of a report with the details, the frames and the transcript.

- `--language uk` sets the spoken language when the script detects the wrong one.
- `--model small` picks a smaller, faster and less exact model than the default `large-v3-turbo`, which is a 1.6 GB download.

## Tests

```bash
uv run --no-project --with pytest --with faster-whisper --with 'yt-dlp[default,curl-cffi]' pytest
```

## License

Copyright (C) 2026 Oleh Khoma.
You may use, change and share this plugin under the [GNU General Public License, version 3](LICENSE).
If you share a changed version, you must keep the copyright notice and share its source code under the same license.

This is a personal project, not made or endorsed by Anthropic, TikTok or Instagram.
