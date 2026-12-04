"""Hand a task to the home Ollama coder: prompt from a file (or stdin), answer on stdout.

  python -I coder.py task.md > answer.md          default qwen2.5-coder:14b, 8K context
  python -I coder.py --model qwen3-hl:latest task.md
"""
import argparse
import json
import subprocess
import sys

OLLAMA = "http://127.0.0.1:11434/api/chat"  # override for your own host
PROXY = "socks5h://127.0.0.1:1055"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt", nargs="?", help="prompt file (stdin when left out)")
    ap.add_argument("--model", default="qwen2.5-coder:14b")
    ap.add_argument("--system", default="You are a careful senior engineer. Answer with working code and short notes.")
    ap.add_argument("--ctx", type=int, default=8192)
    ap.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args()
    text = open(a.prompt, encoding="utf-8").read() if a.prompt else sys.stdin.read()
    body = json.dumps({
        "model": a.model, "stream": False,
        "options": {"temperature": 0.2, "num_ctx": a.ctx},
        "messages": [{"role": "system", "content": a.system}, {"role": "user", "content": text}],
    })
    out = subprocess.run(
        ["curl", "-s", "-m", str(a.timeout), "-x", PROXY, "-H", "Content-Type: application/json",
         "--data-binary", "@-", OLLAMA],
        input=body.encode(), capture_output=True, check=True).stdout
    sys.stdout.write(json.loads(out)["message"]["content"] + "\n")


if __name__ == "__main__":
    main()
