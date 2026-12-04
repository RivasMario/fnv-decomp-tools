"""Prompt/model variants for function naming, run against bench.jsonl (scored by bench_score.py).

  plain      the production prompt (llm_rename.SYSTEM), name only
  fewshot    + 3 fixed real examples from the pool
  retrieval  + 3 pool examples picked per case: same class, then shared callees (in-context "training")
  twostep    1) describe what it does in one sentence  2) name it from that description
Pool = every PDB-named function not in the bench (bench_build.py --n 100000 -> pool.jsonl).
"""
import argparse
import json
import subprocess
import sys
import os
import re
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm_rename import OLLAMA, PROXY, SYSTEM

NAME_ONLY = (
    "You name functions in Fallout: New Vegas (Gamebryo engine, 32-bit MSVC C++ decompiled to readable C++). "
    "Reply with JSON only: {\"name\": \"<PascalCase name>\"}. For a method of the given class give only the "
    "method name. Never use FUN_, DAT_, an address or the word Class. Prefer the engine's naming style: "
    "Get/Set/Is/Has/Load/Save/Update/Init/Create/Find/Add/Remove + the noun the code works on."
)


def post(model, messages, json_mode, timeout=240, temperature=0.1):
    body = {"model": model, "stream": False, "options": {"temperature": temperature}, "messages": messages}
    if json_mode:
        body["format"] = "json"
    out = subprocess.run(
        ["curl", "-s", "-m", str(timeout), "-x", PROXY, "-H", "Content-Type: application/json",
         "--data-binary", "@-", OLLAMA],
        input=json.dumps(body).encode(), capture_output=True, check=True,
    ).stdout
    return json.loads(out)["message"]["content"]


def user_msg(fn):
    return ((f"Class: {fn['class']}\n" if fn.get("class") else "")
            + (f"Called by: {', '.join(fn['callers'])}\n" if fn.get("callers") else "")
            + f"Callees:{', '.join(fn['callees']) or 'none'}\n\n{fn['c']}")


def shots(examples):
    msgs = []
    for ex in examples:
        msgs.append({"role": "user", "content": user_msg(ex)})
        msgs.append({"role": "assistant", "content": json.dumps({"name": ex["answer"]})})
    return msgs


def pick(fn, pool, k=3):
    callees = set(fn["callees"])

    def rank(ex):
        return ((ex["class"] == fn["class"] and fn["class"] != "") * 5
                + len(callees & set(ex["callees"])), -ex["size"])
    return sorted(pool, key=rank, reverse=True)[:k]


IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")


def tokens(text):
    return {t for t in IDENT.findall(text) if not t.startswith(("FUN_", "DAT_", "fnv_"))}


def pick2(fn, pool, k):
    """Same class first, then shared callees, then shared identifiers in the code (Jaccard)."""
    callees, toks = set(fn["callees"]), fn.setdefault("_toks", tokens(fn["c"]))

    def rank(ex):
        et = ex.setdefault("_toks", tokens(ex["c"]))
        jac = len(toks & et) / max(1, len(toks | et))
        return ((ex["class"] == fn["class"] and fn["class"] != "") * 5
                + len(callees & set(ex["callees"])) + jac * 10)
    return sorted(pool, key=rank, reverse=True)[:k]


def class_vocab(fn, pool, limit=30):
    if not fn["class"]:
        return []
    return sorted({p["answer"] for p in pool if p["class"] == fn["class"]})[:limit]


def run(variant, model, fn, pool, fixed):
    if variant.startswith("retrieval2"):
        k = int(variant.split("-")[1]) if "-" in variant else 4
        ex = pick2(fn, pool, k)
        vocab = class_vocab(fn, pool)
        system = NAME_ONLY + (" Known names of other methods of this class (match their style, never reuse one): "
                              + ", ".join(vocab) if vocab else "")
        msgs = [{"role": "system", "content": system}] + shots(ex) + [{"role": "user", "content": user_msg(fn)}]
        if not variant.endswith("vote"):
            return json.loads(post(model, msgs, True)).get("name", "")
        # Three samples: the name whose words the others share most wins.
        from bench_score import words
        names = [json.loads(post(model, msgs, True, temperature=0.6)).get("name", "") for _ in range(3)]
        return max(names, key=lambda n: sum(len(words(n) & words(o)) for o in names))
    if variant == "plain":
        msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_msg(fn)}]
        return json.loads(post(model, msgs, True)).get("name", "")
    if variant in ("fewshot", "retrieval"):
        ex = fixed if variant == "fewshot" else pick(fn, pool)
        msgs = [{"role": "system", "content": NAME_ONLY}] + shots(ex) + [{"role": "user", "content": user_msg(fn)}]
        return json.loads(post(model, msgs, True)).get("name", "")
    if variant == "twostep":
        what = post(model, [
            {"role": "system", "content": "You read decompiled C++ from Fallout: New Vegas (Gamebryo engine)."},
            {"role": "user", "content": user_msg(fn) + "\n\nIn one sentence: what does this function do? "
             "Say what object it works on, what it reads or changes, and what it returns."},
        ], False)
        msgs = [{"role": "system", "content": NAME_ONLY},
                {"role": "user", "content": f"{'Class: ' + fn['class'] + chr(10) if fn['class'] else ''}"
                 f"Callees: {', '.join(fn['callees'][:12]) or 'none'}\nWhat it does: {what}\nName it."}]
        return json.loads(post(model, msgs, True)).get("name", "")
    raise SystemExit(f"unknown variant {variant}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variant")
    ap.add_argument("out")
    ap.add_argument("--model", default="qwen2.5-coder:14b")
    ap.add_argument("--bench", default="bench.jsonl")
    ap.add_argument("--pool", default="pool.jsonl")
    ap.add_argument("--max-example", type=int, default=700, help="longest example body (ctx is 4096)")
    a = ap.parse_args()

    bench = [json.loads(l) for l in open(a.bench, encoding="utf-8")]
    used = {b["addr"] for b in bench}
    answers = {b["answer"] for b in bench}
    pool = [p for p in map(json.loads, open(a.pool, encoding="utf-8"))
            if p["addr"] not in used and p["answer"] not in answers and p["size"] <= a.max_example]
    fixed = sorted(pool, key=lambda p: p["size"])[len(pool) // 2::max(1, len(pool) // 7)][:3]

    t0 = time.time()
    with open(a.out, "w", encoding="utf-8") as out:
        for fn in bench:
            try:
                name = run(a.variant, a.model, fn, pool, fixed)
            except Exception as e:
                print(f"{fn['addr']} failed: {e}", file=sys.stderr)
                name = ""
            out.write(json.dumps({"addr": fn["addr"], "name": str(name)}) + "\n")
            out.flush()
    print(f"{a.variant} {a.model}: {len(bench)} cases in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
