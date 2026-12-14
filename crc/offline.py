"""Package the two aggregate reports as a single file for offline presentations."""

import base64
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
OUTPUT = ROOT / "dist" / "CRC-Atlas.html"


def integrity(text: str) -> str:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return "'sha256-" + base64.b64encode(digest).decode("ascii") + "'"


def embedded_data(name: str, report: dict) -> str:
    """Keep JSON inert even if a future dataset label contains closing HTML tags."""
    data = json.dumps(report, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script type="application/json" id="{name}-data">{data}</script>'


def render() -> str:
    """Inline only the assets used by the static site. No network or build tools required."""
    def read(name: str) -> str:
        return (WEB / name).read_text(encoding="utf-8")

    page = read("index.html")
    style = read("style.css")
    mark = base64.b64encode((WEB / "mark.svg").read_bytes()).decode("ascii")
    # Namespace the sprite because the page already uses IDs such as "stage" and "age".
    sprite = read("icons.svg").replace('id="', 'id="glyph-')
    reports = "\n".join(
        embedded_data(name, json.loads(read(name + ".json"))) for name in ("report", "trial")
    )

    # The site's sole import is the local chart module. Fail closed on dependency changes.
    imports, app = read("app.js").split("\n", 1)
    if not re.fullmatch(r'import \{[\w, ]+\} from "\./charts\.js";', imports):
        raise ValueError("Expected the chart import on the first line of app.js")
    charts = re.sub(r"^export (?=const |function )", "", read("charts.js"), flags=re.MULTILINE)
    script = (charts + "\n" + app).replace("icons.svg#", "#glyph-")
    if re.search(r"^(import|export) ", script, re.MULTILINE):
        raise ValueError("Unexpected module dependency in the offline build")

    policy = (
        f"default-src 'none'; script-src {integrity(script)}; style-src {integrity(style)}; "
        "img-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'"
    )
    page = re.sub(
        r'(<meta http-equiv="Content-Security-Policy" content=")[^"]+',
        lambda match: match[1] + policy,
        page,
    )
    page = page.replace("mark.svg", "data:image/svg+xml;base64," + mark)
    page = page.replace("icons.svg#", "#glyph-")
    page = page.replace('<link rel="stylesheet" href="style.css">', f"<style>{style}</style>")
    page = page.replace('<script src="app.js" type="module"></script>', "")
    return page.replace(
        "</body>",
        f'<div hidden>{sprite}</div>\n{reports}\n<script type="module">{script}</script>\n</body>',
    )


if __name__ == "__main__":
    result = render()
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(result, encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")
