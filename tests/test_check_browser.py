"""검사 도구를 실제 화면들에 돌려 판정을 확인한다(느림: 화면마다 20초 안팎)."""
import json
import subprocess
import sys

import pytest

from conftest import BASE, FIX, ROOT

FAST = ["--settle", "0.4", "--fps-seconds", "1", "--throttle", "1", "--phone", "390x844", "--size", "800x600", "--no-jitter"]


def run(target, tmp_path, *extra):
    pytest.importorskip("playwright.sync_api")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "diorama_check.py"), str(target), "--out", str(tmp_path), *FAST, *extra],
                       capture_output=True, text=True, timeout=240)
    if r.returncode == 2:
        pytest.skip("검사 도구가 브라우저를 띄우지 못했다: " + r.stderr[-200:])
    return r.returncode, r.stdout, json.loads((tmp_path / "summary.json").read_text())


def test_base_passes(tmp_path):
    code, out, s = run(BASE, tmp_path, "--zoom", "c=0.3,0.3,0.4,0.4", "--sheet", "0,1")
    assert code == 0, out
    assert s["motion"]["ratio"] > 0.002 and s["control"]["drag_ratio"] > 0.01 and s["live"]["paused_ratio"] < 0.0005
    for k in ["full_a", "full_b", "motion", "drag", "phone", "sheet"]:
        assert (tmp_path / f"{k.replace('_', '-')}.png").exists() or k == "full_a" and (tmp_path / "full-a.png").exists()
    assert (tmp_path / "zoom-c.png").exists()
    assert s["stats"]["voxels"] > 0


def test_static_page_fails_motion_and_drag(tmp_path):
    code, out, s = run(FIX / "static.html", tmp_path)
    assert code == 1
    assert any("움직임" in f for f in s["fail"]) and any("드래그" in f for f in s["fail"])
    assert any("주인공 등록이 없다" in f for f in s["fail"])


def test_external_request_flagged(tmp_path):
    code, out, s = run(FIX / "external.html", tmp_path)
    assert code == 1 and s["external"] and "example.invalid" in s["external"][0]


def test_console_error_flagged(tmp_path):
    code, out, s = run(FIX / "error.html", tmp_path)
    assert code == 1 and len(s["errors"]) >= 2


def test_christmas_example_passes(tmp_path):
    code, out, s = run(ROOT / "examples" / "christmas" / "index.html", tmp_path)
    assert code in (0, 3), out
    assert not s["fail"]
    names = {e["name"] for e in s["subjects"]}
    assert {"썰매 행렬", "트리", "과자집", "굴뚝 연기"} <= names
    assert all(e.get("shot") for e in s["subjects"])


def test_jgarden_example_only_koi_fails(tmp_path):
    # 요청이 잉어 몸통을 6칸으로 정해 개체 크기 기준에 못 미친다(예제의 알려진 한계) — 그 밖에는 실패가 없어야 한다
    code, out, s = run(ROOT / "examples" / "jgarden" / "index.html", tmp_path)
    assert code == 1, out
    assert s["fail"] and all("'잉어'" in f for f in s["fail"]), s["fail"]


# ---- 주인공 회귀: 기반 틀 견본 장면을 고쳐 작음·가림·미등록을 만든다
CUBE_LOOP = "for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) for (let k = 0; k < 3; k++) R.voxel(ox + i, oy + j, oz + k, [230, 70, 60]);"


def _variant(tmp_path, old, new, name):
    src = BASE.read_text(encoding="utf-8")
    assert src.count(old) == 1, old
    p = tmp_path / name
    p.write_text(src.replace(old, new), encoding="utf-8")
    return p


def _subject(s, name):
    return next(e for e in s["subjects"] if e["name"] == name)


def test_subject_small_fails(tmp_path):
    p = _variant(tmp_path, CUBE_LOOP, "R.voxel(ox, oy, oz, [230, 70, 60]);", "small.html")
    code, out, s = run(p, tmp_path / "out")
    assert code == 1
    assert any("'붉은 덩어리'" in f and "개체당" in f for f in s["fail"]), s["fail"]
    e = _subject(s, "붉은 덩어리")
    assert not e["desktop_pass"] and not e["phone_pass"]


