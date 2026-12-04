"""Score naming guesses against the real names: word overlap after splitting CamelCase/snake_case.

exact = same words; partial = shares the main verb-or-noun words (Jaccard >= 0.34); miss otherwise.
"""
import json
import re
import sys

STOP = {"get", "set", "is", "the", "of", "a", "to", "and", "for", "do", "b", "p", "k", "s", "m"}


def words(name):
    name = re.sub(r"^(?:[A-Z][A-Za-z0-9]*?__)", "", name)
    name = re.sub(r"_?(?:0x)?00[0-9a-f]{6}$", "", name)
    parts = re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+", name.replace("_", " "))
    return {p.lower() for p in parts}


def score(guess, answer):
    g, a = words(guess), words(answer)
    if g == a:
        return "exact"
    gc, ac = g - STOP or g, a - STOP or a
    j = len(gc & ac) / max(1, len(gc | ac))
    return "partial" if j >= 0.34 else "miss"


def main():
    cases = {json.loads(l)["addr"]: json.loads(l)["answer"] for l in open(sys.argv[1], encoding="utf-8")}
    rows = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
    tally = {"exact": 0, "partial": 0, "miss": 0}
    for r in rows:
        s = score(r["name"], cases[r["addr"]])
        tally[s] += 1
        if "-v" in sys.argv:
            print(f"{s:8} {cases[r['addr']]:40} <- {r['name']}")
    n = len(rows)
    print(f"{n} cases  exact {tally['exact']}  partial {tally['partial']}  miss {tally['miss']}  "
          f"useful {(tally['exact'] + tally['partial']) / max(1, n):.0%}")


if __name__ == "__main__":
    main()
