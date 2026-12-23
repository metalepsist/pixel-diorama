#!/usr/bin/env python3
"""예제 조립: assets/기반-복셀.html 의 엔진 블록 + examples/<이름>/scene.js → examples/<이름>/index.html

스킬 절차의 "기반 틀 복사 → 장면 블록만 바꾸기"를 그대로 따른다. scene.js 첫 줄 주석에
// title: ... / // hint: ... / // embed: 자리표시=파일경로 를 적으면 반영한다(그림은 data URI 로 넣음).

    python3 examples/_build.py christmas jgarden
"""
import base64
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "assets" / "기반-복셀.html"
MARK = "/* =====================================================================\n * 장면 —"


def build(name: str) -> Path:
    base = BASE.read_text(encoding="utf-8")
    head, _, rest = base.partition(MARK)
    if not rest:
        raise SystemExit("기반 틀에서 장면 블록 표시를 찾지 못했다")
    tail = rest[rest.index("</script>"):]
    scene_path = ROOT / "examples" / name / "scene.js"
    scene = scene_path.read_text(encoding="utf-8")
    meta = dict(re.findall(r"^// (title|hint): (.+)$", scene, re.M))
    for key, rel in re.findall(r"^// embed: (\w+)=(.+)$", scene, re.M):
        src = (scene_path.parent / rel.strip()).expanduser()
        uri = "data:image/png;base64," + base64.b64encode(src.read_bytes()).decode()
        scene = scene.replace(f"'{key}'", f"'{uri}'", 1)
    html = head + scene.rstrip() + "\n" + tail
    if "title" in meta:
        html = html.replace("<title>복셀 디오라마</title>", f"<title>{meta['title']}</title>", 1)
        html = html.replace('aria-label="복셀 디오라마"', f'aria-label="{meta["title"]}"', 1)
    if "hint" in meta:
        html = html.replace('<div id="hint">드래그 회전 · 휠 확대 · Space 정지</div>', f'<div id="hint">{meta["hint"]}</div>', 1)
    out = scene_path.parent / "index.html"
    out.write_text(html, encoding="utf-8")
    return out


if __name__ == "__main__":
    for n in sys.argv[1:] or ["christmas", "jgarden"]:
        print(build(n))
