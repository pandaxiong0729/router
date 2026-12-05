"""Measure one parameter-route workload using the same harness for each revision."""
import json
import math
import os
from pathlib import Path
import platform
from statistics import median
import subprocess


workspace = Path.cwd()
harness = workspace / "harness"
revisions = {"base": "base", "base_repeat": "base", "previous": "previous", "updated": "updated"}
workload = {"name": "match", "parameters": {"routeCount": 10, "kind": "parameter"}}
env = dict(os.environ, TS_NODE_PROJECT="tsconfig.bench.json")
orders = [
    ["base", "base_repeat", "updated", "previous"],
    ["base_repeat", "previous", "base", "updated"],
    ["previous", "updated", "base_repeat", "base"],
    ["updated", "base", "previous", "base_repeat"],
]
# Each revision occupies every position equally. Reverse the order in the second block.
rounds = orders + [list(reversed(order)) for order in reversed(orders)]
samples = []
for order in rounds:
    row = {}
    for label in order:
        result = subprocess.check_output([
            "node", "--require", "ts-node/register", "tests/bench/index.ts",
            "--sample", str(workspace / revisions[label]), json.dumps(workload),
        ], cwd=harness, env=env, timeout=35, text=True)
        value = json.loads(result)["metrics"]["matchUs"]
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"Invalid match time for {label}: {value}")
        row[label] = value
    samples.append(row)
    print(json.dumps(row), flush=True)

medians = {label: median(row[label] for row in samples) for label in revisions}
paired = {
    f"{a}_vs_{b}": [100 * (row[a] / row[b] - 1) for row in samples]
    for a, b in [("updated", "base"), ("base_repeat", "base"), ("updated", "previous")]
}
sha = {
    label: subprocess.check_output(["git", "-C", folder, "rev-parse", "HEAD"], text=True).strip()
    for label, folder in revisions.items()
}
record = {
    "workload": workload, "node": subprocess.check_output(["node", "-v"], text=True).strip(),
    "os": platform.platform(), "runner_image": os.getenv("ImageVersion"), "revisions": sha,
    "orders": rounds, "samples_us": samples, "median_us": medians, "paired_differences_pct": paired,
}
(workspace / "parameter-route-samples.json").write_text(json.dumps(record, indent=2) + "\n")
summary = ["| Revision | Median match time (µs) |", "| --- | ---: |"]
summary.extend(f"| {label} | {value:.4f} |" for label, value in medians.items())
summary.extend(["", "Eight fresh processes per revision on one runner. Each process checks the matched layer before timing."])
with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as report:
    print("\n".join(summary), file=report)
