import json
from pathlib import Path
import subprocess
import sys
import unittest

from ceiling import estimate

HERE = Path(__file__).resolve().parent
ROOM = dict(length_cm=300, width_cm=400, install_chandelier=False)


def cli(*args):
    return subprocess.run([sys.executable, str(HERE / "ceiling.py"), *args],
                          capture_output=True, text=True, cwd=HERE.parent)


class CeilingTests(unittest.TestCase):
    def test_public_examples(self):
        for case in json.loads((HERE / "examples.json").read_text(encoding="utf-8")):
            with self.subTest(room=case["room"]):
                result = estimate(case["room"])
                k = result["kopecks"]
                self.assertEqual([k[x] for x in ("materials_total", "labor_total", "subtotal", "total")],
                                 [case[x+"_rub"]*100 for x in ("materials", "labor", "subtotal", "total")])
                self.assertEqual(k["subtotal"] + k["minimum_adjustment"], k["total"])
                self.assertEqual(result["checked"], "2026-12-27")

    def test_geometry_and_breakdown(self):
        r = estimate(ROOM)
        self.assertEqual((r["area_cm2"], r["perimeter_cm"], r["corners"]), (120000, 1400, 4))
        self.assertEqual(r["kopecks"]["materials"], dict(fabric=300000, profile=42000))
        self.assertEqual(r["kopecks"]["labor"], dict(fabric_install=540000,
                         profile_install=168000, corners=60000, chandelier=0))
        self.assertEqual(r["kopecks"]["minimum_adjustment"], 90000)

    def test_minimum_applied_last(self):
        a = estimate(ROOM)["kopecks"]
        b = estimate(dict(ROOM, install_chandelier=True))["kopecks"]
        self.assertEqual(b["subtotal"] - a["subtotal"], 100000)
        self.assertEqual(b["total"] - a["total"], 10000)

    def test_half_kopeck(self):
        k = estimate(dict(ROOM, length_cm=301, width_cm=401))["kopecks"]
        self.assertEqual(k["materials"]["fabric"], 301753)
        self.assertEqual(k["labor"]["fabric_install"], 543155)

    def test_rotation(self):
        self.assertEqual(estimate(ROOM)["kopecks"],
                         estimate(dict(ROOM, length_cm=400, width_cm=300))["kopecks"])

    def test_invalid_inputs(self):
        for room in [None, {}, dict(ROOM, corners=5), dict(ROOM, install_chandelier=1),
                     *[dict(ROOM, width_cm=x) for x in (-1, 0, True, 2.5, "300", 10001)]]:
            with self.subTest(room=room), self.assertRaises(ValueError):
                estimate(room)

    def test_perimeter_80_m(self):
        room = dict(ROOM, length_cm=2000, width_cm=2000)
        result = estimate(room)
        self.assertEqual(result["perimeter_cm"], 8000)
        self.assertEqual(result["kopecks"]["labor"]["profile_install"], 960000)
        run = cli("2000", "2000", "--json")
        self.assertEqual(run.returncode, 0)
        self.assertEqual(json.loads(run.stdout), result)

    def test_perimeter_80_02_m(self):
        for install in (False, True):
            room = dict(length_cm=2000, width_cm=2001, install_chandelier=install)
            with self.assertRaisesRegex(ValueError, "индивидуальный расчёт.*акция"):
                estimate(room)
        for flags in ([], ["--json"], ["--chandelier", "--json"]):
            run = cli("2000", "2001", *flags)
            self.assertEqual(run.returncode, 2)
            self.assertEqual(run.stdout, "")
            self.assertIn("индивидуальный расчёт", run.stderr)
            self.assertIn("акция", run.stderr)
            self.assertNotIn("₽", run.stderr)

    def test_cli(self):
        self.assertEqual(json.loads(cli("300","400","--json").stdout), estimate(ROOM))
        self.assertIn("12 100,00 ₽", cli("300","400","--chandelier").stdout)
        self.assertIn("14 200,00 ₽", cli("400","400").stdout)
        self.assertEqual(cli("0","400").returncode, 2)
