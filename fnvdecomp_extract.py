"""Pull still-unnamed functions (FUN_00xxxxxx) out of a fnv_decomp checkout as JSONL for llm_rename.py.

Skips what a guess should not touch: constructors/destructors, FUN_ names that are also types, and definitions
that already carry a `// pdb:` hint (those have a sourced name waiting, which beats a guess).
Every definition of one address (the repo keeps variant units) is listed under "sites" so the rename hits all.
"""
import argparse
import json
import os
import re
from collections import defaultdict

FUN = re.compile(r"\bFUN_00[0-9a-f]{6}\b")
DEF = re.compile(r"^[^\s/#].*?\b(?:(\w+)::)?(FUN_00[0-9a-f]{6})\s*\([^;]*$")
CALL = re.compile(r"\b([A-Za-z_]\w*)\s*\(")
KEYWORDS = {"if", "for", "while", "switch", "return", "sizeof", "static_cast", "reinterpret_cast", "const_cast"}


def body_at(lines, i):
    """Lines from the definition through its closing brace, or None for a declaration."""
    depth, started, out = 0, False, []
    for j in range(i, min(i + 2000, len(lines))):
        line = lines[j]
        out.append(line)
        if not started and line.rstrip().endswith(";"):
            return None
        depth += line.count("{") - line.count("}")
        started = started or "{" in line
        if started and depth <= 0:
            return "".join(out)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("out")
    a = ap.parse_args()

    files = []
    for top in ("src", "include"):
        for root, _, names in os.walk(os.path.join(a.repo, top)):
            files += [os.path.join(root, n) for n in names if n.endswith((".cpp", ".h"))]
    text = {f: open(f, encoding="utf-8", errors="replace").read() for f in files}

    types = set()
    refs = defaultdict(set)
    for f, t in text.items():
        types.update(re.findall(r"\b(?:struct|class|union)\s+(FUN_00[0-9a-f]{6})\b", t))
        types.update(re.findall(r"\b(FUN_00[0-9a-f]{6})::", t))
        for m in set(FUN.findall(t)):
            refs[m].add(os.path.relpath(f, a.repo).replace("\\", "/"))

    funcs = {}
    for f, t in text.items():
        if not f.endswith(".cpp"):
            continue
        lines = t.splitlines(keepends=True)
        for i, line in enumerate(lines):
            m = DEF.match(line)
            if not m or m.group(2) in types or "~" in line:
                continue
            cls, name = m.group(1), m.group(2)
            head = "".join(lines[max(0, i - 8):i])
            fnv = re.findall(r"// @fnv (0x[0-9a-f]{8})", head)
            if not fnv or int(fnv[-1], 16) != int(name[4:], 16) or "// pdb:" in head:
                continue
            body = body_at(lines, i)
            if body is None:
                continue
            # Compiler-made deleting destructors (`flags & 1` frees): named by their class, not guessed.
            if "operator delete" in body and re.search(r"&\s*1\b", body):
                continue
            site = {"file": os.path.relpath(f, a.repo).replace("\\", "/"), "line": i + 1}
            if name in funcs:
                funcs[name]["sites"].append(site)
                continue
            callees = [c for c in dict.fromkeys(CALL.findall(body)) if c not in KEYWORDS and c != name]
            funcs[name] = {
                "addr": name, "name": name, "unnamed": True, "size": len(body),
                "class": cls or "",
                "callers": sorted(refs[name])[:8],
                "callees": callees[:24],
                "c": body,
                "sites": [site],
            }

    with open(a.out, "w", encoding="utf-8") as out:
        for fn in funcs.values():
            out.write(json.dumps(fn) + "\n")
    print(f"{len(funcs)} functions, {sum(len(f['sites']) for f in funcs.values())} definitions -> {a.out}")


if __name__ == "__main__":
    main()
