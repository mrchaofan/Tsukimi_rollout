"""Check the archived project, per-actor sequences and image snapshots."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path

root = Path(__file__).resolve().parents[1]
lm = root / "LM"


def check(path, expected):
    p = root / path
    buf = os.fsencode(os.readlink(p)) if p.is_symlink() else p.read_bytes()
    if sha256(buf).hexdigest() != expected:
        raise ValueError(f"Checksum mismatch for {path}")


files = (lm / "project.sha256").read_text(encoding="utf-8").splitlines()
for line in files:
    digest, name = line.split("  ", 1)
    check(name, digest)
run = json.loads((lm / "run.json").read_text(encoding="utf-8"))
counts, images, seq = Counter(), Counter(), defaultdict(list)
for line in (lm / "trajectory.jsonl").read_text(encoding="utf-8").splitlines():
    row = json.loads(line)
    actor = row["actor"]
    counts[row["type"]] += 1
    seq[actor].append(row["sequence"])
    if row["type"] == "ImageView":
        check(row["snapshot"], row["sha256"])
        images[actor] += 1
if len(files) != 1496 or counts != run["counts"] or sum(counts.values()) != run["events"]:
    raise ValueError("Unexpected archive counts")
for thread in run["threads"]:
    actor = thread["actor"]
    if (sorted(seq[actor]) != list(range(1, thread["events"]+1))
            or images[actor] != thread["images"]):
        raise ValueError(f"Incomplete trajectory for {actor}")
print(f"Verified {len(files)} project files, {sum(counts.values())} events and {sum(images.values())} images.")
