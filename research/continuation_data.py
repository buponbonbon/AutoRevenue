"""Pinned, read-only ingest of public single-mode PSPLIB project DAGs."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile


MANIFEST = Path(__file__).with_name("continuation_manifest.json")


def parse(text: str):
    """Keep precedence/duration only, and drop the two zero-cost dummy nodes."""
    if "PRECEDENCE RELATIONS:" not in text or "REQUESTS/DURATIONS:" not in text:
        raise ValueError("Unrecognized project file")
    ptext = text.split("PRECEDENCE RELATIONS:", 1)[1].split("REQUESTS/DURATIONS:", 1)[0]
    dtext = text.split("REQUESTS/DURATIONS:", 1)[1].split("RESOURCEAVAILABILITIES:", 1)[0]
    descendants = {}
    length = {}
    for line in ptext.splitlines():
        fields = line.split()
        if fields and all(s.isdigit() for s in fields):
            i, modes, count, *nexts = map(int, fields)
            if modes != 1 or len(nexts) != count or i in descendants:
                raise ValueError("Invalid precedence line")
            descendants[i] = tuple(nexts)
    for line in dtext.splitlines():
        fields = line.split()
        if fields and all(s.isdigit() for s in fields):
            i, mode, t, *_ = map(int, fields)
            if mode != 1 or i in length:
                raise ValueError("Invalid duration line")
            length[i] = t
    if length.keys() != descendants.keys() or not length:
        raise ValueError("Precedence/duration task mismatch")
    start, end = min(length), max(length)
    dummy = {start, end}
    if {i for i, t in length.items() if t == 0} != dummy or descendants[end]:
        raise ValueError("Unexpected dummy tasks")
    parents = {i: [] for i in length}
    for i, cs in descendants.items():
        for j in cs:
            if j not in parents or j <= i:
                raise ValueError("Unknown/out-of-order successor")
            if i not in dummy:
                parents[j].append(str(i))
    return tuple((str(i), 1000 * length[i], tuple(parents[i])) for i in sorted(length) if i not in dummy)


def load(root, *, download=False, manifest=MANIFEST):
    source = json.loads(manifest.read_bytes())
    path = root / source["archive"]
    if not path.exists() and download:
        with urlopen(source["url"], timeout=40) as reply:
            raw = reply.read(10_000_000)
        if hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError("Archive changed")
        root.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    if hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
        raise ValueError("PSPLIB archive checksum mismatch")
    output = []
    with ZipFile(path) as z:
        for item in source["instances"]:
            name = item["path"]
            if re.fullmatch(r"j(?:30|60)[0-9]+_[0-9]+\.sm", name) is None:
                raise ValueError("Expected one declared single-mode project file")
            raw = z.read(name)
            if hashlib.sha256(raw).hexdigest() != item["sha256"]:
                raise ValueError("Pinned instance differs")
            output.append((item["family"], "psplib", parse(raw.decode("ascii"))))
    return output
