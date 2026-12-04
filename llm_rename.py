"""Send Ghidra decompiler output to the home Ollama box and collect name suggestions.

Reads decomp.jsonl (from ExportDecomp.java), writes names.jsonl (for ApplyNames.java).
Resumable: addresses already in the output file are skipped.

Ollama is reached through the WSL Tailscale SOCKS proxy, so requests go through curl.
"""
import argparse
import json
import subprocess
import sys
import time

OLLAMA = "http://127.0.0.1:11434/api/chat"  # override for your own host
PROXY = "socks5h://127.0.0.1:1055"

SYSTEM = (
    "You reverse engineer Fallout: New Vegas (Gamebryo engine, 32-bit MSVC C++). "
    "Given Ghidra decompiler output, reply with JSON only: "
    '{"name": "<PascalCase function name, Class__Method if it is clearly a method>", '
    '"comment": "<one sentence: what it does>", '
    '"confidence": "high|medium|low", '
    '"locals": {"<old variable or param name>": "<new camelCase name>"}}. '
    "confidence: high = a string or the callers/callees leave one reading; medium = what it does is "
    "clear, why is inferred; low = only the shape is known. "
    "Use names of known callees as evidence. If unsure, pick a descriptive name from "
    "behaviour (e.g. ComputeDistanceSquared) and say so in the comment. "
    "Rename only params/locals that appear in the code. Never invent new keys. "
    "Never put FUN_, DAT_, an address or the word Class in a name. For a method of the given class, "
    "give only the method name (no class prefix). If you cannot tell what it does, use confidence low."
)


def ask(model, fn, timeout):
    prompt = (
        (f"Class: {fn['class']}\n" if fn.get("class") else "")
        + f"Callers: {', '.join(fn['callers']) or 'none'}\n"
        f"Callees: {', '.join(fn['callees']) or 'none'}\n\n{fn['c']}"
    )
    body = json.dumps({
        "model": model,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.2},
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
        ],
    })
    out = subprocess.run(
        ["curl", "-s", "-m", str(timeout), "-x", PROXY, "-H", "Content-Type: application/json",
         "--data-binary", "@-", OLLAMA],
        input=body.encode(), capture_output=True, check=True,
    ).stdout
    return json.loads(json.loads(out)["message"]["content"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decomp", help="decomp.jsonl from ExportDecomp")
    ap.add_argument("out", help="names.jsonl for ApplyNames")
    ap.add_argument("--model", default="qwen2.5-coder:14b")
    ap.add_argument("--max-chars", type=int, default=9000,
                    help="skip functions whose C is longer (Ollama ctx is 4096 tokens)")
    ap.add_argument("--min-size", type=int, default=12, help="skip tiny stubs (bytes)")
    ap.add_argument("--limit", type=int, default=0, help="stop after N new functions")
    ap.add_argument("--timeout", type=int, default=180)
    a = ap.parse_args()

    done = set()
    try:
        with open(a.out, encoding="utf-8") as f:
            done = {json.loads(l)["addr"] for l in f if l.strip()}
    except FileNotFoundError:
        pass

    todo = []
    with open(a.decomp, encoding="utf-8") as f:
        for line in f:
            fn = json.loads(line)
            if (fn["unnamed"] and fn["addr"] not in done and fn["size"] >= a.min_size
                    and len(fn["c"]) <= a.max_chars):
                todo.append(fn)
    # Small functions first: they are cheapest and their names help the bigger callers.
    todo.sort(key=lambda fn: fn["size"])
    if a.limit:
        todo = todo[:a.limit]
    print(f"{len(done)} already done, {len(todo)} to send", flush=True)

    t0 = time.time()
    with open(a.out, "a", encoding="utf-8") as out:
        for i, fn in enumerate(todo, 1):
            try:
                r = ask(a.model, fn, a.timeout)
            except Exception as e:  # bad JSON, timeout, proxy down: log and move on
                print(f"{fn['addr']} failed: {e}", file=sys.stderr, flush=True)
                continue
            out.write(json.dumps({
                "addr": fn["addr"],
                "name": str(r.get("name", "")),
                "comment": str(r.get("comment", "")),
                "confidence": r.get("confidence") if r.get("confidence") in ("high", "medium", "low") else "low",
                "locals": r.get("locals") if isinstance(r.get("locals"), dict) else {},
            }) + "\n")
            out.flush()
            if i % 25 == 0:
                rate = i / (time.time() - t0)
                print(f"{i}/{len(todo)}  {rate * 3600:.0f}/h  last={r.get('name')}", flush=True)


if __name__ == "__main__":
    main()
