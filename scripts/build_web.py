"""Build a standalone browser game from the current web sources."""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "src" / "web"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mobile", action="store_true", help="Build the phone browser entry point")
    args = parser.parse_args()

    html = (WEB / "index.html").read_text(encoding="utf-8")
    css = (WEB / "styles" / "ui.css").read_text(encoding="utf-8")
    code = (WEB / "js" / "app.bundle.js").read_text(encoding="utf-8")
    code = re.sub(r"</script", lambda _: r"<\/script", code, flags=re.IGNORECASE)
    replacements = {
        '<link rel="stylesheet" href="./styles/ui.css">': f"<style>{css}</style>",
        '<script src="./js/app.bundle.js"></script>': f"<script>{code}</script>",
    }
    for source, inline in replacements.items():
        if html.count(source) != 1:
            raise ValueError(f"Expected one asset reference: {source}")
        html = html.replace(source, inline)
    release_dir = ROOT / "releases" / "web"
    if args.mobile:
        html = html.replace("<title>零点突袭 · ZERO BREACH</title>", "<title>零点突袭 · 手机浏览器版</title>")
        out = release_dir / "mobile" / "index.html"
    else:
        out = release_dir / "zero-breach.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
