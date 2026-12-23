"""검사 도구의 그림 계산(브라우저 없이)."""
import pytest

PIL = pytest.importorskip("PIL.Image")
from PIL import Image  # noqa: E402

import diorama_check as dc  # noqa: E402


def _img(color=(0, 0, 0), size=(100, 80)):
    return Image.new("RGB", size, color)


def test_diff_mask_ratio_and_threshold():
    a, b = _img(), _img()
    b.paste((255, 255, 255), (0, 0, 10, 8))           # 80 px = 1%
    m, r = dc.diff_mask(a, b)
    assert abs(r - 0.01) < 1e-9 and m.getbbox() == (0, 0, 10, 8)
    c = _img((10, 10, 10))                            # 임계값 아래 차이는 무시
    assert dc.diff_mask(a, c)[1] == 0


def test_grid_share_places_motion():
    a, b = _img(), _img()
    b.paste((255, 0, 0), (70, 60, 100, 80))
    m, _ = dc.diff_mask(a, b)
    g = dc.grid_share(m)
    assert g[2][2] > 0 and g[0][0] == 0


def test_parse_box_fraction_and_px():
    assert dc.parse_box("물=0.5,0.5,0.25,0.25", 200, 100) == ("물", (100, 50, 150, 75))
    assert dc.parse_box("10,10,50,20", 200, 100) == (None, (10, 10, 60, 30))
    name, box = dc.parse_box("190,90,50,50", 200, 100)     # 화면 밖은 잘라 맞춘다
    assert box[2] <= 200 and box[3] <= 100
    with pytest.raises(ValueError):
        dc.parse_box("1,2,3", 200, 100)


def test_zoom_strip_size_and_motion():
    a, b = _img(), _img()
    b.paste((255, 255, 255), (20, 20, 30, 30))
    strip, r = dc.zoom_strip(a, b, (10, 10, 40, 40), 3)
    assert strip.size == (30 * 3 * 3 + 12, 90) and r > 0


def test_with_query_replaces_t():
    u = dc.with_query("file:///x/index.html?t=1&day=1", t=2.5)
    assert "t=2.5" in u and "day=1" in u and "t=1&" not in u


# ---- 주인공 판정(브라우저 없이)
def _m(px=400, w=20, h=20, occ=0.0, ov=0.0, css=3.0):
    return {"px": px, "w": w, "h": h, "occluded": occ, "overlap": ov, "overlapWith": "트리", "cssPerPx": css}


def test_judge_sample_clear_and_reasons():
    assert dc.judge_sample(_m()) == []
    assert dc.judge_sample(_m(px=0)) == ["안 보임(0px)"]
    assert any("개체당" in w for w in dc.judge_sample(_m(px=60)))                 # 작다
    assert any("상자" in w for w in dc.judge_sample(_m(w=30, h=4)))               # 납작하다
    assert any("CSS" in w for w in dc.judge_sample(_m(px=150, css=1.0)))          # 폰에서 작다(√150×1 < 14)
    assert any("가림" in w for w in dc.judge_sample(_m(occ=0.6)))
    assert any("겹침" in w and "트리" in w for w in dc.judge_sample(_m(ov=0.5)))


def test_judge_sample_counts_members():
    # 6개체 행렬: 합계 600px 이면 개체당 100 → 미달, 900px 이면 150 → 통과
    assert any("개체당" in w for w in dc.judge_sample(_m(px=600, w=60, h=30), 6))
    assert dc.judge_sample(_m(px=900, w=60, h=30), 6) == []


def test_judge_subject_needs_half():
    good, bad = _m(), _m(px=10)
    assert dc.judge_subject([good, good, good, bad, bad, bad]) == (3, 6, True)
    assert dc.judge_subject([good, good, bad, bad, bad, bad]) == (2, 6, False)


def test_vision_question_has_need_and_looks():
    q = dc.vision_question({"name": "물레방아", "need": "개울가에서 도는 물레방아", "looks": ["나무 바퀴에 물받이 칸", "갈색"]})
    assert "개울가에서 도는 물레방아" in q and "나무 바퀴에 물받이 칸" in q and "갈색" in q
    assert "알아볼 수 있나" in q and "겹치" in q and "알아봄 N/" in q


