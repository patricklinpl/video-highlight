import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MODEL = os.environ.get("HIGHLIGHT_MODEL", "gpt-6.3-astra")
fields = {
    "start": "number",
    "event": "number",
    "end": "number",
    "kind": "string",
    "reason": "string",
    "confidence": "string",
}
props = {k: {"type": v} for k, v in fields.items()}
props["kind"]["enum"] = ["highlight", "lowlight"]
props["confidence"]["enum"] = ["high", "medium", "low"]
schema = {
    "type": "object",
    "additionalProperties": False,
    "required": ["plays"],
    "properties": {
        "plays": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": props,
                "required": list(fields),
            },
        }
    },
}


def label_font(size):
    """Monospace font for timestamp labels, falling back to Pillow's built-in font."""
    for name in ("DejaVuSansMono.ttf", "Menlo.ttc", "consola.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def codex_cli():
    """Find the Codex CLI: $CODEX_BIN, then PATH, then an Orca-managed install."""
    found = os.environ.get("CODEX_BIN") or shutil.which("codex")
    if not found:
        installs = sorted(
            Path.home().glob(".config/orca/agent-runtimes/codex/*/bin/codex")
        )
        found = installs[-1] if installs else None
    if not found:
        raise RuntimeError(
            "Codex CLI not found. Install it and sign in, or set CODEX_BIN."
        )
    return found


def grids(root, start, stop, rate, duration):
    font = label_font(17)
    indices = list(range(max(0, start - 2) * 6, min(duration, stop + 2) * 6, 6 // rate))
    for offset in range(0, len(indices), 20):
        sheet = Image.new("RGB", (1920, 1350))
        for j, i in enumerate(indices[offset : offset + 20]):
            with Image.open(root / "frames" / f"{i + 1:04}.jpg") as frame:
                draw = ImageDraw.Draw(frame)
                draw.rectangle((0, 0, 83, 22), fill="black")
                draw.text((1, 0), f"{(i + 0.5) / 6:.2f}", font=font)
                sheet.paste(frame, (480 * (j % 4), 270 * (j // 4)))
        path = root / f"{rate}-{start}-{offset}.jpg"
        sheet.save(path, quality=90)
        yield path


def analyze(root, start, stop, rate, duration, instruction="", sheets=None):
    key = root / f"{rate}-{start}"
    result = key.with_suffix(".json")
    if result.exists():
        return json.loads(result.read_text())
    cli = codex_cli()
    cmd = [
        cli,
        "exec",
        "--ephemeral",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "-m",
        MODEL,
        "--json",
        "--output-schema",
        root / "schema.json",
    ]
    for p in sheets if sheets is not None else grids(root, start, stop, rate, duration):
        cmd.extend(["-i", p])
    cmd += [
        "-",
    ]
    prompt = f"""Use only attached images. No tools. Volleyball film, {rate} fps, chronological left-right then down, labels absolute seconds. Evaluate ONLY near court team closest to camera regardless of point winner. Return only standout plays (saves, attacks, blocks, great serves, teamwork) or clear mistakes (missed playable balls, bad coverage, service errors etc). Skip routine plays, uncertain blame, celebrations. Empty list fine. Include event only if decisive action timestamp in [{start},{stop}). For each give numeric event time, start about 3s before and end 2s after or longer to show buildup and result, concise specific visual reason in English with clothing and location and confidence. Do not infer contacts or point outcomes without visual evidence."""
    if instruction:
        prompt = instruction
    before = time.monotonic()
    proc = subprocess.run(
        cmd,
        check=False,
        input=prompt,
        text=True,
        capture_output=True,
        timeout=240,
        cwd=root,
    )
    key.with_suffix(".log").write_text(proc.stdout + "\n" + proc.stderr)
    if proc.returncode:
        raise RuntimeError(proc.stdout[-500:] + proc.stderr[-300:])
    events = [
        json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")
    ]
    msg = next(
        e["item"]["text"]
        for e in reversed(events)
        if e.get("item", {}).get("type") == "agent_message"
    )
    data = json.loads(msg)
    data.update(
        seconds=round(time.monotonic() - before, 1),
        usage=events[-1].get("usage", {}),
        fps=rate,
        offset=start,
    )
    result.write_text(json.dumps(data, indent=2))
    print(rate, start, len(data["plays"]), data["seconds"], flush=True)
    return data


def select(rows, start, end):
    groups = []
    for row in sorted(rows, key=lambda x: -x["fps"]):
        for p in row["plays"]:
            t = p["event"]
            if not (row["offset"] <= t < row["offset"] + 30 and start <= t < end):
                continue
            matches = [
                g
                for g in groups
                if g["kind"] == p["kind"] and abs(g["event"] - t) <= 1.5
            ]
            if matches:
                g = min(matches, key=lambda g: abs(g["event"] - t))
                if row["fps"] not in g["rates"]:
                    g["rates"].append(row["fps"])
            else:
                groups.append(dict(p, rates=[row["fps"]]))
    for p in groups:
        p["selected"] = len(p["rates"]) >= 2 or (
            6 in p["rates"] and p["confidence"] == "high"
        )
        t = p["event"]
        p["start"] = round(max(0, t - 8, min(t - 4, p["start"])), 2)
        p["end"] = round(min(end + 2, t + 6, max(t + 4.5, p["end"])), 2)
    return sorted(groups, key=lambda x: x["event"])


def spans(plays, kind):
    cuts = []
    for p in sorted(plays, key=lambda p: p["start"]):
        if p["kind"] != kind or not p["selected"]:
            continue
        if cuts and p["start"] <= cuts[-1][1] + 1:
            cuts[-1][1] = max(cuts[-1][1], p["end"])
        else:
            cuts.append([p["start"], p["end"]])
    return cuts


def render(root, src, plays, kind):
    cuts = spans(plays, kind)
    # Preserve a review copy when all lowlights need confirmation.
    if kind == "lowlight" and not cuts and any(p["kind"] == kind for p in plays):
        cuts = spans([dict(p, selected=True) for p in plays], kind)
        with (root / "benchmark.md").open("a") as notes:
            notes.write(
                "\n**Review only.** No lowlight met the selection threshold. lowlights.mp4 contains unconfirmed candidates.\n"
            )
    out = root / (kind + "s.mp4")
    if not cuts:
        out.unlink(missing_ok=True)
        return
    listing = root / (kind + ".txt")
    clips = []
    for j, (a, b) in enumerate(cuts):
        clip = root / f"{kind}-{j}.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                str(a),
                "-i",
                src,
                "-t",
                str(round(b - a, 3)),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                clip,
            ],
            check=True,
        )
        clips.append("file " + clip.name)
    listing.write_text("\n".join(clips) + "\n")
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "concat",
            "-i",
            listing,
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            out,
        ],
        check=True,
    )


def report(root, rows, plays, start, end):
    (root / "analysis.json").write_text(
        json.dumps(
            {
                "model": MODEL,
                "start": start,
                "end": end,
                "plays": plays,
                "windows": rows,
            },
            indent=2,
        )
    )
    lines = [
        "# Near-court volleyball benchmark",
        f"\nSource window {start}–{end} seconds. {MODEL}. Times are absolute seconds.",
        "",
        "| Frames/s | Calls | Analysis seconds | Input tokens | Output tokens | Highlights | Lowlights |",
        "|---|---|---|---|---|---|---|",
    ]
    for rate in [1, 3, 6]:
        batch = [r for r in rows if r["fps"] == rate]
        counts = [
            sum(p["kind"] == k for r in batch for p in r["plays"])
            for k in ("highlight", "lowlight")
        ]
        totals = [
            sum(r["usage"][k] for r in batch) for k in ("input_tokens", "output_tokens")
        ]
        lines.append(
            "| "
            + " | ".join(
                map(
                    str,
                    [
                        rate,
                        len(batch),
                        round(sum(r["seconds"] for r in batch), 1),
                        *totals,
                        *counts,
                    ],
                )
            )
            + " |"
        )
    lines += [
        "",
        "Times cover successful Codex calls only. Token counts are CLI usage, not billing estimates.",
        "",
        "## Review candidates",
        "",
        "Included when at least two rates agree within 1.5 seconds or a 6 fps result has high confidence. Cuts within one second in each reel are merged. Agreement is not measured accuracy.",
        "",
    ]
    for p in plays:
        lines.append(
            f"- {p['event']:.2f}s {p['kind']} ({p['rates']} fps, {'included' if p['selected'] else 'held back'}) — {p['reason']}"
        )
    (root / "benchmark.md").write_text("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", help="YouTube URL or local video path")
    parser.add_argument("--start", type=int, default=90)
    parser.add_argument("--minutes", type=int, default=5)
    parser.add_argument("--out", type=Path, default=Path("run"))
    args = parser.parse_args()
    if args.start < 0 or args.minutes < 1:
        parser.error("Invalid interval")
    start = args.start
    end = start + args.minutes * 60
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    config = root / "project.json"
    identity = {"source": args.source, "start": start, "end": end, "model": MODEL}
    if config.exists() and json.loads(config.read_text()) != identity:
        parser.error("Use a new --out directory for each source or interval")
    config.write_text(json.dumps(identity))
    import imageio_ffmpeg

    ffmpeg = Path(imageio_ffmpeg.get_ffmpeg_exe()).resolve()
    if not shutil.which("ffmpeg"):
        link = root / "ffmpeg"
        if not link.exists():
            link.symlink_to(ffmpeg)
        os.environ["PATH"] = str(root) + os.pathsep + os.environ["PATH"]
    if args.source.startswith(("https://", "http://")):
        src = next(
            (
                p
                for p in root.glob("source.*")
                if p.suffix in [".mp4", ".webm", ".mkv"] and p.stem == "source"
            ),
            None,
        )
        if not src:
            name = subprocess.check_output(
                [
                    "yt-dlp",
                    "--js-runtimes",
                    "node",
                    "--no-playlist",
                    "--print",
                    "after_move:filepath",
                    "-f",
                    "bv[height<=1080]+ba/b",
                    "-o",
                    str(root / "source.%(ext)s"),
                    args.source,
                ],
                text=True,
            )
            src = Path(name.strip())
    else:
        src = Path(args.source).resolve()
    frames = root / "frames"
    frames.mkdir(exist_ok=True)
    first = max(0, start - 2)
    if not all(
        (frames / f"{i + 1:04}.jpg").exists() for i in range(first * 6, end * 6)
    ):
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                str(first),
                "-i",
                src,
                "-t",
                str(end + 2 - first),
                "-vf",
                "fps=6,scale=480:270",
                "-q:v",
                "2",
                "-start_number",
                str(first * 6 + 1),
                frames / "%04d.jpg",
            ],
            check=True,
        )
    if not (frames / f"{end * 6:04}.jpg").exists():
        parser.error("Choose an interval inside the source video")
    (root / "schema.json").write_text(json.dumps(schema))
    duration = end + 2 if (frames / f"{(end + 2) * 6:04}.jpg").exists() else end
    rows = [
        analyze(root, i, i + 30, f, duration)
        for f in (3, 1, 6)
        for i in range(start, end, 30)
    ]
    plays = select(rows, start, end)
    report(root, rows, plays, start, end)
    for kind in ("highlight", "lowlight"):
        render(root, src, plays, kind)


if __name__ == "__main__":
    main()
