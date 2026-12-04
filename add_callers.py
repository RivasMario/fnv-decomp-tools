"""Fill "callers" (names of named functions that call it) for bench/pool cases from a fnv_decomp checkout.

A case's real name is looked up in every other function body; only the callers' names are kept, never their code.
"""
import json
import os
import re
import sys

from fnvdecomp_extract import body_at

DEF = re.compile(r"^[^\s/#].*?\b(?:(\w+)::)?([A-Za-z_]\w*)\s*\([^;]*$")
IDENT = re.compile(r"[A-Za-z_]\w*")


def main():
    repo, files = sys.argv[1], sys.argv[2:]
    callers = {}
    for root, _, names in os.walk(os.path.join(repo, "src")):
        for n in names:
            if not n.endswith(".cpp") or "variant" in n:
                continue
            lines = open(os.path.join(root, n), encoding="utf-8", errors="replace").read().splitlines(True)
            for i, line in enumerate(lines):
                m = DEF.match(line)
                if not m or m.group(2).startswith(("FUN_", "fnv_")) or m.group(2) in ("if", "for", "while"):
                    continue
                body = body_at(lines, i)
                if body is None:
                    continue
                for t in set(IDENT.findall(body)) - {m.group(2)}:
                    callers.setdefault(t, set()).add(m.group(2))
    for f in files:
        rows = [json.loads(l) for l in open(f, encoding="utf-8")]
        for r in rows:
            r["callers"] = sorted(callers.get(r["answer"], ()))[:8]
        with open(f, "w", encoding="utf-8") as out:
            out.writelines(json.dumps(r) + "\n" for r in rows)
        print(f, sum(bool(r["callers"]) for r in rows), "of", len(rows), "with callers")


if __name__ == "__main__":
    main()
