#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract MoltenVK frame and activity reports as JSON lines.

Enable MVK_CONFIG_PERFORMANCE_TRACKING=1,
MVK_CONFIG_ACTIVITY_PERFORMANCE_LOGGING_STYLE=0,
MVK_CONFIG_PERFORMANCE_LOGGING_FRAME_COUNT=120 and LOG_LEVEL=3
(the full last variable is MVK_CONFIG_LOG_LEVEL) in the app's environment.
Export the device console to a text file, then run:
    python3 Scripts/mvk_ios_perf.py device.log > performance.jsonl
    python3 Scripts/mvk_ios_perf.py --self-test

Records retain source line numbers and reported values; averages are not
per-frame measurements and must not be interpreted as percentiles.
"""

import argparse
import json
import math
import re
import sys
import unittest

NUMBER = r"(?:\d+(?:\.\d+)?|inf|nan)"
FRAME = re.compile(
    rf"Performance statistics reporting every:\s*(\d+) frames, "
    rf"avg FPS:\s*({NUMBER}), elapsed time:\s*({NUMBER}) seconds:", re.I
)
ACTIVITY = re.compile(
    rf"(?P<activity>Frame interval|Retrieve a CAMetalDrawable|"
    rf"Execute a MTLCommandBuffer on GPU|GPU memory allocated)"
    rf"(?: performance)?\s+avg:\s*(?P<average>{NUMBER})\s*(?P<unit>ms|MB),"
    rf"\s*latest:\s*(?P<latest>{NUMBER})\s*(?P=unit),"
    rf"\s*prev:\s*(?P<previous>{NUMBER})\s*(?P=unit),"
    rf"\s*min:\s*(?P<minimum>{NUMBER})\s*(?P=unit),"
    rf"\s*max:\s*(?P<maximum>{NUMBER})\s*(?P=unit),"
    rf"\s*count:\s*(?P<count>\d+)(?!\d)", re.I
)


def finite_number(value):
    number = float(value)
    return number if math.isfinite(number) else None


def records(lines):
    for line_number, line in enumerate(lines, 1):
        frame = FRAME.search(line)
        if frame:
            yield {"line": line_number, "kind": "frame_report",
                   "report_every_frames": int(frame[1]),
                   "reported_avg_fps": finite_number(frame[2]),
                   "elapsed_seconds": finite_number(frame[3])}
            continue
        activity = ACTIVITY.search(line)
        if activity:
            values = activity.groupdict()
            yield {"line": line_number, "kind": "activity_report",
                   "activity": values["activity"], "unit": values["unit"],
                   "count": int(values["count"]),
                   **{key: finite_number(values[key]) for key in
                      ("average", "latest", "previous", "minimum", "maximum")}}


class ParserTests(unittest.TestCase):
    def test_prefixed_frame(self):
        result = list(records(["unrelated", "[mvk-info] Performance statistics reporting every: 120 frames, avg FPS: 59.97, elapsed time: 4.001 seconds:"]))
        self.assertEqual(result, [{"line": 2, "kind": "frame_report",
                                  "report_every_frames": 120,
                                  "reported_avg_fps": 59.97,
                                  "elapsed_seconds": 4.001}])

    def test_activity_units(self):
        result = list(records([
            "[mvk-info] Frame interval    avg: 16.700 ms, latest: 17.000 ms, prev: 16.000 ms, min: 15.000 ms, max: 21.000 ms, count: 120",
            "[mvk-info] GPU memory allocated avg:   64 MB, latest: 65 MB, prev: 63 MB, min: 32 MB, max: 72 MB, count: 12",
        ]))
        self.assertEqual([(r["unit"], r["average"], r["count"]) for r in result],
                         [("ms", 16.7, 120), ("MB", 64.0, 12)])

    def test_nonfinite(self):
        result = list(records(["Performance statistics reporting every: 1 frames, avg FPS: inf, elapsed time: 0.000 seconds:"]))
        self.assertIsNone(result[0]["reported_avg_fps"])
        json.dumps(result, allow_nan=False)

    def test_incomplete_or_unrelated(self):
        self.assertEqual(list(records(["FPS: 60", "Frame interval avg: 1 ms", ""])), [])


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("log", nargs="?", help="UTF-8 device console log (or - for stdin)")
    parser.add_argument("--self-test", action="store_true", help="run parser regression tests")
    args = parser.parse_args()
    if args.self_test:
        return 0 if unittest.TextTestRunner().run(
            unittest.defaultTestLoader.loadTestsFromTestCase(ParserTests)).wasSuccessful() else 1
    if args.log is None:
        parser.error("a log path or --self-test is required")
    found = False
    try:
        stream = sys.stdin if args.log == "-" else open(args.log, encoding="utf-8", errors="replace")
        try:
            for record in records(stream):
                print(json.dumps(record, allow_nan=False))
                found = True
        finally:
            if stream is not sys.stdin:
                stream.close()
    except OSError as error:
        print(f"Cannot process log: {error}", file=sys.stderr)
        return 2
    if not found:
        print("No supported MoltenVK performance reports found.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
