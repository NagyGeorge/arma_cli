#!/usr/bin/env python3
import argparse, sys, re, pathlib, json

URL_ID_RE = re.compile(
    r'https?://steamcommunity\.com/(?:sharedfiles|workshop)/filedetails/\?id=(\d+)',
    re.IGNORECASE,
)
DATA_ID_RES = [
    re.compile(r'data-publishedfileid\s*=\s*"(\d+)"', re.IGNORECASE),
    re.compile(r'data-workshopid\s*=\s*"(\d+)"', re.IGNORECASE),
    re.compile(r'data-id\s*=\s*"(\d+)"', re.IGNORECASE),
]
# Fallback: any "...id=1234567890" in the file (kept last to avoid false positives)
LOOSE_ID_RE = re.compile(r'[\?&]id=(\d{6,12})')

def extract_ids(html_text: str) -> list[str]:
    ids = set()

    # 1) Explicit steamcommunity URLs
    ids.update(URL_ID_RE.findall(html_text))

    # 2) Common data-* attributes seen in newer/older launcher exports
    for rx in DATA_ID_RES:
        ids.update(rx.findall(html_text))

    # 3) Loose fallback
    ids.update(LOOSE_ID_RE.findall(html_text))

    # Keep stable order of first appearance
    seen = set()
    ordered = []
    for m in re.finditer(r'\d+', html_text):
        v = m.group(0)
        if v in ids and v not in seen:
            seen.add(v)
            ordered.append(v)
    return ordered

def main():
    p = argparse.ArgumentParser(
        description="Parse an Arma 3 Launcher modlist HTML and output Workshop IDs."
    )
    p.add_argument("html", help="Path to exported HTML (use - to read from stdin)")
    p.add_argument(
        "--format",
        choices=["text", "csv", "json"],
        default="text",
        help="Output format (default: text, one ID per line)",
    )
    p.add_argument(
        "--no-unique",
        action="store_true",
        help="Do not de-duplicate IDs (default is unique in first-seen order)",
    )
    p.add_argument(
        "--sort",
        action="store_true",
        help="Sort numerically instead of preserving first-seen order",
    )
    p.add_argument(
        "-o","--out",
        metavar="FILE",
        help="Write output to FILE instead of stdout",
    )
    args = p.parse_args()

    # Read input
    if args.html == "-":
        html_text = sys.stdin.read()
    else:
        path = pathlib.Path(args.html)
        if not path.exists():
            print(f"Error: {path} not found.", file=sys.stderr)
            sys.exit(1)
        html_text = path.read_text(encoding="utf-8", errors="ignore")

    ids = extract_ids(html_text)

    if not args.no_unique:
        # Already unique by first-seen order from extract_ids
        pass
    else:
        # Re-scan without uniqueness
        ids = URL_ID_RE.findall(html_text)
        for rx in DATA_ID_RES:
            ids += rx.findall(html_text)
        ids += LOOSE_ID_RE.findall(html_text)

    if args.sort:
        ids = sorted(ids, key=lambda x: int(x))

    # Emit
    if args.format == "text":
        out = "\n".join(ids) + ("\n" if ids else "")
    elif args.format == "csv":
        out = ",".join(ids) + ("\n" if ids else "")
    else:  # json
        out = json.dumps(ids, indent=2) + "\n"

    if args.out:
        pathlib.Path(args.out).write_text(out, encoding="utf-8")
    else:
        sys.stdout.write(out)

    # Return nonzero if nothing found (useful for scripting)
    if not ids:
        sys.exit(2)

    # Emit
    if args.format == "text":
        out = "\n".join(ids)
        if ids:
            out += f"\n\nTotal mods: {len(ids)}\n"
        else:
            out += "\n(No mods found)\n"
    elif args.format == "csv":
        out = ",".join(ids)
        out += f"\n\nTotal mods: {len(ids)}\n"
    else:  # json
        out = json.dumps(ids, indent=2)
        out += f"\n\nTotal mods: {len(ids)}\n"

    if args.out:
        pathlib.Path(args.out).write_text(out, encoding="utf-8")
    else:
        sys.stdout.write(out)


if __name__ == "__main__":
    main()

