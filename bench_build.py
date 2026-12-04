"""Benchmark set for naming: fnv_decomp functions whose real name came from the Xbox PDBs.

Each case hides the real name (replaced by FUN_<addr> in the code), keeps class, callers and callees,
and stores the answer. Deterministic sample: --n cases, bodies between --min/--max characters.
"""
import argparse
import json
import os
import random
import re

from fnvdecomp_extract import body_at, CALL, KEYWORDS

DEF = re.compile(r"^[^\s/#].*?\b(?:(\w+)::)?([A-Za-z_]\w*)\s*\([^;]*$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("out")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--min", type=int, default=250)
    ap.add_argument("--max", type=int, default=2500)
    a = ap.parse_args()

    cases = []
    for root, _, names in os.walk(os.path.join(a.repo, "src")):
        for n in names:
            if not n.endswith(".cpp") or "variant" in n:
                continue
            lines = open(os.path.join(root, n), encoding="utf-8", errors="replace").read().splitlines(True)
            for i, line in enumerate(lines):
                head = "".join(lines[max(0, i - 6):i])
                src = re.search(r"// src: XBOX_(?:RETAIL_|DEBUG_)?PDB (0x[0-9a-f]{8})", head)
                m = DEF.match(line)
                if not src or not m or "~" in line or "operator" in line:
                    continue
                cls, name = m.group(1) or "", m.group(2)
                if name == cls or name.startswith(("FUN_", "fnv_")) or len(name) < 5:
                    continue
                body = body_at(lines, i)
                if body is None or not (a.min <= len(body) <= a.max):
                    continue
                fake = "FUN_" + src.group(1)[2:]
                callees = [c for c in dict.fromkeys(CALL.findall(body)) if c not in KEYWORDS and c != name]
                cases.append({
                    "addr": fake, "name": fake, "unnamed": True, "size": len(body), "class": cls,
                    "callers": [], "callees": callees[:24],
                    "c": re.sub(r"\b%s\b" % re.escape(name), fake, body),
                    "answer": name,
                })
    random.Random(7).shuffle(cases)
    with open(a.out, "w", encoding="utf-8") as f:
        for c in cases[:a.n]:
            f.write(json.dumps(c) + "\n")
    print(f"{len(cases)} candidates, wrote {min(a.n, len(cases))} -> {a.out}")


if __name__ == "__main__":
    main()
