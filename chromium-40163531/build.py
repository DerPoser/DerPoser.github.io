"""Assemble the offline page without loading anything from the network."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"


def page(test=False):
    scripts = [SRC / name for name in ("core.js", "draw.js", "app.js")]
    if test:
        scripts.append(ROOT / "tests" / "browser.js")
    template = (SRC / "page.html").read_text(encoding="utf-8")
    assert template.count("/*INLINE*/") == 1
    code = "\n".join(p.read_text(encoding="utf-8") for p in scripts)
    assert "</script" not in code.lower()
    return template.replace("/*INLINE*/", code)


if __name__ == "__main__":
    target = ROOT / "dist" / "Bildtakt-40163531.html"
    target.parent.mkdir(exist_ok=True)
    target.write_text(page(), encoding="utf-8")
    print(target.name)
