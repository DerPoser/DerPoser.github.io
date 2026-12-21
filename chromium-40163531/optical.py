#!/usr/bin/env python3
"""Compare a fixed-rate external camera's marker strip with its browser trace.

Camera frame numbers are zero-based. The first and last visible runs may be
truncated and are never timed. A positive observation describes the recording,
not its cause. Re-encoded repeats and camera-side interpolation can imitate a
display hold even when presentation timestamps are perfectly regular.
"""

import argparse
import json
import math
import subprocess
import sys
from fractions import Fraction
from itertools import groupby, pairwise
from pathlib import Path


def validate_trace(trace):
    def number(x):
        return type(x) in (int, float) and math.isfinite(x)

    if not isinstance(trace, dict) or not number(trace.get("hz")) or trace["hz"] <= 0:
        raise ValueError("expected a positive, finite monitor frequency in hz")
    rows = trace.get("samples")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 65535:
        raise ValueError("expected 1 to 65535 samples")
    for i, row in enumerate(rows, 1):
        if (
            not isinstance(row, list)
            or len(row) != 3
            or type(row[0]) is not int
            or row[0] != i
            or not all(map(number, row[1:]))
        ):
            raise ValueError(f"expected [{i}, raf_ms, arrival_ms] at sample {i}")
        if i > 1 and any(row[k] < rows[i - 2][k] for k in (1, 2)):
            raise ValueError(f"browser clock moved backwards at sample {i}")


def decode_marker(frame, width, height):
    """Read central patches in a cropped, row-major, 8-bit grayscale frame."""
    if width < 136 or height < 3 or len(frame) != width * height:
        raise ValueError("expected a full gray marker strip of at least 136x3 pixels")

    # Stay away from cell boundaries. Require three scanlines to agree, so a
    # partially changed marker cannot be silently decoded by majority vote.
    result = None
    inset = (height - 2) // 3
    for y in (inset, height // 2, height - 1 - inset):
        values = []
        for i in range(34):
            x = int((i + 0.5) * width / 34)
            offset = y * width + x
            radius = width // (34 * 6)
            patch = frame[offset - radius : offset + radius + 1]
            values.append(sum(patch) / len(patch))
        white, black = values[:2]
        contrast = white - black
        if contrast < 110:
            return None
        low, high = black + 0.25 * contrast, white - 0.25 * contrast
        value = 0
        for bit, inverse in zip(values[2::2], values[3::2]):
            if bit >= high and inverse <= low:
                value = (value << 1) | 1
            elif bit <= low and inverse >= high:
                value <<= 1
            else:
                return None
        if not value or (result is not None and value != result):
            return None
        result = value
    return result


def camera_rate(stream, frames, hz):
    """Verify CFR from actual frame PTS, allowing time-base rounding only."""
    tick = Fraction(stream["time_base"])
    pts = [int(f["best_effort_timestamp"]) for f in frames]
    if len(pts) < 3 or tick <= 0 or any(a >= b for a, b in pairwise(pts)):
        raise ValueError("missing or non-increasing video timestamps")
    # r_frame_rate can describe the container clock instead of the capture.
    # Require the entire timeline to agree with one of the declared rates.
    rates = set()
    for key in ("avg_frame_rate", "r_frame_rate"):
        if stream.get(key) not in (None, "0/0", "N/A"):
            rate = Fraction(stream[key])
            if rate > 0:
                rates.add(rate)
    candidates = []
    for rate in rates:
        step = 1 / (tick * rate)
        # Rounding absolute PTS to stream ticks permits at most one tick of
        # spread in residuals, regardless of the initial timestamp's phase.
        errors = [
            (p - pts[0]) * step.denominator - i * step.numerator
            for i, p in enumerate(pts)
        ]
        # Integer frame durations have no fractional ticks to round. In
        # particular, at one tick per frame a one-tick error is a lost frame.
        spread = max(errors) - min(errors)
        allowance = 0 if step.denominator == 1 else step.denominator
        if step >= 1 and spread <= allowance:
            candidates.append((Fraction(spread, step.denominator), rate))
    if not candidates:
        raise ValueError("video has irregular timing, gaps or no reliable frame rate")
    _, rate = min(candidates)
    if rate < 3 * Fraction(str(hz)):
        raise ValueError("camera rate must be at least three times monitor hz")
    return float(rate)


def probe(path, roi, hz):
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,time_base,avg_frame_rate,r_frame_rate:frame=best_effort_timestamp",
        "-of",
        "json",
        str(path),
    ]
    data = json.loads(subprocess.check_output(cmd))
    if not data.get("streams"):
        raise ValueError("no video stream")
    stream = data["streams"][0]
    x, y, w, h = roi
    if (
        x < 0
        or y < 0
        or w < 136
        or h < 3
        or x + w > stream["width"]
        or y + h > stream["height"]
    ):
        raise ValueError("ROI must be inside the unrotated video and at least 136x3")
    frames = data.get("frames", [])
    return camera_rate(stream, frames, hz), len(frames)


def read_video(path, roi, expected_count):
    x, y, w, h = roi
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-xerror",
        "-nostdin",
        "-protocol_whitelist",
        "file",
        "-noautorotate",
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-vf",
        f"crop={w}:{h}:{x}:{y}:exact=1,format=gray",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
        "-",
    ]
    ids = []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as process:
        while frame := process.stdout.read(w * h):
            ids.append(decode_marker(frame, w, h))
        if process.wait():
            raise ValueError("ffmpeg failed to decode video")
    if len(ids) != expected_count:
        raise ValueError("ffmpeg frame count does not match probed timestamps")
    return ids


