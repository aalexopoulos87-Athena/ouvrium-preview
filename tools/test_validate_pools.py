#!/usr/bin/env python3
"""Tests for the config-driven pool validator.

Usage: python3 tools/test_validate_pools.py
Uses generated stock data, so it does not need the store inventory export.
"""
import copy
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
VALIDATOR = HERE / "validate_pools.py"
ORIGINAL = [
    "Pokémon $5", "Yu-Gi-Oh! $5", "Gundam $5", "Pokémon $10", "Yu-Gi-Oh! $10",
    "One Piece $10", "Pokémon $25", "Yu-Gi-Oh! $25", "One Piece $25",
    "All games $50", "All games $100",
]
FIELDS = ["pack", "tier", "product_id", "product_name", "set", "game", "copies_reserved", "listed_price"]
ODDS = {"Floor": 0.50, "Near": 0.20, "Hit": 0.24, "Big": 0.045, "Top": 0.015}
VALUES = {"Floor": 0.42, "Near": 0.80, "Hit": 1.30, "Big": 2.80, "Top": 6.00}


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def synthetic(name="Synthetic A", price=10, prefix=None):
    prefix = prefix or name.replace(" ", "-")
    floor = 0.40 if price >= 25 else 0.30
    ranges = {
        "Floor": (floor, 0.60, False),
        "Near": (0.60, 1.00, False),
        "Hit": (1.00, 1.75, True),
        "Big": (2.00, 4.00, True),
        "Top": (5.00, 8.00, True),
    }
    pack = {
        "id": name, "price": price, "live": True, "run": 5, "floor": floor,
        "pool_file": prefix + ".csv",
        "caps": {"Hit": 1.75, "Big": 4, "Top": 8},
        "odds": dict(ODDS),
        "tiers": {t: {"min": round(lo * price, 4), "max": round(hi * price, 4),
                      "max_inclusive": inc, "copies": 1}
                  for t, (lo, hi, inc) in ranges.items()},
    }
    rows = [{
        "pack": name, "tier": t, "product_id": prefix + "-" + t,
        "product_name": name + " " + t, "set": "Test", "game": "Test",
        "copies_reserved": "1", "listed_price": str(round(VALUES[t] * price, 2)),
    } for t in ODDS]
    return pack, rows


class ValidatePoolsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.config_path = self.dir / "packs.json"
        self.stock_path = self.dir / "stock.csv"
        self.packs = []
        self.rows = {}
        self.stock = Counter()
        self.add_synthetic()

    def add_synthetic(self, name="Synthetic A", price=10, shared=None):
        pack, rows = synthetic(name, price)
        pack["pool_file"] = str(self.dir / (shared or pack["pool_file"]))
        self.packs.append(pack)
        self.rows[name] = rows
        for r in rows:
            self.stock[r["product_id"]] += int(r["copies_reserved"])
        return pack, rows

    def row(self, tier, name="Synthetic A"):
        return next(r for r in self.rows[name] if r["tier"] == tier)

    def save(self):
        files = {}
        for p in self.packs:
            files.setdefault(p["pool_file"], []).extend(self.rows.get(p["id"], []))
        for path, rows in files.items():
            write_csv(path, FIELDS, rows)
        self.config_path.write_text(json.dumps({"packs": self.packs}, ensure_ascii=False), encoding="utf-8")
        write_csv(self.stock_path, ["Product ID", "Total Qty"],
                  [{"Product ID": k, "Total Qty": v} for k, v in sorted(self.stock.items())])

    def execute(self, args, env_stock=True, validator=VALIDATOR):
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.pop("STOCK_EXPORT_PATH", None)
        if env_stock:
            env["STOCK_EXPORT_PATH"] = str(self.stock_path)
        return subprocess.run([sys.executable, str(validator)] + [str(a) for a in args],
                              cwd=self.dir, env=env, capture_output=True, text=True)

    def run_validator(self):
        self.save()
        return self.execute(["--config", self.config_path])

    def assertPasses(self, result=None):
        result = result or self.run_validator()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def assertFails(self, message, result=None):
        result = result or self.run_validator()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(message, result.stdout, result.stdout + result.stderr)
        return result

    def test_original_eleven_packs_match_baseline(self):
        config = json.loads((HERE / "packs.json").read_text(encoding="utf-8"))
        packs = [p for p in config["packs"] if p["id"] in ORIGINAL]
        self.assertEqual([p["id"] for p in packs], ORIGINAL)
        rows = [r for r in read_csv(HERE / "reserved_pools.csv") if r["pack"] in ORIGINAL]
        pool = self.dir / "original.csv"
        write_csv(pool, FIELDS, rows)
        for p in packs:
            source = ROOT / p["pool_file"]
            self.assertEqual(source.resolve(), (HERE / "reserved_pools.csv").resolve())
            self.assertTrue(p.get("live", True))
            p["pool_file"] = str(pool)
        counts = Counter()
        for r in rows:
            counts[r["product_id"]] += int(r["copies_reserved"])
        self.packs, self.rows, self.stock = packs, {p["id"]: [] for p in packs}, counts
        for r in rows:
            self.rows[r["pack"]].append(r)
        self.save()
        expected = (HERE / "validate_pools_baseline.txt").read_text(encoding="utf-8")
        for args, use_env in [
            ([], True),
            ([pool], True),
            ([pool, self.stock_path], False),
        ]:
            with self.subTest(args=len(args), env=use_env):
                result = self.execute(["--config", self.config_path] + args, env_stock=use_env)
                self.assertPasses(result)
                actual = result.stdout.replace(str(self.stock_path), "<STOCK>").replace(str(pool), "<POOL>")
                self.assertEqual(actual, expected)

    def test_default_cli_uses_repository_config(self):
        repo = self.dir / "repo"
        (repo / "tools").mkdir(parents=True)
        shutil.copy(VALIDATOR, repo / "tools/validate_pools.py")
        shutil.copy(HERE / "packs.json", repo / "tools/packs.json")
        shutil.copy(HERE / "reserved_pools.csv", repo / "tools/reserved_pools.csv")
        # Copy any additional configured pool files as well.
        config = json.loads((HERE / "packs.json").read_text(encoding="utf-8"))
        stock = Counter()
        for name in sorted({p["pool_file"] for p in config["packs"]}):
            dest = repo / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copy(ROOT / name, dest)
            for r in read_csv(dest):
                stock[r["product_id"]] += int(r["copies_reserved"])
        self.stock = stock
        write_csv(self.stock_path, ["Product ID", "Total Qty"],
                  [{"Product ID": k, "Total Qty": v} for k, v in sorted(stock.items())])
        result = self.assertPasses(self.execute([], validator=repo / "tools/validate_pools.py"))
        for p in config["packs"]:
            self.assertIn("[PASS] " + p["id"] + ":", result.stdout)

    def test_synthetic_extra_pack_passes_alongside_existing_pack(self):
        self.add_synthetic("Synthetic B", price=25)
        result = self.assertPasses()
        self.assertIn("[PASS] Synthetic A:", result.stdout)
        self.assertIn("[PASS] Synthetic B:", result.stdout)

    def test_synthetic_extra_pack_in_shared_pool_passes(self):
        self.add_synthetic("Synthetic B", shared="Synthetic-A.csv")
        self.assertPasses()
        # Explicit first argument still overrides the shared pool.
        pool = self.packs[0]["pool_file"]
        self.assertPasses(self.execute([pool, self.stock_path, "--config", self.config_path]))

    def test_explicit_pool_override_keeps_other_configured_pools(self):
        self.add_synthetic("Synthetic B")
        self.save()
        override = self.dir / "override.csv"
        shutil.copy(self.packs[0]["pool_file"], override)
        result = self.assertPasses(self.execute(["--config", self.config_path, override, self.stock_path]))
        self.assertIn("[PASS] Synthetic B:", result.stdout)

        combined = self.dir / "combined.csv"
        write_csv(combined, FIELDS, self.rows["Synthetic A"] + self.rows["Synthetic B"])
        self.assertPasses(self.execute(["--config", self.config_path, combined, self.stock_path]))

    def test_stock_argument_overrides_environment(self):
        self.save()
        self.assertPasses(self.execute(["--config", self.config_path, self.packs[0]["pool_file"], self.stock_path]))
        result = self.execute(["--config", self.config_path, self.packs[0]["pool_file"], self.dir / "absent.csv"])
        self.assertFails("STOCK CHECK: NOT RUN", result)
        self.assertFails("STOCK CHECK: NOT RUN", self.execute(["--config", self.config_path], env_stock=False))
        # A valid second argument takes priority over a missing environment export.
        self.assertPasses(self.execute(["--config", self.config_path, self.packs[0]["pool_file"], self.stock_path],
                                       env_stock=False))

    def test_ev_too_low_fails(self):
        for t, v in {"Floor": 3, "Near": 6, "Hit": 10, "Big": 20, "Top": 50}.items():
            self.row(t)["listed_price"] = str(v)
        self.assertFails("outside 88-92%")

    def test_ev_too_high_fails(self):
        for t, v in {"Floor": 5.9, "Near": 9.9, "Hit": 17.5, "Big": 40, "Top": 80}.items():
            self.row(t)["listed_price"] = str(v)
        self.assertFails("outside 88-92%")

    def test_floor_below_30_percent_fails(self):
        self.row("Floor")["listed_price"] = "2.99"
        self.packs[0]["tiers"]["Floor"]["min"] = 0
        self.packs[0]["floor"] = 0
        self.assertFails("below the floor $3.00")

    def test_floor_below_40_percent_at_25_fails(self):
        self.packs, self.rows, self.stock = [], {}, Counter()
        pack, _ = self.add_synthetic("Synthetic A", price=25)
        self.assertPasses()
        self.row("Floor")["listed_price"] = "9.99"
        pack["tiers"]["Floor"]["min"] = 0
        pack["floor"] = 0.30
        self.assertFails("below the floor $10.00")

    def test_exclusive_tier_band_fails(self):
        self.row("Floor")["listed_price"] = "6.00"
        self.assertFails("Floor: Synthetic A Floor $6.00 outside spec band")

    def test_inclusive_tier_band_boundary_passes_and_above_fails(self):
        self.row("Top")["listed_price"] = "80"
        self.packs[0]["caps"]["Top"] = 9
        self.row("Floor")["listed_price"] = "3.6"
        result = self.run_validator()
        self.assertNotIn("outside spec band", result.stdout)
        self.row("Top")["listed_price"] = "80.01"
        self.assertFails("Top: Synthetic A Top $80.01 outside spec band")

    def test_cap_fails(self):
        self.packs[0]["caps"]["Top"] = 5.5
        self.assertFails("Top: Synthetic A Top $60.00 above cap 5.5x")

    def test_share_at_or_above_price_fails(self):
        self.packs[0]["tiers"]["Hit"]["min"] = 6
        self.row("Hit")["listed_price"] = "9"
        result = self.assertFails("not about 30%")
        self.assertIn("pulls at or above price 6.0%", result.stdout)

    def test_odds_change_affects_validation(self):
        self.packs[0]["odds"] = {"Floor": 0.40, "Near": 0.20, "Hit": 0.34, "Big": 0.045, "Top": 0.015}
        result = self.assertFails("pulls at or above price 40.0%")
        self.assertNotIn("FAIL: Synthetic", result.stdout)

    def test_tier_copy_count_mismatch_fails(self):
        self.packs[0]["tiers"]["Floor"]["copies"] = 2
        self.assertFails("Floor: 1 copies reserved, spec says 2")

    def test_run_size_above_reserved_copies_fails(self):
        self.packs[0]["run"] = 6
        self.assertFails("reserved copies 5 below run size 6")

    def test_copies_above_stock_fail(self):
        self.stock["Synthetic-A-Top"] = 0
        self.assertFails("Over-reserved products (sum of reserved copies > stock): 1")

    def test_product_missing_from_stock_fails(self):
        del self.stock["Synthetic-A-Top"]
        self.assertFails("Products not found in the stock export: 1")

    def share_top(self, name="Synthetic B", shared=None):
        pack, _ = self.add_synthetic(name, shared=shared)
        row = self.row("Top", name)
        del self.stock[row["product_id"]]
        row["product_id"] = self.row("Top")["product_id"]
        return pack

    def test_double_reservation_across_live_packs_fails(self):
        pack = self.share_top()
        for shared in (False, True):
            with self.subTest(shared=shared):
                if shared:
                    pack["pool_file"] = self.packs[0]["pool_file"]
                result = self.assertFails("Over-reserved products (sum of reserved copies > stock): 1")
                self.assertIn("reserved 2 across Synthetic A, Synthetic B; stock 1", result.stdout)
                self.assertIn("[PASS] Synthetic A:", result.stdout)
                self.assertIn("[PASS] Synthetic B:", result.stdout)

    def test_split_product_within_stock_passes(self):
        self.share_top()
        self.stock["Synthetic-A-Top"] = 2
        self.assertPasses()

    def test_non_live_pack_is_excluded_from_cross_pack_total_but_checked(self):
        pack = self.share_top()
        pack["live"] = False
        self.assertPasses()
        self.row("Hit", "Synthetic B")["listed_price"] = "20"
        self.assertFails("Hit: Synthetic B Hit $20.00 above cap")
        self.row("Hit", "Synthetic B")["listed_price"] = "13"
        self.stock["Synthetic-B-Floor"] = 0
        self.assertFails("Synthetic B (not live)")

    def test_pack_is_live_by_default(self):
        pack = self.share_top()
        del pack["live"]
        self.assertFails("Over-reserved products (sum of reserved copies > stock): 1")

    def test_unknown_pack_fails(self):
        self.save()
        _, extra = synthetic("Unknown pack", prefix="unknown")
        path = self.packs[0]["pool_file"]
        write_csv(path, FIELDS, self.rows["Synthetic A"] + extra)
        for r in extra:
            self.stock[r["product_id"]] = 1
        write_csv(self.stock_path, ["Product ID", "Total Qty"],
                  [{"Product ID": k, "Total Qty": v} for k, v in sorted(self.stock.items())])
        for args in ([], [path, self.stock_path]):
            with self.subTest(args=len(args)):
                self.assertFails("rows for packs not in the lineup: ['Unknown pack']",
                                 self.execute(["--config", self.config_path] + args))

    def test_unknown_and_missing_tiers_fail(self):
        self.row("Top")["tier"] = "Other"
        result = self.assertFails("unknown tier label(s): ['Other']")
        self.assertIn("missing tier(s): ['Top']", result.stdout)

    def test_rows_in_wrong_pool_file_fail(self):
        self.add_synthetic("Synthetic B")
        self.save()
        a = self.packs[0]["pool_file"]
        write_csv(a, FIELDS, self.rows["Synthetic A"] + [copy.deepcopy(self.rows["Synthetic B"][0])])
        self.assertFails("outside its configured pool file",
                         self.execute(["--config", self.config_path]))

    def test_negative_copies_fail(self):
        extra = copy.deepcopy(self.row("Top"))
        extra["copies_reserved"] = "-1"
        self.rows["Synthetic A"].append(extra)
        self.assertFails("negative reserved copies")

    def test_invalid_config_fails(self):
        self.save()
        valid = copy.deepcopy(self.packs)
        cases = {
            "duplicate pack id": valid + [copy.deepcopy(valid[0])],
            "non-empty": [],
        }
        bad_odds = copy.deepcopy(valid)
        bad_odds[0]["odds"]["Floor"] = 0.4
        cases["tier odds must sum to 1"] = bad_odds
        bad_cap = copy.deepcopy(valid)
        del bad_cap[0]["caps"]["Top"]
        cases["missing cap for Top"] = bad_cap
        for message, packs in cases.items():
            with self.subTest(message=message):
                self.config_path.write_text(json.dumps({"packs": packs}), encoding="utf-8")
                self.assertFails(message, self.execute(["--config", self.config_path]))
        self.assertFails("cannot read pack config",
                         self.execute(["--config", self.dir / "missing.json"]))


if __name__ == "__main__":
    unittest.main()
