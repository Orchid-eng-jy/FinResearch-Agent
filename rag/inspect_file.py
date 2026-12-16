"""An explicit, isolated local document reader. The agent never receives file paths."""

import argparse
import sys
from datetime import date

from guard.policy import INJECTION
from rag.index import Index, parse


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("format", choices=["txt", "html", "pdf"])
    p.add_argument("question")
    p.add_argument("--date", required=True, type=date.fromisoformat)
    args = p.parse_args()
    chunks = parse(
        sys.stdin.buffer.read(4_000_001), "." + args.format, "local://stdin", args.date.isoformat()
    )
    if len(chunks) > 250 or any(INJECTION.search(c.text) for c in chunks):
        raise SystemExit("文档过大或含可疑指令")
    matches = Index(chunks).search(args.question) if chunks else []
    if not matches:
        print("证据不足")
    for d in matches:
        print(f"[{d['id']}] {d['source']} · {d['asof']}\n{d['text']}")


if __name__ == "__main__":
    main()
