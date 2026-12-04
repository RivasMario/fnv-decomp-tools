"""Write llm_rename.py's guesses into a fnv_decomp checkout.

For each FUN_00xxxxxx with a usable guess:
  - the identifier is replaced everywhere in src/, include/ and build/units.json (the decorated names there carry it
    verbatim, so the check finds the function at the same address under its new name);
  - `// src: GUESS 0x00xxxxxx (confidence: <level>)` goes on the line before every definition, as README asks.
Names already used anywhere in the tree get the address appended, so no rename can collide.
"""
import argparse
import json
import os
import re

IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{2,80}$")


def clean(name, cls):
    name = name.split("::")[-1]
    if cls:
        for prefix in (cls + "__", cls + "_"):
            if name.startswith(prefix):
                name = name[len(prefix):]
    return name.replace("__", "_")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("extracted", help="out-fnvdecomp.jsonl from fnvdecomp_extract.py")
    ap.add_argument("names", help="names-fnvdecomp.jsonl from llm_rename.py")
    ap.add_argument("--min-confidence", choices=("low", "medium", "high"), default="medium")
    a = ap.parse_args()
    rank = {"low": 0, "medium": 1, "high": 2}

    fns = {json.loads(l)["addr"]: json.loads(l) for l in open(a.extracted, encoding="utf-8")}
    paths = [os.path.join(a.repo, "build", "units.json")]
    for top in ("src", "include"):
        for root, _, names in os.walk(os.path.join(a.repo, top)):
            paths += [os.path.join(root, n) for n in names if n.endswith((".cpp", ".h"))]
    text = {p: open(p, encoding="utf-8", newline="").read() for p in paths}
    used = set()
    for t in text.values():
        used.update(re.findall(r"[A-Za-z_]\w*", t))

    renames, markers = {}, {}
    for line in open(a.names, encoding="utf-8"):
        g = json.loads(line)
        fn = fns.get(g["addr"])
        if not fn or rank[g.get("confidence", "low")] < rank[a.min_confidence]:
            continue
        name = clean(g["name"], fn["class"])
        if not IDENT.match(name) or re.search(r"FUN_|DAT_|fnv_|^Class|[0-9a-f]{6}", name):
            continue
        # A model's guess is never better than medium: what the code does, not why (README's scale).
        g["confidence"] = "medium" if g["confidence"] == "high" else g["confidence"]
        if name in used or name in renames.values():
            name = f"{name}_{fn['addr'][4:]}"
            if name in used:
                continue
        renames[fn["addr"]] = name
        addr = "0x" + fn["addr"][4:]
        for site in fn["sites"]:
            markers.setdefault(site["file"], []).append(
                (site["line"], f"// src: GUESS {addr} (confidence: {g['confidence']})"))

    if not renames:
        print("nothing to apply")
        return
    pattern = re.compile(r"\b(" + "|".join(map(re.escape, renames)) + r")\b")
    changed = 0
    for p, t in text.items():
        rel = os.path.relpath(p, a.repo).replace("\\", "/")
        if rel in markers:
            nl = "\r\n" if "\r\n" in t else "\n"
            lines = t.split(nl)
            for lineno, marker in sorted(markers[rel], reverse=True):
                lines.insert(lineno - 1, marker)
            t = nl.join(lines)
        new = pattern.sub(lambda m: renames[m.group(1)], t)
        if new != text[p]:
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(new)
            changed += 1
    print(f"{len(renames)} functions renamed, {sum(map(len, markers.values()))} markers, {changed} files changed")


if __name__ == "__main__":
    main()
