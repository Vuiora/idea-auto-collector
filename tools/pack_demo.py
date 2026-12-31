"""Bundle the interactive demo into one offline HTML file using Python 3.10+."""

from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
from pathlib import Path

DEMO = Path(__file__).resolve().parents[1] / "docs" / "demo"
OUTPUT = DEMO / "Idea-Auto-Collector-Demo.html"


def bundle() -> str:
    html, css, js, svg = (
        (DEMO / name).read_text(encoding="utf-8")
        for name in ("index.html", "demo.css", "demo.js", "logo.svg")
    )
    if "</script" in js.lower() or "</style" in css.lower():
        raise ValueError("Unexpected inline closing tag in demo assets")

    # Hash the normalized UTF-8 script exactly as the browser will parse it.
    digest = b64encode(sha256(js.encode()).digest()).decode()
    policy = (
        f"default-src 'none'; script-src 'sha256-{digest}'; img-src data:; "
        "style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    )
    replacements = [
        (
            '<meta charset="utf-8">',
            '<meta charset="utf-8">\n'
            '  <meta http-equiv="x-dns-prefetch-control" content="off">\n'
            f'  <meta http-equiv="Content-Security-Policy" content="{policy}">',
        ),
        ("./logo.svg", "data:image/svg+xml;base64," + b64encode(svg.encode()).decode()),
        ('<link rel="stylesheet" href="./demo.css">', f"<style>{css}</style>"),
        ('  <script defer blocking="render" src="./demo.js"></script>\n', ""),
        ("</body>", f"<script>{js}</script>\n</body>"),
    ]
    for original, embedded in replacements:
        if original not in html:
            raise ValueError(f"Missing demo markup {original!r}")
        html = html.replace(original, embedded)
    return html


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check the bundle without writing it")
    args = parser.parse_args()
    html = bundle()
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf-8") != html:
            raise SystemExit("Rebuild the offline demo with python tools/pack_demo.py")
        print("Offline demo matches its source files.")
        return
    OUTPUT.write_text(html, encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT.name} ({OUTPUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
