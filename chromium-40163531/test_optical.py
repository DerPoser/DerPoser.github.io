"""Synthetic optical marker tests. No camera, browser or network is needed."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import optical


def marker(value, width=340, height=12):
    pattern = "10" + "".join("10" if bit == "1" else "01" for bit in f"{value:016b}")
    row = bytes(235 if pattern[x * 34 // width] == "1" else 16 for x in range(width))
    return row * height


def benchmark(n, hz=60):
    return {
        "hz": hz,
        "samples": [
            [i, 123 + 1000 * i / hz, 234 + 1000 * i / hz] for i in range(1, n + 1)
        ],
    }


class MarkerTest(unittest.TestCase):
    def test_round_trip(self):
        for width in (136, 170, 278, 340, 519):
            for value in (1, 2, 255, 256, 4097, 32768, 0xA55A, 65535):
                with self.subTest(width=width, value=value):
                    self.assertEqual(
                        value, optical.decode_marker(marker(value, width), width, 12)
                    )

    def test_uncertain_pixels(self):
        valid = marker(5)
        for column, gray in ((0, 60), (1, 200), (2, 235), (5, 127)):
            image = bytearray(valid)
            for y in range(12):
                start = 340 * y + column * 10
                image[start : start + 10] = bytes([gray]) * 10
            self.assertIsNone(optical.decode_marker(image, 340, 12))
        self.assertIsNone(optical.decode_marker(marker(0), 340, 12))
        mixed = valid[:2040] + marker(6)[2040:]
        self.assertIsNone(optical.decode_marker(mixed, 340, 12))
        short = marker(5, height=1) + marker(6, height=2)
        self.assertIsNone(optical.decode_marker(short, 340, 3))


class TimingTest(unittest.TestCase):
    def test_no_alias_false_positives(self):
        for fps, hz in ((180, 60), (240, 59.94), (200, 60), (480, 144), (500, 60)):
            for offset in (0, 0.1, 0.5, 0.97):
                ids = [1 + int((i + offset) * hz / fps) for i in range(5000)]
                # Both end runs can be clipped by the recording.
                ids.extend([ids[-1]] * 10)
                report = optical.analyze(ids, fps, benchmark(ids[-1], hz))
                self.assertEqual(
                    report["status"], "no_events_observed", (fps, hz, offset)
                )
                self.assertEqual(report["events"], [])
                self.assertEqual(report["timed_runs"], ids[-1] - 2)

    def test_repeat_skip_and_regular_trace(self):
        ids = [None] * 5 + [1] * 4 + [2] * 8 + [4] * 4 + [5] * 4 + [None] * 2
        report = optical.analyze(ids, 240, benchmark(5))
        self.assertEqual(report["status"], "events_observed")
        self.assertEqual(len(report["events"]), 2)
        events = {e["kind"]: e for e in report["events"]}
        self.assertEqual(events["skipped_ids"]["missing_range"], [3, 3])
        hold = events["long_frame"]
        self.assertTrue(hold["trace_regular"])
        self.assertEqual(hold["id"], 2)
        self.assertEqual(hold["first_camera_frame"], 9)
        self.assertEqual(hold["bounds_ms"], [29.1667, 37.5])
        self.assertEqual([d["to_id"] for d in hold["deltas"]], [3, 4])

    def test_either_clock_can_be_late(self):
        for clock in (1, 2):
            trace = benchmark(4)
            for row in trace["samples"][2:]:
                row[clock] += 18
            report = optical.analyze([1] * 3 + [2] * 6 + [4] * 3, 180, trace)
            self.assertTrue(report["events"])
            for event in report["events"]:
                self.assertFalse(event["trace_regular"])
                delta = event["deltas"][0]
                self.assertEqual(
                    delta["raf_ms" if clock == 1 else "arrival_ms"], 34.6667
                )

    def test_bad_markers_and_truncated_runs_are_not_timed(self):
        for ids in (
            [None] * 20,
            [1] * 20,
            [1] * 4 + [2] * 5 + [None] + [4] * 4,
            [1] * 4 + [2] * 4 + [None] + [2] * 4 + [3] * 4 + [4] * 4,
            [1] * 3 + [3] + [4] * 3,
            [1] * 4 + [4] * 4 + [2] * 4,
            [2] * 7 + [3] * 4 + [4] * 6,
            [1] * 4 + [2] * 4 + [5] * 4,
        ):
            with self.subTest(ids=ids):
                report = optical.analyze(ids, 240, benchmark(4))
                self.assertEqual(report["events"], [])
                self.assertEqual(report["status"], "inconclusive")
                self.assertTrue(report["uncertain"])

    def test_gap_cannot_hide_a_later_unambiguous_jump(self):
        ids = [1] * 4 + [2] * 4 + [None] + [2] * 4 + [4] * 4
        report = optical.analyze(ids, 240, benchmark(4))
        self.assertEqual(report["status"], "inconclusive")
        self.assertEqual(report["uncertain"][0]["reason"], "unreadable_gap")
        self.assertEqual([e["kind"] for e in report["events"]], ["skipped_ids"])
        self.assertEqual(report["events"][0]["missing_range"], [3, 3])

    def test_marginal_duration_is_not_reported_as_a_hold(self):
        report = optical.analyze([1] * 4 + [2] * 6 + [3] * 4, 240, benchmark(3))
        self.assertEqual(report["events"], [])
        self.assertEqual(report["uncertain"][0]["reason"], "borderline_duration")

    def test_invalid_trace_or_rate(self):
        for trace in (
            None,
            {},
            benchmark(0),
            benchmark(3, -60),
            {"hz": 60, "samples": [[2, 0, 1]]},
            {"hz": 60, "samples": [[1, 0, 1], [2, 1, 0]]},
            {"hz": 60, "samples": [[1, float("nan"), 1]]},
        ):
            with self.assertRaises(ValueError):
                optical.analyze([], 240, trace)
        with self.assertRaises(ValueError):
            optical.analyze([1, 1], 179.99, benchmark(1))

    def test_pts_rounding_gaps_and_variable_frame_rates(self):
        stream = {
            "time_base": "1/1000",
            "avg_frame_rate": "240/1",
            "r_frame_rate": "0/0",
        }
        frames = [
            {"best_effort_timestamp": 145 + round(i * 1000 / 240)} for i in range(1000)
        ]
        self.assertEqual(240, optical.camera_rate(stream, frames, 60))
        for bad in (
            frames[:7] + frames[8:],
            frames[:250] + frames[249:],
            frames[:25] + [{"best_effort_timestamp": 252}] + frames[26:],
        ):
            with self.assertRaises(ValueError):
                optical.camera_rate(stream, bad, 60)
        with self.assertRaises(ValueError):
            optical.camera_rate(stream, frames, 90)

    def test_integer_time_base_cannot_mask_one_lost_frame(self):
        stream = {"time_base": "1/240", "avg_frame_rate": "240/1"}
        frames = [{"best_effort_timestamp": i} for i in range(10)]
        self.assertEqual(optical.camera_rate(stream, frames, 60), 240)
        with self.assertRaises(ValueError):
            optical.camera_rate(stream, frames[:5] + frames[6:], 60)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class VideoTest(unittest.TestCase):
    def test_local_lossless_video_with_offset_roi(self):
        root = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(dir=root) as folder:
            video = Path(folder) / "test recording.mkv"
            trace = Path(folder) / "trace.json"
            trace.write_text(json.dumps(benchmark(6)), encoding="utf-8")
            ids = [1] * 4 + [2] * 8 + [4] * 4 + [5] * 4 + [6] * 4
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "rawvideo",
                    "-pixel_format",
                    "gray",
                    "-video_size",
                    "340x12",
                    "-framerate",
                    "240",
                    "-i",
                    "-",
                    "-vf",
                    "pad=416:48:33:19",
                    "-c:v",
                    "ffv1",
                    str(video),
                ],
                input=b"".join(map(marker, ids)),
                check=True,
            )
            cli = [
                sys.executable,
                "-B",
                str(root / "optical.py"),
                str(video),
                str(trace),
            ]
            report = json.loads(
                subprocess.check_output(cli + ["--roi", "33,19,340,12"])
            )
            self.assertEqual(report["camera_frames"], len(ids))
            self.assertEqual(report["status"], "events_observed")
            self.assertEqual(
                {e["kind"] for e in report["events"]}, {"long_frame", "skipped_ids"}
            )
            for args in (
                ["--roi", "200,19,340,12"],
                ["--roi", "33,19,340,12", "--output", str(trace)],
            ):
                failed = subprocess.run(cli + args, capture_output=True, check=False)
                self.assertEqual(failed.returncode, 2)


if __name__ == "__main__":
    unittest.main()
