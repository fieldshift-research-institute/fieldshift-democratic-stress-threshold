"""The browser check three_tools_check.mjs compares the pages with numbers from the Python reference models.
This test recomputes those numbers. Rewrite the file with: python website/tests/test_three_tools_expected.py --write"""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "website" / "tests" / "browser" / "baselines" / "three_tools_expected.json"


def model(folder):
    name = "three_tools_" + folder.replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, ROOT / "lab" / folder / "model.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def expected():
    pi, cf, ts = model("power-index"), model("conflict-feedback"), model("two-stage-resilience")
    out = {"power-index": {}, "conflict-feedback": {}, "two-stage": {}}
    for name, w, quota, pairs in (("default", [30, 25, 15, 12, 10, 8], 51, []),
                                  ("restricted", [30, 25, 15, 12, 10, 8], 51, [[0, 1], [2, 3]]),
                                  ("dummies", [60, 20, 10, 5, 3, 2], 51, []),
                                  ("no_majority", [30, 25, 15, 12, 10, 8], 90, [[0, 1]])):
        r = pi.indices(w, quota / 100 * sum(w), pairs)
        ids = {f"pi-w{i}": str(x) for i, x in enumerate(w)}
        out["power-index"][name] = {
            "set": dict(ids, **{"pi-quota": str(quota)}), "pairs": [f"{i}-{j}" for i, j in pairs],
            "result": {k: r[k] for k in ("grand_coalition_wins", "weight_share", "banzhaf", "shapley_shubik", "dummies")}}
    keys = ("a", "b", "c", "d", "ua", "ub", "a0", "b0")
    for name, p in (("default", (0.5, 0.2, 0.5, 0.2, 0.05, 0.05, 0.1, 0.1)),
                    ("escalation", (0.9, 0.4, 0.9, 0.4, 0.05, 0.05, 0.1, 0.1)),
                    ("oscillation", (0.6, 0.5, 0.6, -0.5, 0.05, 0.1, 0.8, 0.2)),
                    ("outside", (0.5, 0.2, 0.5, 0.2, -0.1, -0.1, 0.5, 0.5))):
        r = cf.analyse(*p)
        out["conflict-feedback"][name] = {
            "set": {f"cf-{k}": str(v) for k, v in zip(keys, p)},
            "result": {k: r[k] for k in ("spectral_radius", "linear_stable", "fixed_point_unclipped",
                                         "fixed_point_inside_box", "clipping")}}
    for name, p in (("default", {}), ("no_signal", {"signal": 0.0}), ("strong_signal", {"signal": 2.0, "n": 600}),
                    ("other_seed", {"seed": 7})):
        out["two-stage"][name] = {"set": {f"ts-{k}": str(v) for k, v in p.items()}, "result": ts.run(p)["test"]}
    return out


def dump():
    return json.dumps(expected(), indent=1, sort_keys=True) + "\n"


class Expected(unittest.TestCase):
    def assertClose(self, a, b, path=""):
        if isinstance(a, dict):
            self.assertEqual(sorted(a), sorted(b), path)
            for k in a:
                self.assertClose(a[k], b[k], f"{path}/{k}")
        elif isinstance(a, list):
            self.assertEqual(len(a), len(b), path)
            for i, (x, y) in enumerate(zip(a, b)):
                self.assertClose(x, y, f"{path}/{i}")
        elif isinstance(a, float):
            self.assertAlmostEqual(a, b, delta=1e-9, msg=path)  # floating point only, as in the reference tests
        else:
            self.assertEqual(a, b, path)

    def test_file_equals_the_reference_models(self):
        self.assertClose(json.loads(dump()), json.loads(FILE.read_text(encoding="utf-8")))


if __name__ == "__main__":
    if "--write" in sys.argv:
        FILE.write_text(dump(), encoding="utf-8", newline="\n")
    else:
        unittest.main()
