"""Verify the stored study data and repeat the calculations from individual records."""

import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys

import numpy as np
from scipy.stats import binomtest

HERE = Path(__file__).resolve().parent
if not __debug__:
    sys.exit("Run without -O so the checks are active.")
if sys.version_info < (3, 12):
    sys.exit("Use Python 3.12 or newer.")


def lines(name):
    with (HERE / name).open(encoding="utf-8") as f:
        return [json.loads(row) for row in f]


def run(name, *args, expected=None):
    cmd = [sys.executable, "-B", HERE / name, *args]
    print("Checking", name, flush=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1")
    for option in ("KAN43_EVIDENCE", "KAN43_RUN", "INTENT_RUN", "NOTES_RUN", "ANSWER_WORK", "PYTHONPATH"):
        env.pop(option, None)
    if expected is None:
        subprocess.run(cmd, check=True, env=env, cwd=HERE)
        return
    data = subprocess.check_output(cmd, env=env, cwd=HERE)
    reference = (HERE / expected).read_bytes()
    if expected.endswith(".json"):
        assert json.loads(data) == json.loads(reference), name
    else:
        assert data == reference, name


for row in (HERE / "SHA256SUMS").read_text().splitlines():
    digest, filename = row.split("  ", 1)
    target = HERE / filename
    assert target.resolve().is_relative_to(HERE) and not target.is_symlink()
    with target.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != digest:
            raise SystemExit(f"Checksum mismatch: {filename}")
print("Checksums verified.", flush=True)

run("conversations/analyse.py", expected="conversations/results.json")
d = json.loads((HERE / "conversations/results.json").read_text())
resolved = sum(r["resolved"] for r in d["by_type"].values())
empty = sum(r["matched_empty"] for r in d["by_type"].values())
assert resolved == 96 and empty == 0
print(f"Follow-ups resolved: {resolved}/100 with context, {empty}/100 in empty chats.")

cases = lines("history/context-bridge.jsonl")
totals = {}
for r in cases:
    assert r["case"] not in totals.setdefault(r["mode"], {})
    totals[r["mode"]][r["case"]] = r["exact"]
assert len(totals) == 5 and all(len(v) == 12 for v in totals.values())
for mode, records in sorted(totals.items()):
    assert sum(records.values()) == (12 if mode == "previous" else 0)
    print(mode, sum(records.values()), "of", len(records))
rows = lines("history/history.jsonl")
assert rows.pop() == {"complete": True, "clean": True}
assert [r["case"] for r in rows] == list(range(24))
diffs = np.array([r["history"] - r["sink"] for r in rows])
assert np.isfinite(diffs).all()
boot = np.random.default_rng(3033).choice(diffs, size=(10000, len(rows)))
low, high = np.percentile(np.median(boot, axis=1), [2.5, 97.5])
median = statistics.median(diffs)
p = binomtest(int((diffs > 0).sum()), int((diffs != 0).sum())).pvalue
print(f"{len(rows)} storage pairs: median {median:.1f} ms, 95% CI [{low:.1f}, {high:.1f}] ms, sign test p={p:.4g}.")
assert [round(x, 1) for x in (median, low, high)] == [53.4, 50.2, 55.0] and p < .001

print("All checks passed.")
