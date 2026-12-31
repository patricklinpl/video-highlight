# Volleyball highlight prototype

Turn a volleyball match recording into a highlight reel. The video is cut and encoded on your computer. A vision model only sees timestamped contact sheets of still frames and picks the plays.

This is a prototype. Check every reel before you share it.

## Requirements

- Python 3.10 or newer
- [Node.js](https://nodejs.org/), which yt-dlp uses to download YouTube videos
- The [Codex CLI](https://github.com/openai/codex), signed in to an account that can use the analysis model (`gpt-6.3-astra` by default)
- FFmpeg is optional. If it isn't on your `PATH`, the bundled `imageio-ffmpeg` binary is used.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -q
```

| Environment variable | Purpose |
| --- | --- |
| `CODEX_BIN` | Path to the Codex CLI, if it isn't on your `PATH` |
| `HIGHLIGHT_MODEL` | Model used for analysis (default `gpt-6.3-astra`) |

## Usage

Record in landscape (16:9) with your team on the near half of the court for the whole video. Only use footage you have permission to download and analyze.

First, run a short benchmark window. `--start` is in seconds:

```sh
.venv/bin/python prototype.py 'https://youtu.be/<video-id>' --start 90 --minutes 5 --out run/my-match
.venv/bin/python prototype.py /path/to/game.mp4 --start 120 --minutes 5 --out run/game2
```

Then extend that run to the whole video:

```sh
.venv/bin/python full.py --out run/my-match
```

- `run/<name>/benchmark.md` shows timings, token usage and the plays Astra suggested.
- `run/<name>/analysis.json` has the raw windows, model confidence and selected cuts, in source seconds.
- `highlights.mp4` and `lowlights.mp4` are the draft reels. The full-video reels are written to `run/<name>/full/`.

Rerun the same command to reuse cached windows and rebuild the reels. Use a new `--out` directory whenever you change the source video, the prompt or the sampling method. If no lowlight meets the threshold, `lowlights.mp4` holds the unconfirmed candidates for review only. The prototype doesn't score points or identify players.

**Privacy:** analysis uploads still frames from your video to the model provider through your Codex account. The source video, frames, logs and reels stay in the output directory, which git ignores.

## Highlight prompt

Open a Codex session in this directory and send a YouTube link. [AGENTS.md](AGENTS.md) points Codex to [HIGHLIGHT_PROMPT.md](HIGHLIGHT_PROMPT.md), the full-set workflow:

1. Discovery
2. Verification
3. Cutting
4. Pacing pass
5. Delivery

[HIGHLIGHT_EXAMPLES.md](HIGHLIGHT_EXAMPLES.md) records review decisions from a reference match. They calibrate the rules.

## License

[MIT](LICENSE)
