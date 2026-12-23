"""Build MARMOT's CHAOS page: one self-contained HTML file with the download inside it.

    python3 chaos/build.py --brand DIR --goat FILE --out FILE

--brand  the brand-design-system skill folder from the Percona Marketing Hub plugin (fonts/, assets/logo/).
         The fonts are not stored in this repo.
--goat   percona-goat.js, the shared mascot file (ui/percona-goat.js in Percona-Lab/PIKA). Inlined unchanged.
--out    where to write the page.

The download is `git archive` of HEAD, so commit first. The page shows that commit and the file's SHA-256.
Run from the repo root. Standard library only, Python 3.9 or later.
"""
import argparse
import base64
import datetime
import hashlib
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent


def b64(data):
    return base64.b64encode(data).decode()


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True).stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--brand", required=True, type=pathlib.Path)
    ap.add_argument("--goat", required=True, type=pathlib.Path)
    ap.add_argument("--out", required=True, type=pathlib.Path)
    a = ap.parse_args()

    if git("status", "--porcelain", "--untracked-files=no").strip():
        print("note: uncommitted changes are not in the download (it is built from HEAD)")
    version = re.search(r'^version\s*=\s*"([^"]+)"', (ROOT / "agent/pyproject.toml").read_text(), re.M).group(1)
    commit = git("rev-parse", "--short", "HEAD").decode().strip()
    pkg = git("archive", "--format=tar.gz", "--prefix=MARMOT/", "HEAD")
    name = f"marmot-{version}-{commit}.tar.gz"
    date = datetime.date.today()

    fonts, logo = a.brand / "fonts", a.brand / "assets/logo"
    values = {
        "VERSION": version,
        "CHANGES": str(len(json.loads((ROOT / "knowledge/breaking-changes.json").read_text(encoding="utf-8"))["entries"])),
        "COMMIT": commit,
        "DATE": f"{date:%b} {date.day}, {date.year}",
        "PKG": b64(pkg),
        "PKG_NAME": name,
        "SHA": hashlib.sha256(pkg).hexdigest(),
        "SIZE": f"{len(pkg) / 1024:.0f} KB",
        "ARDELA": b64((fonts / "ArdelaEdge-Bold.woff2").read_bytes()),
        "POPPINS_LIGHT": b64((fonts / "Poppins-Light.ttf").read_bytes()),
        "POPPINS_SEMIBOLD": b64((fonts / "Poppins-SemiBold.ttf").read_bytes()),
        "MARK": b64((logo / "mountain-mark-white.svg").read_bytes()),
        "FAVICON": b64((logo / "mountain-mark-dark.svg").read_bytes()),
    }
    page = (ROOT / "chaos/page.template.html").read_text()
    for k, v in values.items():
        page = page.replace("{{" + k + "}}", v)
    page = page.replace("{{GOAT_JS}}", a.goat.read_text())  # last, so the goat file is never searched
    left = re.findall(r"\{\{[A-Z_]+\}\}", page.split("<!-- The Percona G.O.A.T.")[0])
    if left:
        raise SystemExit(f"unfilled placeholders: {sorted(set(left))}")
    a.out.write_text(page)
    print(f"{a.out}: {len(page) / 1024:.0f} KB page, download {name} ({values['SIZE']}), sha256 {values['SHA']}")


if __name__ == "__main__":
    main()