def test_subject_occluded_fails(tmp_path):
    # 덩어리를 기둥 속(-1..1)에 넣으면 혼자 그릴 때는 보이지만 장면에서는 다 가려진다
    p = _variant(tmp_path, CUBE_LOOP, CUBE_LOOP.replace("R.voxel(ox + i, oy + j, oz + k", "R.voxel(-1 + i, 4 + j, -1 + k"), "hidden.html")
    code, out, s = run(p, tmp_path / "out")
    assert code == 1
    assert any("'붉은 덩어리'" in f and "가림" in f for f in s["fail"]), s["fail"]
    occ = [x["occluded"] for x in _subject(s, "붉은 덩어리")["desktop"]]
    assert sum(o > 0.5 for o in occ) > len(occ) // 2, occ                    # 경계 칸 깊이 반올림으로 몇 픽셀 새는 시각이 있어도 대부분 가림


def test_subject_unregistered_fails(tmp_path):
    p = _variant(tmp_path, "// 주인공 등록:", "D.subject = () => 0;  // 시험: 등록을 지움\n// 주인공 등록:", "unreg.html")
    code, out, s = run(p, tmp_path / "out")
    assert code == 1 and any("주인공 등록이 없다" in f for f in s["fail"])


def test_base_subjects_pass_with_shots_and_questions(tmp_path):
    code, out, s = run(BASE, tmp_path, "--subject-times", "0,2,4,6")
    assert code == 0, out
    assert len(s["subjects"]) == 3 and s["subject_times"] == [0, 2, 4, 6]
    for e in s["subjects"]:
        assert e["desktop_pass"] and e["phone_pass"] and len(e["desktop"]) == 4
        assert (tmp_path / e["shot"].split("/")[-1]).exists()
        assert e["need"] in e["vision"]
    assert "vision 확인" in out and "질문:" in out


def test_jitter_bench_and_baseline_roundtrip(tmp_path):
    base = tmp_path / "base.json"
    extra = ["--jitter-frames", "8", "--bench"]
    # FAST 의 --no-jitter 를 뒤 인자가 되돌릴 수 없으므로 FAST 없이 직접 돌린다
    import subprocess
    pytest.importorskip("playwright.sync_api")

    def go(out, *more):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "diorama_check.py"), str(BASE), "--out", str(out), "--settle", "0.4",
                            "--fps-seconds", "1", "--throttle", "1", "--size", "800x600", *extra, *more],
                           capture_output=True, text=True, timeout=300)
        if r.returncode == 2:
            pytest.skip("검사 도구가 브라우저를 띄우지 못했다: " + r.stderr[-200:])
        return r.returncode, r.stdout, json.loads((out / "summary.json").read_text())

    code, out, s = go(tmp_path / "a", "--save-baseline", str(base))
    assert code in (0, 3), out
    assert s["jitter"]["frames"] == 9 and 0 <= s["jitter"]["share"] <= 1 and (tmp_path / "a" / "jitter.png").exists()
    assert s["bench"]["desktop"]["ms"] > 0 and s["bench"]["phone"]["ms"] > 0
    saved = json.loads(base.read_text())["metrics"]
    assert saved["bench_ms"] > 0 and saved["subjects"] and "jitter_share" in saved
    # 같은 화면을 기준선과 비교: 주의 중 "기준선보다" 가 없어야 한다(주의가 있어도 기준선 문구는 없음)
    code, out, s = go(tmp_path / "b", "--baseline", str(base))
    assert s["baseline"]["compared"] and not any("기준선보다" in w for w in s["warn"]), s["warn"]


def test_failed_run_does_not_save_baseline(tmp_path):
    base = tmp_path / "base.json"
    code, out, s = run(FIX / "static.html", tmp_path, "--save-baseline", str(base))
    assert code == 1 and not base.exists() and "저장하지 않았다" in out
