"""Extend a prototype.py benchmark to the whole video.

Run prototype.py on a short window first, then point this script at the same
output directory. It reuses the benchmark's analysis, scans the rest of the
video, verifies candidates at 6 fps and renders full-length reels into
<out>/full.
"""

import argparse
import json
import math
import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from prototype import analyze, label_font, render, schema, spans

base = Path("run").resolve()
root = base / "full"
end = 0.0  # Video length in seconds, set by configure().
bench_start, bench_end = 0, 0  # Benchmark window from prototype.py.
font = label_font(16)


def frame_count():
    return len(list((base / "frames").glob("*.jpg")))


def find_source():
    sources = [
        p
        for p in base.glob("source.*")
        if p.suffix in (".mp4", ".webm", ".mkv")
    ]
    if sources:
        return sources[0]
    source = json.loads((base / "project.json").read_text())["source"]
    return Path(source)


def extract_frames(source):
    """Extract 6 fps frames for the whole video, once."""
    marker = base / "frames" / ".complete"
    if marker.exists():
        return
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-i",
            source,
            "-vf",
            "fps=6,scale=480:270",
            "-q:v",
            "2",
            base / "frames" / "%04d.jpg",
        ],
        check=True,
    )
    marker.touch()


def configure(out):
    global base, root, end, bench_start, bench_end
    base = Path(out).resolve()
    root = base / "full"
    root.mkdir(exist_ok=True)
    project = json.loads((base / "project.json").read_text())
    bench_start, bench_end = project["start"], project["end"]
    if not shutil.which("ffmpeg") and (base / "ffmpeg").exists():
        # prototype.py links imageio-ffmpeg's binary here when ffmpeg is missing.
        os.environ["PATH"] = str(base) + os.pathsep + os.environ["PATH"]
    extract_frames(find_source())
    end = round(frame_count() / 6, 2)


def sheets(folder, start, intervals, rate):
    total = frame_count()
    seq = sorted(
        {
            i
            for a, b in intervals
            for i in range(max(0, int(a * 6)), min(total, int(b * 6)), 6 // rate)
        }
    )
    for k in range(0, len(seq), 35):
        sheet = Image.new("RGB", (1800, 1421))
        for j, i in enumerate(seq[k : k + 35]):
            path = base / "frames" / f"{i + 1:04}.jpg"
            with Image.open(path) as im:
                frame = im.resize((360, 203))
            draw = ImageDraw.Draw(frame)
            draw.rectangle((0, 0, 82, 20), fill="black")
            draw.text((0, 0), f"{(i + 0.5) / 6:.2f}", font=font)
            sheet.paste(frame, (360 * (j % 5), 203 * (j // 5)))
        p = folder / f"{start}-{k}.jpg"
        sheet.save(p, quality=90)
        yield p


def scan(mode, a, b, rate, intervals, task):
    folder = root / mode
    folder.mkdir(exist_ok=True)
    (folder / "schema.json").write_text(json.dumps(schema))
    prompt = f"""Analyze attached volleyball contact sheets only. No tools. Five columns, seven rows, read across then down. Labels absolute seconds, {rate} fps, gaps possible. ONLY near team nearest camera, regardless of point winner. Include decisive events in [{a},{b}). Give event seconds, start of buildup and end after outcome (include full play where visible), specific concise English visual reason. Never invent contact, fault or point winner. Empty plays allowed. {task}"""
    return analyze(folder, a, b, rate, end, prompt, sheets(folder, a, intervals, rate))[
        "plays"
    ]


def in_benchmark(t):
    return bench_start <= t < bench_end


def windows(step=90):
    for a in range(0, math.ceil(end), step):
        yield a, min(a + step, end)


def discovery():
    plays = []
    for a in range(bench_start, bench_end, 30):
        plays += json.loads((base / f"3-{a}.json").read_text())["plays"]
    for a, b in windows():
        if bench_start <= a and b <= bench_end:
            continue
        plays += [
            p
            for p in scan(
                "discovery",
                a,
                b,
                3,
                [(a - 3, b + 3)],
                "Find all standout attacks, coordinated blocks, strong serves, digs, diving saves, scrambles, combinations and clear errors. Skip routine plays and downtime.",
            )
            if not in_benchmark(p["event"])
        ]
    return plays


def errors():
    plays = []
    for a, b in windows():
        plays += scan(
            "errors",
            a,
            b,
            3,
            [(a - 3, b + 3)],
            "Dedicated lowlight pass. Only return lowlight candidates. Inspect every rally for failed serve receive, miscommunication, missed playable balls, unforced hitting or serving errors, bad sets, missed coverage, including mistakes teammates rescue. Look for visible ball path and player reactions. Do not count opponent excellence or a lost rally alone. Mark ambiguous evidence low confidence.",
        )
    return plays


def verify(candidates):
    confirmed = []
    for a, b in windows():
        batch = [
            p
            for p in candidates
            if a <= p["event"] < b
            and (p["kind"] == "lowlight" or not in_benchmark(p["event"]))
        ]
        if not batch:
            continue
        times = sorted({round(p["event"], 1) for p in batch})
        confirmed += scan(
            "verify",
            a,
            b,
            6,
            [(t - 7, t + 6) for t in times],
            f"Independently verify candidate events near {times}. Inspect player movement and ball path. Keep exciting attacks, digs, blocks, jump serves or combinations and clear avoidable mistakes. Reject routine touches and ambiguous errors. Give exact decisive timestamp. Include full buildup and outcome visible before next reset.",
        )
    return confirmed


def combine(candidates, confirmed):
    """Keep benchmark selections and add verified plays from outside the benchmark."""
    plays = [
        dict(p, origin="benchmark")
        for p in json.loads((base / "analysis.json").read_text())["plays"]
        if p["selected"]
    ]
    for p in confirmed:
        t = p["event"]
        matches = [
            c
            for c in candidates
            if c["kind"] == p["kind"] and abs(c["event"] - t) <= 2.5
        ]
        if (
            not matches
            or p["confidence"] == "low"
            or (p["kind"] == "highlight" and in_benchmark(t))
        ):
            continue
        if any(q["kind"] == p["kind"] and abs(q["event"] - t) < 1.5 for q in plays):
            continue
        plays.append(dict(p, selected=True, origin="verified"))
    for p in plays:
        t = p["event"]
        related = [
            c for c in candidates if abs(c["event"] - t) <= 2 and c["kind"] == p["kind"]
        ]
        p["start"] = round(
            max(0, t - 14, min(t - 5, p["start"], *[c["start"] for c in related])), 2
        )
        p["end"] = round(
            min(end, t + 10, max(t + 4.5, p["end"], *[c["end"] for c in related])), 2
        )
    return sorted(plays, key=lambda p: p["event"])


def export():
    candidates = discovery() + errors()
    confirmed = verify(candidates)
    plays = combine(candidates, confirmed)
    review = root / "review.json"
    if review.exists():
        overrides = json.loads(review.read_text())
        for p in plays:
            p.update(overrides.get(str(p["event"]), {}))
    data = {"plays": plays, "candidates": candidates, "confirmed": confirmed}
    for kind in ["highlight", "lowlight"]:
        data[kind] = spans(plays, kind)
    (root / "analysis.json").write_text(json.dumps(data, indent=2))
    for kind in ["highlight", "lowlight"]:
        render(root, find_source(), [p for p in plays if p["selected"]], kind)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("run"),
        help="Output directory of a finished prototype.py run",
    )
    args = parser.parse_args()
    if not (args.out / "project.json").exists():
        parser.error("Run prototype.py with this --out directory first")
    configure(args.out)
    export()


if __name__ == "__main__":
    main()