def test_crop_cell_and_sheet():
    a = _img((10, 10, 10), (800, 600))
    small = dc.crop_cell(a, {"x": 100, "y": 100, "w": 20, "h": 10}, 1.0)          # 작으면 정수 배 확대
    assert small.size[1] >= 200 and small.size[1] % (10 + 64) == 0
    big = dc.crop_cell(a, {"x": 100, "y": 100, "w": 200, "h": 300}, 1.0)         # 크면 줄이지 않음(여백 75px)
    assert big.size[1] == 450
    phone = dc.crop_cell(a, {"x": 50, "y": 50, "w": 20, "h": 10}, 2.0)           # 폰(dsf 2) 좌표
    sheet = dc.subject_sheet([[small, big], [phone]])
    assert sheet.size[1] == 450 + phone.size[1] + 6


def test_thresholds_match_reference_doc():
    # 문서(references 3절)와 검사 도구의 기준 수치가 같아야 한다
    from conftest import ROOT
    ref = (ROOT / "references" / "복셀-픽셀-장면.md").read_text(encoding="utf-8")
    for v in [f"{dc.SUBJ_MEMBER_PX}px", f"{dc.SUBJ_LONG}×{dc.SUBJ_SHORT}", f"{dc.SUBJ_MEMBER_CSS} CSS px",
              f"{int(dc.SUBJ_OCCLUDED * 100)}%", f"{int(dc.SUBJ_OVERLAP * 100)}%", f"{dc.SUBJ_TIMES}시각"]:
        assert v in ref, v


# ---- 떨림·기준선
def _flat(v, size=(10, 10)):
    return Image.new("RGB", size, (v, v, v))


def test_jitter_counts_back_and_forth_not_one_pass():
    flicker = [_flat(0 if i % 2 else 200) for i in range(8)]       # 켜짐·꺼짐 되풀이
    share, m = dc.jitter_analysis(flicker)
    assert share == 1.0 and m.size == (10, 10)
    sweep = [_flat(0)] * 3 + [_flat(200)] * 3                       # 한 번 지나감
    assert dc.jitter_analysis(sweep)[0] == 0.0
    small = [_flat(0 if i % 2 else 10) for i in range(8)]           # 임계값 아래 차이
    assert dc.jitter_analysis(small)[0] == 0.0
    with pytest.raises(ValueError):
        dc.jitter_analysis(flicker[:2])


def _res(**kw):
    r = {"stats": {"frameMs": 2.0}, "phone_stats": {"frameMs": 5.0}, "motion": {"ratio": 0.2},
         "bench": {"desktop": {"ms": 1.0}, "phone": {"ms": 4.0}}, "jitter": {"share": 0.05},
         "subjects": [{"name": "A", "desktop_ok": [6, 6], "phone_ok": [5, 6]}]}
    r.update(kw)
    return r


def test_baseline_metrics_and_compare():
    old = dc.baseline_metrics(_res())
    assert old["bench_ms"] == 1.0 and old["subjects"]["A"] == {"desktop": 6, "phone": 5, "of": 6}
    assert dc.compare_baseline(old, old) == []
    worse = dc.baseline_metrics(_res(bench={"desktop": {"ms": 1.6}, "phone": {"ms": 4.0}}, motion={"ratio": 0.05},
                                      jitter={"share": 0.07},
                                      subjects=[{"name": "A", "desktop_ok": [4, 6], "phone_ok": [5, 6]}]))
    msgs = " | ".join(dc.compare_baseline(old, worse))
    assert "bench" in msgs and "움직임" in msgs and "떨린다" in msgs and "또렷한 시각이 줄었다" in msgs and "데스크톱 6/6 → 4/6" in msgs
    # 작은 ms 흔들림·모자란 증가는 무시
    tiny = dc.baseline_metrics(_res(bench={"desktop": {"ms": 1.2}, "phone": {"ms": 4.0}}))
    assert dc.compare_baseline(old, tiny) == []
    gone = dc.baseline_metrics(_res(subjects=[]))
    assert any("등록되어 있지 않다" in m for m in dc.compare_baseline(old, gone))


def test_new_thresholds_match_reference_doc():
    from conftest import ROOT
    ref = (ROOT / "references" / "복셀-픽셀-장면.md").read_text(encoding="utf-8")
    for v in [f"{dc.JITTER_FRAMES}프레임", f"{int(dc.JITTER_WARN * 100)}%", f"{dc.JITTER_FLIPS}번", f"{int((dc.BASE_SLOWER - 1) * 100)}%",
              f"{dc.BENCH_PHONE_WARN_MS:g}ms"]:
        assert v in ref, v
