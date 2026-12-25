# claude-watch

A Claude plugin that lets Claude watch a video by its link, TikTok first.
Send a link, and Claude looks at the frames, reads what was said, and tells you what the video is about.

It is a plugin with one skill and a script, not an MCP server, and it needs no API keys.

## How it works

1. [yt-dlp](https://github.com/yt-dlp/yt-dlp) downloads the video and reads the author and the description.
2. ffmpeg finds the scene changes and takes a frame at the end of each scene, when its on-screen text is complete, and at least one every 3 seconds.
   Then it drops the frames that look almost the same, and keeps at most 60.
3. [faster-whisper](https://github.com/SYSTRAN/faster-whisper) turns the speech into text with times, on your own machine.
4. Claude reads the frames and the text, and answers.

## What you need

- [uv](https://docs.astral.sh/uv/), which installs Python packages on the first run.
- ffmpeg with ffprobe, version 5.1 or newer.

## Install

In Claude Code:

```text
/plugin marketplace add oleshkooo/claude-watch
/plugin install video-watch@claude-watch
```

Then send a link, or run `/video-watch:watch LINK`.

## Network access in the cloud

A cloud session reaches only the hosts its environment allows.
Open the environment's settings, find Network access, and add these under Allowed domains.
Leave the package managers box ticked, since uv downloads from PyPI.

For TikTok:

```text
*.tiktok.com
*.tiktokcdn-us.com
```

The first line covers the pages and the video files, nested hosts included.
The second is for photo posts: it serves their slides and sound.
A cloud session in the US needs only these two; TikTok may use other hosts elsewhere.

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

## Run the script by hand

```bash
uv run skills/watch/scripts/watch.py 'https://vt.tiktok.com/...'
```

It prints the path of a report with the details, the frames and the transcript.

- `--language uk` sets the spoken language when the script detects the wrong one.
- `--model small` picks a smaller, faster and less exact model than the default `large-v3-turbo`, which is a 1.6 GB download.

## Tests

```bash
uv run --no-project --with pytest --with faster-whisper --with 'yt-dlp[default,curl-cffi]' pytest
```
