#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["playwright", "pillow"]
# ///
"""픽셀·복셀 디오라마 index.html 검사.

    uv run scripts/diorama_check.py path/to/index.html --out shots \
        --zoom 'sleigh=0.35,0.25,0.3,0.3' --times 2,3.5

보는 것
  1. 콘솔 오류·페이지 오류, 외부 요청(file:/data:/blob: 밖은 막고 기록)
  2. 두 시각(?t=a, ?t=b) 프레임 차분 → 움직인 영역 그림(motion.png)·비율·분포
  3. 조작: 시간을 고정한 채(?t=a) 드래그·휠로 그림이 바뀌는지, Space 로 멈추는지
  4. 확대본(--zoom 'x,y,w,h', 0~1 이면 화면 비율, 넘으면 CSS px) — a·b·움직임을 나란히
  5. 폰 크기(기본 390x844) 캡처와 장면 비중
  6. window.__stats 의 fps(headless 값은 참고용)
  7. 주인공(기반 틀의 D.subject 로 등록한 것): 한 바퀴 안 여러 시각에서 데스크톱·폰 둘 다
     보이는 픽셀·상자·가림 비율·다른 주인공과 겹침 비율을 재고, 기준 미달이면 실패.
     주인공마다 확대 캡처(subject-*.png)와 vision 에 그대로 넘길 질문을 출력한다.
     등록이 없으면 실패.
  8. 떨림: 시간을 고정하고 카메라를 조금씩 돌리며 연속 프레임을 비교해, 밝기가 오르내림을 되풀이하는
     픽셀의 비율을 잰다(jitter.png 에 빨강으로 표시). 기준 넘으면 주의. `--no-jitter` 로 끈다.
  9. `--bench`: rAF 제한 없이 그리기를 직접 돌려 프레임당 ms(3회 중 최소)를 데스크톱·폰(CPU 감속)에서 잰다.
 10. 기준선: `--save-baseline 파일` 로 이번 수치를 저장하고, 다음 실행에서 `--baseline 파일` 로 비교해
     느려짐·또렷한 시각 감소·움직임 감소·떨림 증가를 주의로 낸다. 실패가 있으면 저장하지 않는다.

종료 코드: 0 통과, 1 실패, 2 실행 불가(playwright 없음 등), 3 주의만 남음.
결과 그림 경로와 요약을 출력하고, 같은 내용을 OUT/summary.json 에 남긴다.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl

ALLOWED_SCHEMES = ("file", "data", "blob", "about")
DIFF_THRESHOLD = 24          # 채널 차이(0~255)가 이보다 크면 바뀐 픽셀
MOTION_MIN = 0.002           # 화면의 0.2% 이상 바뀌어야 "움직인다"
DRAG_MIN = 0.01              # 드래그 뒤 1% 이상 바뀌어야 "조작된다"
FPS_WARN = 30

# 주인공 기준(버퍼 px 는 저해상도 버퍼의 픽셀, CSS px 는 화면 픽셀). references/복셀-픽셀-장면.md 3절과 같은 값
SUBJ_MEMBER_PX = 120         # 개체 하나당 보이는 픽셀 수(버퍼 px) 이상
SUBJ_LONG = 12               # 주인공 상자 긴 변(버퍼 px) 이상
SUBJ_SHORT = 6               # 주인공 상자 짧은 변(버퍼 px) 이상
SUBJ_MEMBER_CSS = 14         # 개체 하나의 크기 √(픽셀/개체 수)×(CSS px/버퍼 px) 이상
SUBJ_OCCLUDED = 0.5          # 다른 물체에 가려진 몫 이하
SUBJ_OVERLAP = 0.4           # 보이는 픽셀 중 바로 뒤가 다른 주인공인 몫(앞을 지나며 섞임) 이하
SUBJ_TIMES = 6               # 한 바퀴 안에서 잴 시각 수
SUBJ_COLOR_DIST = 110        # 요구 색(rgb)과 평균색의 거리 이 값 넘으면 주의

# 떨림: 시간 고정 + 카메라를 한 프레임에 1px 씩 끌어 돌린다. 밝기가 JITTER_DELTA 넘게 오르고 내리고를 JITTER_FLIPS 번 이상
# 되풀이하는 픽셀이 떨리는 픽셀이다(가장자리가 한 번 지나가는 것은 방향이 한 번만 바뀌므로 세지 않는다).
JITTER_FRAMES = 32
JITTER_DELTA = 30
JITTER_FLIPS = 3
JITTER_WARN = 0.25           # 떨리는 픽셀이 버퍼의 25% 넘으면 주의(잔무늬 땅은 정상이어도 높게 나오므로 절대값은 느슨하게, 기준선 대비 증가를 주로 본다)

# 프레임당 ms(--bench). 폰은 CPU 감속을 건 값. 60fps 예산 16.7ms, 30fps 는 33ms
BENCH_PHONE_WARN_MS = 33.0

# 기준선 비교: 이만큼 나빠지면 주의
BASE_SLOWER = 1.25           # 프레임당 ms 가 25% 넘게 늘면
BASE_SLOWER_MIN_MS = 0.3     # 단, 늘어난 양이 이 ms 이상일 때만(작은 값의 흔들림 무시)
BASE_MOTION_DROP = 0.5       # 움직임 비율이 절반 아래로
BASE_JITTER_UP = 0.005       # 떨림 비율이 0.5%p 넘게 늘면


# ---------------------------------------------------------------- 그림 계산(브라우저 없이도 시험 가능)
def diff_mask(a, b, threshold: int = DIFF_THRESHOLD):
    """두 RGB 그림의 바뀐 픽셀 마스크(L, 0/255)와 비율."""
    from PIL import ImageChops
    d = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
    r, g, bl = d.split()
    m = ImageChops.lighter(ImageChops.lighter(r, g), bl).point(lambda v: 255 if v > threshold else 0)
    hist = m.histogram()
    changed = hist[255]
    total = a.size[0] * a.size[1]
    return m, changed / total if total else 0.0


def grid_share(mask, n: int = 3):
    """마스크를 n×n 칸으로 나눠 칸마다 바뀐 비율(%)."""
    w, h = mask.size
    rows = []
    for j in range(n):
        row = []
        for i in range(n):
            box = (i * w // n, j * h // n, (i + 1) * w // n, (j + 1) * h // n)
            c = mask.crop(box)
            hist = c.histogram()
            area = (box[2] - box[0]) * (box[3] - box[1])
            row.append(round(hist[255] / area * 100, 1) if area else 0.0)
        rows.append(row)
    return rows


def motion_image(base, mask):
    """바탕을 어둡게 깔고 바뀐 픽셀을 자홍색으로, 바뀐 영역 테두리를 노랑으로."""
    from PIL import Image, ImageDraw, ImageEnhance
    dim = ImageEnhance.Brightness(base.convert("RGB")).enhance(0.35)
    pink = Image.new("RGB", base.size, (255, 40, 200))
    out = Image.composite(pink, dim, mask)
    bbox = mask.getbbox()
    if bbox:
        ImageDraw.Draw(out).rectangle(bbox, outline=(255, 230, 0), width=2)
    return out, bbox


def parse_box(spec: str, vw: int, vh: int):
    """'이름=x,y,w,h' 또는 'x,y,w,h'. 값이 모두 1 이하면 화면 비율."""
    name = None
    if "=" in spec:
        name, spec = spec.split("=", 1)
    vals = [float(v) for v in spec.split(",")]
    if len(vals) != 4:
        raise ValueError(f"--zoom 은 x,y,w,h 네 값: {spec}")
    if all(0 <= v <= 1 for v in vals):
        vals = [vals[0] * vw, vals[1] * vh, vals[2] * vw, vals[3] * vh]
    x, y, w, h = (int(round(v)) for v in vals)
    x, y = max(0, x), max(0, y)
    w, h = max(4, min(w, vw - x)), max(4, min(h, vh - y))
    return name, (x, y, x + w, y + h)


def zoom_strip(a, b, box, scale: int):
    """같은 영역의 a·b·움직임을 정수 배로 키워 가로로 붙인다."""
    from PIL import Image
    ca, cb = a.crop(box), b.crop(box)
    m, ratio = diff_mask(ca, cb)
    mo, _ = motion_image(ca, m)
    size = (ca.size[0] * scale, ca.size[1] * scale)
    parts = [im.resize(size, Image.NEAREST) for im in (ca, cb, mo)]
    gap = 6
    strip = Image.new("RGB", (size[0] * 3 + gap * 2, size[1]), (255, 255, 255))
    for i, p in enumerate(parts):
        strip.paste(p, (i * (size[0] + gap), 0))
    return strip, ratio


def judge_sample(m: dict, count: int = 1):
    """주인공 한 시각 측정값 → 못 미친 기준 목록(빈 목록이면 또렷)."""
    why = []
    n = max(1, int(count or 1))
    per = m["px"] / n
    if m["px"] == 0:
        return ["안 보임(0px)"]
    if per < SUBJ_MEMBER_PX:
        why.append(f"개체당 {per:.0f}px < {SUBJ_MEMBER_PX}")
    if max(m["w"], m["h"]) < SUBJ_LONG or min(m["w"], m["h"]) < SUBJ_SHORT:
        why.append(f"상자 {m['w']}x{m['h']} < {SUBJ_LONG}x{SUBJ_SHORT}")
    css = (per ** 0.5) * m.get("cssPerPx", 1)
    if css < SUBJ_MEMBER_CSS:
        why.append(f"개체 크기 {css:.0f}CSS px < {SUBJ_MEMBER_CSS}")
    if m["occluded"] > SUBJ_OCCLUDED:
        why.append(f"가림 {m['occluded']:.0%} > {SUBJ_OCCLUDED:.0%}")
    if m["overlap"] > SUBJ_OVERLAP:
        why.append(f"'{m.get('overlapWith')}' 앞에 겹침 {m['overlap']:.0%} > {SUBJ_OVERLAP:.0%}")
    return why


def judge_subject(samples: list[dict], count: int = 1):
    """여러 시각 측정 → (또렷한 시각 수, 전체 수, 통과 여부). 절반 이상 시각에서 또렷해야 통과."""
    ok = sum(1 for m in samples if not judge_sample(m, count))
    need = (len(samples) + 1) // 2
    return ok, len(samples), ok >= need


def color_dist(a, b) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def crop_cell(img, css_box, scale_x: float, min_h: int = 200, max_h: int = 480):
    """화면 캡처에서 CSS 상자 둘레(여백: 긴 변의 25%, 최소 32px — 겹침을 볼 주변까지)를 잘라 낸다.
    작으면 정수 배로 키워 높이 min_h 이상, 크면 그대로(높이 max_h 를 넘을 때만 줄임) — 형태를 뭉개지 않게."""
    from PIL import Image
    x, y, w, h = css_box["x"], css_box["y"], css_box["w"], css_box["h"]
    pad = max(32, 0.25 * max(w, h))
    x0, y0 = max(0, (x - pad) * scale_x), max(0, (y - pad) * scale_x)
    x1, y1 = min(img.size[0], (x + w + pad) * scale_x), min(img.size[1], (y + h + pad) * scale_x)
    c = img.crop((int(x0), int(y0), int(max(x0 + 4, x1)), int(max(y0 + 4, y1))))
    ch = c.size[1]
    if ch < min_h:
        k = -(-min_h // ch)
        return c.resize((c.size[0] * k, ch * k), Image.NEAREST)
    if ch > max_h:
        return c.resize((max(4, c.size[0] * max_h // ch), max_h), Image.NEAREST)
    return c


def subject_sheet(rows):
    """[[cell,...], [cell,...]] → 한 장(줄 사이·칸 사이 흰 틈, 줄 높이는 그 줄의 가장 큰 칸)."""
    from PIL import Image
    gap = 6
    rows = [r for r in rows if r]
    W = max(sum(c.size[0] for c in r) + gap * (len(r) - 1) for r in rows)
    H = sum(max(c.size[1] for c in r) for r in rows) + gap * (len(rows) - 1)
    out = Image.new("RGB", (W, H), (255, 255, 255))
    yy = 0
    for r in rows:
        xx = 0
        for c in r:
            out.paste(c, (xx, yy))
            xx += c.size[0] + gap
        yy += max(c.size[1] for c in r) + gap
    return out


def vision_question(subj: dict) -> str:
    looks = subj.get("looks") or []
    q = (f"이 그림은 픽셀 디오라마를 한 바퀴 안 여러 시각에서 찍어 '{subj['name']}' 둘레만 확대한 것이다(윗줄 데스크톱, 아랫줄 폰, 왼쪽부터 시간 순). "
         f"칸마다 답하라. (1) 설명 없이 보고 「{subj['need']}」의 그것이 무엇인지 알아볼 수 있나 — 예/아니오와 실제로 무엇으로 보이는지. "
         f"(2) 다른 물체와 겹치거나 가려져 모양이 섞이나 — 예/아니오와 무엇과.")
    for i, lk in enumerate(looks, 3):
        q += f" ({i}) 형태·색 요구 「{lk}」 — 그림에서 맞나: 맞음/아님과 실제로 보이는 모양·색."
    q += " 마지막 줄에 '알아봄 N/칸 수'를 적어라."
    return q


def slug(name: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in name)[:24] or "subject"


def frame_wait(page):
    page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")


def measure_subjects(page, times, scale_x: float):
    """페이지(?t= 고정)에서 시각마다 주인공을 재고, 그 시각 화면을 찍어 돌려준다."""
    from PIL import Image
    import io
    out = []
    for tv in times:
        m = page.evaluate(f"window.__diorama.measure({tv})")
        frame_wait(page)
        img = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
        for sm in m["subjects"]:
            sm["cssPerPx"] = m["cssPerPx"]
        out.append((tv, m, img))
    return out


# ---------------------------------------------------------------- 떨림·기준선(브라우저 없이도 시험 가능)
def jitter_analysis(frames, delta: int = JITTER_DELTA, min_flips: int = JITTER_FLIPS):
    """연속 프레임(같은 크기 RGB 그림들)에서 떨리는 픽셀 비율과 지도(빨강 = 떨림)를 돌려준다.

    픽셀마다 밝기 변화가 `delta` 넘는 것만 보고, 그 방향(오름/내림)이 바뀐 횟수가 `min_flips` 이상이면 떨림.
    """
    from PIL import Image
    if len(frames) < 3:
        raise ValueError("프레임이 3장 이상 필요하다")
    lums = [f.convert("L").tobytes() for f in frames]
    n = len(lums[0])
    flips = [0] * n
    way = [0] * n
    for prev, cur in zip(lums, lums[1:]):
        for i in range(n):
            d = cur[i] - prev[i]
            if d > delta:
                s = 1
            elif d < -delta:
                s = -1
            else:
                continue
            if way[i] and s != way[i]:
                flips[i] += 1
            way[i] = s
    bad = sum(1 for v in flips if v >= min_flips)
    base = lums[0]
    img = Image.new("RGB", frames[0].size)
    img.putdata([(min(255, int(base[i] * 0.4) + (255 if flips[i] >= min_flips else flips[i] * 40)), int(base[i] * 0.4), int(base[i] * 0.4))
                 for i in range(n)])
    return bad / n, img


def baseline_metrics(res: dict) -> dict:
    """요약(res)에서 기준선에 저장·비교할 수치만 뽑는다."""
    st, ps = res.get("stats") or {}, res.get("phone_stats") or {}
    bench = res.get("bench") or {}
    m = {
        "motion_ratio": (res.get("motion") or {}).get("ratio"),
        "frame_ms": st.get("frameMs"),
        "phone_frame_ms": ps.get("frameMs"),
        "bench_ms": (bench.get("desktop") or {}).get("ms"),
        "bench_phone_ms": (bench.get("phone") or {}).get("ms"),
        "jitter_share": (res.get("jitter") or {}).get("share"),
        "subjects": {e["name"]: {"desktop": e["desktop_ok"][0], "phone": e["phone_ok"][0], "of": e["desktop_ok"][1]}
                     for e in res.get("subjects") or []},
    }
    return {k: v for k, v in m.items() if v is not None}


def compare_baseline(old: dict, new: dict) -> list[str]:
    """저장된 기준선(old)보다 나빠진 것을 말로 돌려준다. 없던 수치는 비교하지 않는다."""
    out = []
    for key, label in (("bench_ms", "데스크톱 프레임당 ms(bench)"), ("bench_phone_ms", "폰 프레임당 ms(bench)"),
                       ("frame_ms", "데스크톱 frameMs"), ("phone_frame_ms", "폰 frameMs")):
        a, b = old.get(key), new.get(key)
        if a and b is not None and b > a * BASE_SLOWER and b - a >= BASE_SLOWER_MIN_MS:
            out.append(f"기준선보다 느려졌다: {label} {a} → {b}")
    a, b = old.get("motion_ratio"), new.get("motion_ratio")
    if a and b is not None and b < a * BASE_MOTION_DROP:
        out.append(f"기준선보다 움직임이 줄었다: 두 시각 차이 {a:.2%} → {b:.2%}")
    a, b = old.get("jitter_share"), new.get("jitter_share")
    if a is not None and b is not None and b > a + BASE_JITTER_UP:
        out.append(f"기준선보다 더 떨린다: 떨리는 픽셀 {a:.2%} → {b:.2%}")
    for name, o in (old.get("subjects") or {}).items():
        n = (new.get("subjects") or {}).get(name)
        if n is None:
            out.append(f"기준선에 있던 주인공 '{name}' 이(가) 이번에는 등록되어 있지 않다")
            continue
        for key, label in (("desktop", "데스크톱"), ("phone", "폰")):
            if n[key] < o[key]:
                out.append(f"기준선보다 또렷한 시각이 줄었다: 주인공 '{name}' {label} {o[key]}/{o['of']} → {n[key]}/{n['of']}")
    return out


# ---------------------------------------------------------------- 브라우저

def capture_jitter(page, frames: int = JITTER_FRAMES):
    """시간을 고정한 화면에서 카메라를 한 프레임에 1px 씩 끌며 버퍼 캔버스를 프레임마다 받는다. 캔버스가 없으면 None."""
    from PIL import Image
    import base64
    import io
    if not page.evaluate("!!document.getElementById('view') && !!document.getElementById('view').toDataURL"):
        return None
    box = page.evaluate("(() => { const r = document.getElementById('view').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()")
    grab = lambda: Image.open(io.BytesIO(base64.b64decode(  # noqa: E731
        page.evaluate("document.getElementById('view').toDataURL('image/png')").split(",", 1)[1]))).convert("RGB")
    out = [grab()]
    page.mouse.move(box[0], box[1])
    page.mouse.down()
    for i in range(1, frames + 1):
        page.mouse.move(box[0] + i, box[1])
        frame_wait(page)
        out.append(grab())
    page.mouse.up()
    return out

def with_query(url: str, **params) -> str:
    s = urlsplit(url)
    q = [(k, v) for k, v in parse_qsl(s.query, keep_blank_values=True) if k not in params]
    q += [(k, str(v)) for k, v in params.items() if v is not None]
    return urlunsplit((s.scheme, s.netloc, s.path, urlencode(q), s.fragment))


def launch(pw, no_gpu=False):
    errors = []
    gpu = ["--disable-gpu", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] if no_gpu else []
    for kw in ({"channel": "chrome"}, {}):
        try:
            return pw.chromium.launch(headless=True, args=gpu, **kw)
        except Exception as e:  # noqa: BLE001 — 다음 후보로
            errors.append(str(e).splitlines()[0])
    raise RuntimeError("브라우저를 띄우지 못했다: " + " / ".join(errors))


class Watch:
    """콘솔 오류·외부 요청 기록."""

    def __init__(self):
        self.errors: list[str] = []
        self.external: list[str] = []

    def attach(self, page):
        page.on("console", lambda m: m.type == "error" and self.errors.append(m.text[:300]))
        page.on("pageerror", lambda e: self.errors.append(("pageerror: " + str(e))[:300]))

        def route(r):
            u = r.request.url
            if u.split(":", 1)[0] in ALLOWED_SCHEMES:
                return r.continue_()
            self.external.append(u[:200])
            return r.abort()

        page.route("**/*", route)


def open_page(ctx, url: str, watch: Watch, settle: float):
    page = ctx.new_page()
    watch.attach(page)
    page.goto(url, wait_until="load")
    try:
        page.wait_for_function("window.__stats !== undefined", timeout=8000)
    except Exception:  # noqa: BLE001 — 기반 틀을 안 쓴 화면도 검사는 한다
        pass
    page.wait_for_timeout(int(settle * 1000))
    return page


def shot(page, path: Path):
    from PIL import Image
    page.screenshot(path=str(path))
    return Image.open(path).convert("RGB")


def scene_rect(page):
    try:
        return page.evaluate("window.__diorama ? window.__diorama.sceneRect() : null")
    except Exception:  # noqa: BLE001
        return None


def read_stats(page):
    """기반 틀의 window.__stats. 없으면 2초 동안 requestAnimationFrame 횟수로 fps 만 잰다."""
    try:
        st = page.evaluate("window.__stats ? Object.assign({}, window.__stats) : null")
        if st is not None:
            return st
        fps = page.evaluate("""() => new Promise(res => { let n = 0; const t0 = performance.now();
            const f = () => { n++; if (performance.now() - t0 < 2000) requestAnimationFrame(f); else res(n * 1000 / (performance.now() - t0)); };
            requestAnimationFrame(f); })""")
        return {"fps": round(fps, 1), "source": "rAF(__stats 없음)"}
    except Exception:  # noqa: BLE001
        return None


def run(args) -> int:
    try:
        from playwright.sync_api import sync_playwright  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError as e:
        print(f"실행 불가: {e}. `uv run scripts/diorama_check.py ...` 로 실행한다(의존성은 파일 머리에 적혀 있다).", file=sys.stderr)
        return 2
    from playwright.sync_api import sync_playwright

    target = args.target
    if "://" not in target:
        p = Path(target).expanduser().resolve()
        if not p.exists():
            print(f"실행 불가: 파일이 없다 {p}", file=sys.stderr)
            return 2
        target = p.as_uri()
    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    vw, vh = (int(v) for v in args.size.lower().split("x"))
    pw_, ph_ = (int(v) for v in args.phone.lower().split("x"))
    ta, tb = (float(v) for v in args.times.split(","))
    extra = dict(parse_qsl(args.query)) if args.query else {}
    pre = (args.name + "-") if args.name else ""
    S = lambda n: out / f"{pre}{n}.png"  # noqa: E731

    res: dict = {"target": target, "size": [vw, vh], "phone": [pw_, ph_], "times": [ta, tb], "shots": {}, "fail": [], "warn": []}
    watch = Watch()
    t0 = time.time()
    with sync_playwright() as pw:
        browser = launch(pw, args.no_gpu)
        ctx = browser.new_context(viewport={"width": vw, "height": vh}, device_scale_factor=1)

        # 1·2. 두 시각 캡처와 움직임
        pa = open_page(ctx, with_query(target, t=ta, **extra), watch, args.settle)
        img_a = shot(pa, S("full-a"))
        rect = scene_rect(pa)
        stats_frozen = read_stats(pa)
        # 3. 조작(시간 고정 상태에서)
        cx, cy = vw // 2, vh // 2
        pa.mouse.move(cx, cy)
        pa.mouse.down()
        for i in range(1, 9):
            pa.mouse.move(cx + i * 22, cy + i * 2)
            pa.wait_for_timeout(16)
        pa.mouse.up()
        pa.wait_for_timeout(250)
        img_drag = shot(pa, S("drag"))
        _, drag_ratio = diff_mask(img_a, img_drag)
        pa.mouse.move(cx, cy)
        pa.mouse.wheel(0, -500)
        pa.wait_for_timeout(250)
        img_wheel = shot(pa, S("wheel"))
        _, wheel_ratio = diff_mask(img_drag, img_wheel)
        pa.close()

        pb = open_page(ctx, with_query(target, t=tb, **extra), watch, args.settle)
        img_b = shot(pb, S("full-b"))
        pb.close()
        mask, motion_ratio = diff_mask(img_a, img_b)
        mo, bbox = motion_image(img_a, mask)
        mo.save(S("motion"))
        res["motion"] = {"ratio": round(motion_ratio, 4), "bbox": bbox, "grid3x3_pct": grid_share(mask)}
        res["control"] = {"drag_ratio": round(drag_ratio, 4), "wheel_ratio": round(wheel_ratio, 4)}
        res["scene_rect"] = rect
        res["shots"].update({"full_a": str(S("full-a")), "full_b": str(S("full-b")), "motion": str(S("motion")),
                             "drag": str(S("drag")), "wheel": str(S("wheel"))})

        # 4. 확대본
        zooms = []
        for i, spec in enumerate(args.zoom or [], 1):
            name, box = parse_box(spec, vw, vh)
            strip, zr = zoom_strip(img_a, img_b, box, args.zoom_scale)
            label = name or f"zoom{i}"
            path = S(f"zoom-{label}")
            strip.save(path)
            zooms.append({"name": label, "box": box, "motion_ratio": round(zr, 4), "path": str(path)})
        res["zooms"] = zooms

        # 7. 주인공: 한 바퀴 안 여러 시각, 데스크톱(여기)·폰(아래)
        ps0 = open_page(ctx, with_query(target, t=ta, **extra), watch, args.settle)
        reg = ps0.evaluate("window.__diorama && window.__diorama.measure && window.__diorama.subjects ? window.__diorama.subjects() : null")
        subj_times = []
        desk_meas = []
        if reg:
            if args.subject_times:
                subj_times = [float(v) for v in args.subject_times.split(",")]
            else:
                per = float(ps0.evaluate("window.__diorama.period()") or 12)
                subj_times = [round(ta + per * i / SUBJ_TIMES, 2) for i in range(SUBJ_TIMES)]
            desk_meas = measure_subjects(ps0, subj_times, 1.0)
        ps0.close()

        # 8. 떨림: 시간 고정 + 카메라를 조금씩 돌리며 연속 프레임 비교
        res["jitter"] = None
        if not args.no_jitter:
            pj = open_page(ctx, with_query(target, t=ta, **extra), watch, args.settle)
            jf = capture_jitter(pj, args.jitter_frames)
            pj.close()
            if jf:
                share, jmap = jitter_analysis(jf)
                jmap.save(S("jitter"))
                res["jitter"] = {"share": round(share, 4), "frames": len(jf), "path": str(S("jitter")), "buffer": list(jf[0].size)}
                res["shots"]["jitter"] = str(S("jitter"))

        # 9. bench(데스크톱): 품질 2 로 고정해 rAF 제한 없이 그리기를 직접 돌린다
        res["bench"] = {}
        if args.bench:
            pbn = open_page(ctx, with_query(target, t=ta, q=2, **extra), watch, args.settle)
            b_ = pbn.evaluate("window.__diorama && window.__diorama.bench ? window.__diorama.bench(120, 3) : null")
            pbn.close()
            if b_:
                res["bench"]["desktop"] = b_

        # 4'. 여러 시각 모음(회전하며 주인공이 어느 각도에서 알아보이는지)
        if args.sheet:
            from PIL import Image
            ts = [float(v) for v in args.sheet.split(",")]
            thumbs = []
            for tv in ts:
                ps_ = open_page(ctx, with_query(target, t=tv, **extra), watch, 0.4)
                im = shot(ps_, out / f"{pre}_sheet.png")
                ps_.close()
                if args.sheet_zoom:
                    _, sbox = parse_box(args.sheet_zoom, vw, vh)
                    im = im.crop(sbox)
                thumbs.append(im)
            (out / f"{pre}_sheet.png").unlink(missing_ok=True)
            cols = min(4, len(thumbs))
            rows_ = (len(thumbs) + cols - 1) // cols
            tw, th = thumbs[0].size
            sc = max(1, min(3, 640 // tw)) if args.sheet_zoom else 1
            tw, th = tw * sc if sc > 1 else tw // 2, th * sc if sc > 1 else th // 2
            sheet = Image.new("RGB", (cols * tw + (cols - 1) * 4, rows_ * th + (rows_ - 1) * 4), (255, 255, 255))
            for i, im in enumerate(thumbs):
                sheet.paste(im.resize((tw, th), Image.NEAREST), ((i % cols) * (tw + 4), (i // cols) * (th + 4)))
            sheet.save(S("sheet"))
            res["shots"]["sheet"] = str(S("sheet"))
            res["sheet_times"] = ts

        # 3'. 실시간: 움직이는지, Space 로 멈추는지, fps
        pr = open_page(ctx, with_query(target, **extra), watch, args.settle)
        r1 = shot(pr, out / f"{pre}_run1.png")
        pr.wait_for_timeout(500)
        r2 = shot(pr, out / f"{pre}_run2.png")
        _, live_ratio = diff_mask(r1, r2)
        pr.wait_for_timeout(int(max(0, args.fps_seconds - 1.0) * 1000))
        stats = read_stats(pr)
        pr.keyboard.press("Space")
        pr.wait_for_timeout(300)
        p1 = shot(pr, out / f"{pre}_pause1.png")
        pr.wait_for_timeout(700)
        p2 = shot(pr, out / f"{pre}_pause2.png")
        _, paused_ratio = diff_mask(p1, p2, threshold=4)
        pr.close()
        for n in ("_run1", "_run2", "_pause1", "_pause2"):
            (out / f"{pre}{n}.png").unlink(missing_ok=True)
        res["live"] = {"ratio_500ms": round(live_ratio, 4), "paused_ratio": round(paused_ratio, 5)}
        res["stats"] = stats
        res["stats_frozen"] = stats_frozen
        ctx.close()

        # 5. 폰
        pctx = browser.new_context(viewport={"width": pw_, "height": ph_}, device_scale_factor=2,
                                   is_mobile=True, has_touch=True)
        pp = open_page(pctx, with_query(target, t=ta, **extra), watch, args.settle)
        shot(pp, S("phone"))
        res["phone_rect"] = scene_rect(pp)
        phone_meas = measure_subjects(pp, subj_times, 2.0) if reg else []
        pp.close()
        pq = open_page(pctx, with_query(target, **extra), watch, 0.2)
        if args.throttle > 1:   # 폰 CPU 흉내: Chrome 개발자 도구의 CPU 감속(크로뮴에서만)
            try:
                pctx.new_cdp_session(pq).send("Emulation.setCPUThrottlingRate", {"rate": args.throttle})
            except Exception:  # noqa: BLE001
                res["warn"].append("CPU 감속을 걸지 못했다 — 폰 fps 는 감속 없는 값")
        pq.wait_for_timeout(int(max(1.0, args.fps_seconds + 2.0) * 1000))
        res["phone_stats"] = read_stats(pq)
        res["phone_throttle"] = args.throttle
        pq.close()
        if args.bench:
            pbp = open_page(pctx, with_query(target, t=ta, q=2, **extra), watch, 0.2)
            if args.throttle > 1:
                try:
                    pctx.new_cdp_session(pbp).send("Emulation.setCPUThrottlingRate", {"rate": args.throttle})
                except Exception:  # noqa: BLE001
                    pass
            bp = pbp.evaluate("window.__diorama && window.__diorama.bench ? window.__diorama.bench(60, 3) : null")
            pbp.close()
            if bp:
                res["bench"]["phone"] = dict(bp, throttle=args.throttle)
        res["shots"]["phone"] = str(S("phone"))
        pctx.close()
        browser.close()

    # 7'. 주인공 판정·확대 캡처·vision 질문
    subj_res = []
    for s_ in reg or []:
        entry = {"id": s_["id"], "name": s_["name"], "need": s_["need"], "looks": s_.get("looks") or [], "count": s_.get("count", 1),
                 "rgb": s_.get("rgb"), "desktop": [], "phone": []}
        rows = []
        for key, meas, sx in (("desktop", desk_meas, 1.0), ("phone", phone_meas, None)):
            cells = []
            for tv, m, img in meas:
                sm = next(x for x in m["subjects"] if x["id"] == s_["id"])
                sm = dict(sm, t=tv, why=judge_sample(sm, entry["count"]))
                entry[key].append(sm)
                box = sm.get("css") or sm.get("aloneCss")
                if box:
                    scale_x = sx if sx else img.size[0] / pw_
                    cells.append(crop_cell(img, box, scale_x))
            rows.append(cells)
        for key in ("desktop", "phone"):
            ok, n, passed = judge_subject(entry[key], entry["count"])
            entry[key + "_ok"] = [ok, n]
            entry[key + "_pass"] = passed
        cols = [tuple(x["rgb"]) for x in entry["desktop"] if x.get("rgb")]
        if entry["rgb"] and cols:
            mean = [sum(c[i] for c in cols) / len(cols) for i in range(3)]
            entry["mean_rgb"] = [round(v) for v in mean]
            entry["color_dist"] = round(color_dist(mean, entry["rgb"]))
        path = S(f"subject-{s_['id']}-{slug(s_['name'])}")
        if any(rows):
            subject_sheet(rows).save(path)
            entry["shot"] = str(path)
        entry["vision"] = vision_question(entry)
        subj_res.append(entry)
    res["subjects"] = subj_res
    res["subject_times"] = subj_times

    res["errors"] = watch.errors
    res["external"] = sorted(set(watch.external))
    res["seconds"] = round(time.time() - t0, 1)

    # ---- 판정
    F, W = res["fail"], res["warn"]
    if watch.errors:
        F.append(f"콘솔 오류 {len(watch.errors)}건: {watch.errors[0]}")
    if res["external"]:
        F.append(f"외부 요청 {len(res['external'])}건: {res['external'][0]}")
    if stats is None or stats.get("source"):
        W.append("window.__stats 가 없다 — 기반 틀을 쓰지 않았거나 시작 전에 멈췄다(fps 를 읽을 수 없음)")
    if motion_ratio < MOTION_MIN:
        F.append(f"두 시각(t={ta}, t={tb}) 사이 움직임이 거의 없다({motion_ratio:.4f}) — ?t= 를 시간으로 쓰는지, 움직이는 것이 있는지 본다")
    if drag_ratio < DRAG_MIN:
        F.append(f"시간을 고정한 채 드래그해도 그림이 바뀌지 않는다({drag_ratio:.4f}) — 고정 상태에서도 입력 때 다시 그려야 한다")
    if wheel_ratio < DRAG_MIN:
        W.append(f"휠 확대로 그림이 바뀌지 않는다({wheel_ratio:.4f})")
    if live_ratio < MOTION_MIN:
        W.append(f"실시간 0.5초 사이 그림이 거의 같다({live_ratio:.4f})")
    if paused_ratio > 0.0005:
        F.append(f"Space 로 멈춘 뒤에도 그림이 바뀐다({paused_ratio:.5f})")
    for z in zooms:
        if z["motion_ratio"] < MOTION_MIN:
            W.append(f"확대 영역 '{z['name']}' 안에서 두 시각 차이가 거의 없다({z['motion_ratio']:.4f}) — 거기 움직임이 있어야 한다면 무늬 진폭·크기를 키운다")
    if stats and stats.get("fps") is not None and stats["fps"] < FPS_WARN:
        W.append(f"데스크톱 headless fps {stats['fps']} < {FPS_WARN} (참고값)")
    ps = res.get("phone_stats")
    if ps and ps.get("fps") is not None and ps["fps"] < FPS_WARN:
        W.append(f"폰 크기(CPU {args.throttle:g}배 감속) fps {ps['fps']} < {FPS_WARN} (참고값) — 품질 단계·입자 수를 줄인다")
    jt = res.get("jitter")
    if jt and jt["share"] > JITTER_WARN:
        W.append(f"떨리는 픽셀이 {jt['share']:.1%} (> {JITTER_WARN:.0%}) — 카메라를 천천히 돌릴 때 밝기가 오르내림을 되풀이한다. "
                 f"{jt['path']} 의 빨강을 본다(references 9절: 위치로 흩은 켜짐·꺼짐 무늬, 외곽선 임계값 경계, 같은 깊이 두 면)")
    bn = res.get("bench") or {}
    if args.bench and not bn:
        W.append("--bench 를 줬지만 window.__diorama.bench 가 없다 — 기반 틀을 새 것으로 바꿔야 잰다")
    if bn.get("phone") and bn["phone"]["ms"] > BENCH_PHONE_WARN_MS:
        W.append(f"폰 크기(CPU {args.throttle:g}배 감속) 프레임당 {bn['phone']['ms']}ms > {BENCH_PHONE_WARN_MS:g} — 품질 단계·입자 수·후광을 줄인다")
    if rect and rect.get("cover", 1) < 0.55:
        W.append(f"장면이 화면에서 차지하는 비중이 작다(긴 쪽 {rect['cover']:.0%})")
    pr_ = res.get("phone_rect")
    if pr_ and pr_["w"] / pw_ < 0.7:
        W.append(f"폰에서 장면 폭이 화면 폭의 {pr_['w'] / pw_:.0%} — 작은 물체가 안 보일 수 있다")
    if not reg:
        F.append("주인공 등록이 없다 — 기반 틀의 D.subject(이름, {need: 요청 원문}) 로 요청의 주인공·움직이는 것을 등록하고 "
                 "B.as(id)/R.as(id) 로 그 복셀·스프라이트를 표시한다(SKILL.md 3절)")
    for e in subj_res:
        for key, label in (("desktop", f"데스크톱 {vw}x{vh}"), ("phone", f"폰 {pw_}x{ph_}")):
            if not e[key + "_pass"]:
                ok, n = e[key + "_ok"]
                bad = [x for x in e[key] if x["why"]]
                worst = "; ".join(f"t={x['t']}: {', '.join(x['why'])}" for x in bad[:3])
                F.append(f"주인공 '{e['name']}' 이(가) {label}에서 {n}시각 중 {ok}시각만 또렷하다(절반 이상 필요) — {worst}")
        if e.get("color_dist") is not None and e["color_dist"] > SUBJ_COLOR_DIST:
            W.append(f"주인공 '{e['name']}' 평균색 {e['mean_rgb']} 이 요구 색 {e['rgb']} 과 멀다(거리 {e['color_dist']}) — 확대 캡처로 색을 확인한다")
    if rect and (rect["x"] < 0 or rect["y"] < 0 or rect["x"] + rect["w"] > vw + 1 or rect["y"] + rect["h"] > vh + 1):
        F.append("장면이 화면 밖으로 잘린다")

    metrics = baseline_metrics(res)
    res["baseline"] = {"compared": None, "saved": None}
    if args.baseline:
        bp_ = Path(args.baseline).expanduser()
        if bp_.exists():
            old = json.loads(bp_.read_text(encoding="utf-8")).get("metrics", {})
            worse = compare_baseline(old, metrics)
            W.extend(worse)
            res["baseline"]["compared"] = str(bp_)
        else:
            W.append(f"기준선 파일이 없다: {bp_} (--save-baseline 로 먼저 저장한다)")
    if args.save_baseline:
        sp_ = Path(args.save_baseline).expanduser()
        if F:
            res["baseline"]["saved"] = None
            res["baseline"]["note"] = "실패가 있어 저장하지 않았다 — 먼저 고친다"
        else:
            sp_.parent.mkdir(parents=True, exist_ok=True)
            sp_.write_text(json.dumps({"version": 1, "target": target, "metrics": metrics}, ensure_ascii=False, indent=1), encoding="utf-8")
            res["baseline"]["saved"] = str(sp_)

    (out / f"{pre}summary.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print_summary(res, out / f"{pre}summary.json")
    return 1 if F else 3 if W else 0


def print_summary(res, path):
    st, ps = res.get("stats") or {}, res.get("phone_stats") or {}
    m = res["motion"]
    print("== diorama_check ==")
    print(f"대상: {res['target']}")
    print(f"콘솔 오류 {len(res['errors'])} · 외부 요청 {len(res['external'])}")
    print(f"움직임 t={res['times'][0]}→{res['times'][1]}: {m['ratio']:.2%} 바뀜, 영역 {m['bbox']}")
    print("  분포(3x3 %): " + " / ".join(" ".join(f"{v:4.1f}" for v in row) for row in m["grid3x3_pct"]))
    c = res["control"]
    print(f"조작(시간 고정): 드래그 {c['drag_ratio']:.2%} · 휠 {c['wheel_ratio']:.2%} 바뀜")
    lv = res["live"]
    print(f"실시간 0.5초 {lv['ratio_500ms']:.2%} 바뀜 · Space 뒤 {lv['paused_ratio']:.3%}")
    if res.get("scene_rect"):
        r = res["scene_rect"]
        print(f"장면 영역: {r['w']:.0f}x{r['h']:.0f}px (비중 {r['cover']:.0%})")
    if res.get("phone_rect"):
        r = res["phone_rect"]
        print(f"폰 장면 영역: {r['w']:.0f}x{r['h']:.0f}px / {res['phone'][0]}x{res['phone'][1]}")
    print(f"fps(headless, 참고값): 데스크톱 {st.get('fps')} (q{st.get('quality')}, {st.get('frameMs')}ms/프레임, 복셀 {st.get('voxels')}) · 폰(CPU {res.get('phone_throttle')}배 감속) {ps.get('fps')} (q{ps.get('quality')}, {ps.get('frameMs')}ms)")
    jt = res.get("jitter")
    if jt:
        print(f"떨림: 떨리는 픽셀 {jt['share']:.2%} (버퍼 {jt['buffer'][0]}x{jt['buffer'][1]}, {jt['frames']}프레임, 주의 기준 {JITTER_WARN:.0%}, 기준선과 비교해 본다) → {jt['path']}")
    bn = res.get("bench") or {}
    for key, label in (("desktop", "데스크톱"), ("phone", "폰")):
        if bn.get(key):
            b = bn[key]
            extra = f", CPU {b['throttle']:g}배 감속" if b.get("throttle", 1) > 1 else ""
            print(f"bench({label}{extra}, q{b['quality']}): 프레임당 {b['ms']}ms (≈{1000 / b['ms']:.0f}fps 상당, {b['n']}프레임 x {len(b['rounds'])}회 중 최소: {b['rounds']}) — 참고값")
    bl = res.get("baseline") or {}
    if bl.get("compared"):
        print(f"기준선 비교: {bl['compared']}")
    if bl.get("saved"):
        print(f"기준선 저장: {bl['saved']}")
    elif bl.get("note"):
        print("기준선: " + bl["note"])
    for z in res["zooms"]:
        print(f"확대 {z['name']}: {z['path']} (a | b | 움직임, 영역 안 차이 {z['motion_ratio']:.2%})")
    for k, v in res["shots"].items():
        print(f"그림 {k}: {v}")
    subs = res.get("subjects") or []
    if subs:
        print(f"주인공 측정 시각: {res.get('subject_times')} (기준: 개체당 {SUBJ_MEMBER_PX}px·상자 {SUBJ_LONG}x{SUBJ_SHORT}·개체 {SUBJ_MEMBER_CSS}CSS px 이상, "
              f"가림 {SUBJ_OCCLUDED:.0%}·겹침 {SUBJ_OVERLAP:.0%} 이하, 절반 이상 시각에서)")
        for e in subs:
            d, p_ = e["desktop_ok"], e["phone_ok"]
            mark = "통과" if e["desktop_pass"] and e["phone_pass"] else "실패"
            print(f"주인공 [{e['name']}] {mark} — 또렷한 시각 데스크톱 {d[0]}/{d[1]} · 폰 {p_[0]}/{p_[1]}"
                  + (f" · 평균색 {e['mean_rgb']} (요구 {e['rgb']}, 거리 {e['color_dist']})" if e.get("color_dist") is not None else ""))
            for key in ("desktop", "phone"):
                print(f"  {key}: " + " | ".join(
                    f"t={x['t']} {x['px']}px {x['w']}x{x['h']} 가림{x['occluded']:.0%} 겹침{x['overlap']:.0%}" + ("" if not x["why"] else " ✗")
                    for x in e[key]))
            if e.get("shot"):
                print(f"  확대 캡처: {e['shot']}")
        print("vision 확인 — 아래 질문을 그 그림과 함께 그대로 vision 에 넘긴다(주인공마다 한 번, SKILL.md 5절):")
        for e in subs:
            if e.get("shot"):
                print(f"  [{e['name']}] 그림 {e['shot']}")
                print(f"    질문: {e['vision']}")
    for f in res["fail"]:
        print("실패: " + f)
    for w in res["warn"]:
        print("주의: " + w)
    print(f"요약 파일: {path}")
    print("판정: " + ("실패" if res["fail"] else "주의" if res["warn"] else "통과"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="픽셀·복셀 디오라마 검사")
    ap.add_argument("target", help="index.html 경로 또는 URL")
    ap.add_argument("--out", default="shots", help="그림·요약을 둘 폴더")
    ap.add_argument("--name", default="", help="그림 파일 이름 앞에 붙일 말")
    ap.add_argument("--times", default="1,3.5", help="비교할 두 시각(초) a,b")
    ap.add_argument("--size", default="1280x720", help="데스크톱 화면")
    ap.add_argument("--phone", default="390x844", help="폰 화면")
    ap.add_argument("--zoom", action="append", help="확대 영역 '이름=x,y,w,h' (여러 번 가능)")
    ap.add_argument("--zoom-scale", type=int, default=3)
    ap.add_argument("--sheet", default="", help="여러 시각 모음 a,b,c,... → sheet.png (최대 4열)")
    ap.add_argument("--sheet-zoom", default="", help="모음에서 잘라 볼 영역 x,y,w,h (생략하면 전체를 반 크기로)")
    ap.add_argument("--query", default="", help="주소에 더할 인자 (예: day=1)")
    ap.add_argument("--subject-times", default="", help="주인공을 잴 시각들 a,b,... (생략하면 한 바퀴를 6등분)")
    ap.add_argument("--settle", type=float, default=1.0, help="열고 기다릴 초")
    ap.add_argument("--fps-seconds", type=float, default=4.0, help="fps 를 잴 초")
    ap.add_argument("--no-gpu", action="store_true", help="GPU 를 끄고 소프트웨어 GL 로(WebGL 화면의 최악 조건 참고)")
    ap.add_argument("--throttle", type=float, default=4.0, help="폰 fps 를 잴 때 CPU 감속 배수(1 이면 끔)")
    ap.add_argument("--no-jitter", action="store_true", help="떨림 검사를 끈다")
    ap.add_argument("--jitter-frames", type=int, default=JITTER_FRAMES, help="떨림 검사에서 카메라를 돌리며 받을 프레임 수")
    ap.add_argument("--bench", action="store_true", help="rAF 제한 없이 프레임당 ms 를 잰다(데스크톱·폰 감속). 기반 틀의 window.__diorama.bench 필요")
    ap.add_argument("--baseline", default="", help="이전에 저장한 기준선 파일과 비교해 나빠진 것을 주의로 낸다")
    ap.add_argument("--save-baseline", default="", help="이번 수치를 기준선 파일로 저장한다(실패가 있으면 저장하지 않음)")
    args = ap.parse_args(argv)
    try:
        return run(args)
    except Exception as e:  # noqa: BLE001
        print(f"실행 불가: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
