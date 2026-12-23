"""정적 검사: 기반 틀·스킬 본체·예제 조립 일관성 (브라우저 없이)."""
import re
import subprocess
import sys

from conftest import BASE, ROOT

SRC = BASE.read_text(encoding="utf-8")
ENGINE = SRC.split("* 장면 —")[0]


def test_no_external_requests_in_base():
    assert not re.search(r"""(src|href)\s*=\s*["']https?://""", SRC)
    assert "fetch(" not in SRC and "XMLHttpRequest" not in SRC and "import(" not in SRC
    assert "@import" not in SRC and "<link" not in SRC


def test_base_is_2d_canvas_not_webgl():
    assert "getContext('2d')" in ENGINE
    assert "getContext('webgl" not in SRC and 'getContext("webgl' not in SRC


def test_base_contract():
    # ?t= 시간 고정, ?q= 품질, __stats{fps,voxels}, 조작, 후처리·후광·스프라이트·품질 단계 자리
    for needle in ["qs.has('t')", "qs.has('q')", "window.__stats", "fps:", "voxels:", "'pointerdown'", "'wheel'",
                   "'Space'", "D.post", "glow(", "sprite(", "loadSprite", "particles", "onQuality", "image-rendering: pixelated",
                   "Math.floor(f)", "D.subject", "B.as(", "R.as(", "measure(t)", "window.__subjects", "period:"]:
        assert needle in SRC, needle


def test_no_per_frame_allocation_in_render():
    body = ENGINE[ENGINE.index("function render("):ENGINE.index("function loop(")]
    for bad in ["new Float32Array", "new Uint8ClampedArray", "new Uint32Array", "new ImageData", "createImageData"]:
        assert bad not in body, bad


def test_skill_body_has_no_work_specific_models():
    body = SRC + (ROOT / "SKILL.md").read_text(encoding="utf-8") + "".join(
        p.read_text(encoding="utf-8") for p in (ROOT / "references").glob("*.md"))
    for ident in ["sleigh", "rudolph", "reindeer", "koi", "sakura", "stoneLantern", "strawberry", "gingerbread", "house(", "pine("]:
        assert ident.lower() not in body.lower(), ident


def test_examples_and_base_register_subjects():
    # 주인공 등록 규약: 기반 틀 견본·예제 장면 모두 D.subject 와 B.as/R.as 를 쓴다
    for scene in [SRC.split("* 장면 —")[1]] + [(ROOT / "examples" / n / "scene.js").read_text(encoding="utf-8") for n in ["christmas", "jgarden"]]:
        assert "D.subject(" in scene and ("B.as(" in scene or "R.as(" in scene)


def test_skill_md_requires_subjects_and_vision_loop():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    for needle in ["D.subject", "형태·색 요구", "subject-", "vision", "3회", "주인공 등록이 없다"]:
        assert needle in text, needle


def test_skill_frontmatter():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    head = text.split("---")[1]
    assert "name: pixel-diorama" in head
    for trig in ["픽셀 디오라마", "복셀 장면", "아이소메트릭 픽셀 풍경"]:
        assert trig in head


def test_examples_use_current_engine(tmp_path):
    # 예제 index.html 의 엔진 블록이 지금 기반 틀과 같은지(엔진은 장면에서 고치지 않는다는 규칙의 회귀)
    for name in ["christmas", "jgarden"]:
        html = (ROOT / "examples" / name / "index.html").read_text(encoding="utf-8")
        eng = ENGINE[ENGINE.index("function createDiorama"):ENGINE.index("return D;\n}") + len("return D;\n}")]
        assert eng in html, f"{name}: 엔진 블록이 기반 틀과 다르다 — python3 examples/_build.py 로 다시 조립"


def test_check_tool_help_runs():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "diorama_check.py"), "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "--zoom" in r.stdout and "--sheet" in r.stdout
