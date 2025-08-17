#!/usr/bin/env python3
import argparse, sys, re, pathlib, json, codecs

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

def read_html_text(path: pathlib.Path) -> str:
    data = path.read_bytes()
    # BOM sniff
    if data.startswith(codecs.BOM_UTF8):
        return data.decode("utf-8", errors="ignore")
    if data.startswith(codecs.BOM_UTF16_LE) or data.startswith(codecs.BOM_UTF16_BE):
        # Let Python detect endianness
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            return data.decode("utf-16", errors="ignore")
    # Try utf-8 first, then utf-16, then latin-1 as a last resort
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            return data.decode("latin-1", errors="ignore")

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
        html_text = read_html_text(path)

    # Extract
    ids = extract_ids(html_text)

    if args.no_unique:
        # Re-scan without uniqueness
        ids = URL_ID_RE.findall(html_text)
        for rx in DATA_ID_RES:
            ids += rx.findall(html_text)
        ids += LOOSE_ID_RE.findall(html_text)

    if args.sort:
        ids = sorted(ids, key=lambda x: int(x))

# Emit exactly once
    if args.format == "text":
        out = "\n".join(ids)
        out += f"\n\nTotal mods: {len(ids)}\n" if ids else "\n(No mods found)\n"
    elif args.format == "csv":
        out = ",".join(ids)
        out += f"\n\nTotal mods: {len(ids)}\n"
    else:  # json (pure)
        payload = {"mods": ids, "count": len(ids)}
        out = json.dumps(payload, indent=2) + "\n"

    if args.out:
        pathlib.Path(args.out).write_text(out, encoding="utf-8")
    else:
        sys.stdout.write(out)

    # Nonzero exit when nothing found (useful in scripts)
    if not ids:
        sys.exit(2)

if __name__ == "__main__":
    main()