def analyze(ids, fps, trace):
    validate_trace(trace)
    hz, samples = trace["hz"], trace["samples"]
    if not math.isfinite(fps) or fps < 3 * hz:
        raise ValueError("camera rate must be at least three times monitor hz")
    period, interval = 1000 / hz, 1000 / fps
    events, uncertain = [], []
    report = {
        "status": "inconclusive",
        "hz": hz,
        "camera_fps": fps,
        "camera_frames": len(ids),
        "trace_samples": len(samples),
        "timed_runs": 0,
        "events": events,
        "uncertain": uncertain,
    }
    # Keep undecodable runs as separators. Removing them could invent both
    # skipped IDs and long holds across a camera cut or occlusion.
    runs = []
    start = 0
    for value, group in groupby(ids):
        count = sum(1 for _ in group)
        if value is not None:
            runs.append((value, start, count))
        start += count
    if not runs:
        uncertain.append({"reason": "no_readable_marker"})
        return report
    first, last = runs[0][0], runs[-1][0]
    report["visible_id_range"] = [first, last]
    if any(not 1 <= n <= len(samples) for n, _, _ in runs):
        uncertain.append({"reason": "id_outside_trace"})
        return report
    if any(a[0] > b[0] for a, b in pairwise(runs)):
        uncertain.append({"reason": "backwards_ids"})
        return report
    if first != 1 or last != len(samples):
        uncertain.append({"reason": "incomplete_id_range"})

    def event(kind, n, after, **fields):
        # Match by displayed ID, never by assuming synchronized clock epochs.
        # Include every intervening callback when displayed IDs jump.
        deltas = []
        regular = True
        for k in range(n, after):
            raf, arrival = (samples[k][i] - samples[k - 1][i] for i in (1, 2))
            regular &= all(
                0.75 * period <= dt <= 1.25 * period for dt in (raf, arrival)
            )
            deltas.append(
                {
                    "to_id": k + 1,
                    "raf_ms": round(raf, 4),
                    "arrival_ms": round(arrival, 4),
                }
            )
        events.append(
            {
                "kind": kind,
                "id": n,
                "next_id": after,
                "trace_regular": regular,
                "deltas": deltas,
                **fields,
            }
        )

    # A single camera sample can be a transient mixed code on a rolling
    # shutter. Only use transitions with at least two samples on both sides.
    transitions = []
    for (n, start, count), (after, pos, size) in pairwise(runs):
        gap = pos - (start + count)
        reliable = not gap and min(count, size) >= 2
        transitions.append(reliable)
        if not reliable:
            uncertain.append(
                {
                    "reason": "unreadable_gap" if gap else "brief_marker",
                    "id": n,
                    "next_id": after,
                    "gap_frames": gap,
                    "next_camera_frame": pos,
                }
            )
        elif after > n + 1:
            event(
                "skipped_ids",
                n,
                after,
                missing_range=[n + 1, after - 1],
                next_camera_frame=pos,
            )

    for i in range(1, len(runs) - 1):
        if not (transitions[i - 1] and transitions[i]):
            continue
        n, start, count = runs[i]
        report["timed_runs"] += 1
        # For N samples the real duration lies in [(N-1)T, (N+1)T].
        # Only flag a hold if even its lower bound exceeds the 25% margin.
        # Ordinary floor/ceil alternation at non-integer ratios is harmless.
        lower, upper = (count - 1) * interval, (count + 1) * interval
        if lower > 1.25 * period + 1e-8:
            event(
                "long_frame",
                n,
                runs[i + 1][0],
                first_camera_frame=start,
                camera_samples=count,
                duration_ms=round(count * interval, 4),
                bounds_ms=[round(lower, 4), round(upper, 4)],
            )
        elif lower > period + 1e-8:
            uncertain.append(
                {
                    "reason": "borderline_duration",
                    "id": n,
                    "bounds_ms": [round(lower, 4), round(upper, 4)],
                }
            )
    if not report["timed_runs"]:
        uncertain.append({"reason": "no_complete_timed_runs"})
    if not uncertain:
        report["status"] = "events_observed" if events else "no_events_observed"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("benchmark", type=Path)
    parser.add_argument(
        "--roi",
        required=True,
        metavar="X,Y,W,H",
        help="full marker strip in unrotated source pixels",
    )
    parser.add_argument("--output", type=Path, help="write JSON here instead of stdout")
    args = parser.parse_args()
    try:
        roi = tuple(map(int, args.roi.split(",")))
        if len(roi) != 4:
            raise ValueError("ROI must be X,Y,W,H")
        path = args.video.resolve()
        if not path.is_file() or not args.benchmark.is_file():
            raise ValueError("video and benchmark must be local files")
        if args.output and args.output.resolve() in (path, args.benchmark.resolve()):
            raise ValueError("refusing to overwrite an input file")
        trace = json.loads(args.benchmark.read_text(encoding="utf-8"))
        validate_trace(trace)
        fps, count = probe(path, roi, trace["hz"])
        report = analyze(read_video(path, roi, count), fps, trace)
        output = json.dumps(report, indent=2, allow_nan=False) + "\n"
        if args.output:
            args.output.write_text(output, encoding="utf-8")
        else:
            sys.stdout.write(output)
    except (
        ValueError,
        KeyError,
        OSError,
        ZeroDivisionError,
        OverflowError,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
