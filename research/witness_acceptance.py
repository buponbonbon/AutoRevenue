"""Run a fresh acceptance panel only after a separately committed enrollment."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile

from research.continuation_data import parse
from research.witness_frontier_bench import ARMS, SEED, collect, dump
from research.witness_frontier_stats import report

RESERVATION = Path(__file__).with_name("WITNESS_ACCEPTANCE_LOCK.json")
ABLATIONS = {"coupon": "closed_cut", "cert_fixed": "fixed_max",
             "cert_fuse": "cert_closed", "cert_dp": "cert_fixed"}


def read_panel(path, p, declared):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != declared["sha256"]:
        raise ValueError("Unrecognized PSPLIB archive")
    seen = {}
    with ZipFile(path) as z:
        for member in z.infolist():
            # Compare declared group/instance numbers, not directory order.
            m = re.fullmatch(re.escape(p["release"]) + r"(\d+?)_(\d+)\.sm", member.filename)
            if not m or int(m[1]) not in p["groups"] or int(m[2]) != p["instance"]:
                continue
            group = int(m[1])
            if group in seen or member.file_size > 100_000:
                raise ValueError("Duplicate or unbounded specified member")
            data = z.read(member)
            if hashlib.sha256(data).hexdigest() != declared["instance_sha256"][str(group)]:
                raise ValueError("PSPLIB member differs from preregistration")
            seen[group] = parse(data.decode("ascii"))
    if set(seen) != set(p["groups"]) or len(seen) < 12:
        raise ValueError("Incomplete held-out set")
    return [(f'{p["release"]}-group-{g}', "psplib", seen[g]) for g in p["groups"]]


def development_qualification(path, focal, mandatory):
    measured = json.loads(path.read_bytes())["rows"]
    r = report({"development": measured}, focal, tuple(mandatory), draws=100)
    for metric, decisions in r["contrasts"].items():
        cutoff = -.05 if metric == "fault_p95_ms" else .03
        if any(a["ratio"] > cutoff for a in decisions.values()):
            return False
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("panel", choices=("PSPLIB-J90", "PSPLIB-J120"))
    ap.add_argument("preregistration", type=Path)
    ap.add_argument("development_result", type=Path)
    ap.add_argument("archive", type=Path)
    ap.add_argument("output", type=Path)
    a = ap.parse_args()
    journal = a.output.with_suffix(".partial.jsonl")
    if any(path.exists() for path in (a.output, a.output.with_suffix(".csv"), journal)):
        raise FileExistsError("Do not overwrite the locked measurement")
    # Prevent silent uncommitted edits to experimental logic at enrollment.
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    repo = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip())
    try:
        prereg_relative = a.preregistration.resolve().relative_to(repo).as_posix()
    except ValueError as ex:
        raise ValueError("Preregistration must be in the committed repository") from ex
    for path in (prereg_relative, "research"):
        if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=normal", "--", path], text=True):
            raise ValueError("Commit the exact protocol and code before opening the panel")
    captured = subprocess.check_output(["git", "show", f"{sha}:{prereg_relative}"])
    if captured != a.preregistration.read_bytes():
        raise ValueError("Trial plan is not immutable")
    fixed = json.loads(RESERVATION.read_bytes())
    trial = json.loads(captured)
    if hashlib.sha256(RESERVATION.read_bytes()).hexdigest() != trial["reservation_sha256"]:
        raise ValueError("Enrollment changed the reserved groups/analysis")
    if fixed["order_seed"] != SEED:
        raise ValueError("Unexpected seed")
    methods = fixed["verified_baselines"]
    focal, ablation = trial["candidate"], trial["ablation"]
    if focal not in fixed["mode_candidates"] or ablation not in ARMS or ablation != ABLATIONS[focal]:
        raise ValueError("Unknown focal or matched ablation")
    if hashlib.sha256(a.development_result.read_bytes()).hexdigest() != trial["development_sha256"]:
        raise ValueError("Wrong development result")
    if not development_qualification(a.development_result, focal, methods):
        raise ValueError("Development gate failed; the fresh archive was not opened")
    p = next(q for q in fixed["panels"] if q["name"] == a.panel)
    rows = read_panel(a.archive, p, trial["archives"][a.panel])
    modes = tuple(dict.fromkeys((*methods, focal, ablation)))
    result = collect(rows, p["layouts"], fixed["fault_cases"], modes, fixed["repeats"],
                     min_ipc=fixed["min_ipc"], depth=fixed["packet_depth"], journal=journal)
    result.update(config=dict(trial_revision=sha, panel=a.panel, focal=focal, ablation=ablation,
                              order_seed=SEED, groups=p["groups"], layouts=p["layouts"]))
    dump(result, a.output)


if __name__ == "__main__":
    main()
