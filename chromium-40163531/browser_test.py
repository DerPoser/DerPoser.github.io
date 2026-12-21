"""Run only the standalone test page in a disposable Chromium headless shell."""

import argparse
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

from build import page
from optical import analyze, decode_marker, validate_trace


def run(shell):
    with tempfile.TemporaryDirectory() as working:
        folder = Path(working)
        target = folder / "test.html"
        log = folder / "output.log"
        target.write_text(page(test=True), encoding="utf-8")
        with log.open("wb") as stream:
            process = subprocess.Popen(
                [
                    str(shell),
                    "--headless",
                    f"--user-data-dir={folder / 'profile'}",
                    target.as_uri(),
                ],
                stdout=stream,
                stderr=subprocess.STDOUT,
            )
            try:
                limit = time.monotonic() + 85
                while time.monotonic() < limit and process.poll() is None:
                    output = log.read_text(errors="replace")
                    if "BROWSER_PASS" in output or "BROWSER_FAIL" in output:
                        break
                    time.sleep(0.25)
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
        output = log.read_text(errors="replace")
        if "BROWSER_PASS" not in output or "BROWSER_FAIL" in output:
            raise RuntimeError(output[-1500:])
        return output


def verify(log):
    ids = {"webgl": {}, "2d": {}}
    for mode, value, bits in re.findall(r"OPTICAL (webgl|2d) (\d+) ([01]{340})", log):
        pixels = bytes(255 if b == "1" else 0 for b in bits)
        frame = decode_marker(pixels * 5, 340, 5)
        if frame != (int(value) or None):
            raise AssertionError((mode, value, frame))
        ids[mode][int(value)] = frame
    timings = [json.loads(s) for s in re.findall(r"TRACE (\{[^}]+\})", log)]
    if {t["mode"] for t in timings} != set(ids) or len(timings) != 2:
        raise AssertionError("Expected two complete timing exports")
    trace = {
        "hz": 60,
        "samples": [[n, n * 1000 / 60, n * 1000 / 60 + 0.5] for n in range(1, 6)],
    }
    validate_trace(trace)
    for mode, rows in ids.items():
        if len(rows) != 11:
            raise AssertionError("Expected 11 rendered markers per mode")
        for sequence, expected in [
            ([1, 2, 3, 4, 5], []),
            ([1, 2, 2, 4, 5], ["long_frame", "skipped_ids"]),
        ]:
            observed = [rows[0]] * 4 + [rows[i] for i in sequence for _ in range(4)]
            result = analyze(observed, 240, trace)
            if (
                result["uncertain"]
                or sorted(e["kind"] for e in result["events"]) != expected
            ):
                raise AssertionError(result)
    return {
        "scope": "Headless local functional checks only, no physical camera or display",
        "marker_readbacks": 22,
        "motion_checks": 6,
        "synthetic_sequences": 4,
        "stop_and_resize": True,
        "exports": timings,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shell", type=Path)
    binary = parser.parse_args().shell.resolve()
    print(json.dumps(verify(run(binary)), indent=2))
