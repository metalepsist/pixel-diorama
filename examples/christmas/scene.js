// title: 크리스마스 픽셀 디오라마
// hint: 드래그 회전 · 휠 확대 · Space 정지
// embed: SLEIGH_PNG=santa-sleigh.png
/* =====================================================================
 * 장면 — 크리스마스 픽셀 디오라마 (examples 전용 모형: 트리·과자집·썰매)
 *  요청 목록(주인공·움직임·성능)
 *   주인공: 눈 섬(지름 120) · 트리(54칸, 5층) · 별 · 조명 120 · 오너먼트 30 · 선물 4 · 과자집 8 · 딸기 2 · 굴뚝 3 · 썰매+루돌프 5
 *   움직임: 디오라마 회전(.4rad/s) · 썰매 행렬 원 궤도+물결 · 조명 깜빡임 · 굴뚝 연기 · 눈송이(하늘에만)
 *   성능:   폰에서 버벅이면 받침 지름 120→80 (품질 0단계), 조명 후광 줄이기(1단계)
 *  주인공 표(D.subject 로 등록 — 검사 도구가 크기·가림·겹침을 재고 확대 캡처·vision 질문을 낸다)
 *   | 주인공     | 요구 원문                                   | 형태·색 요구                                         |
 *   | 썰매 행렬  | 산타 썰매가 트리 둘레를 돌며 나는 (6개체)    | 루돌프 5마리가 썰매 앞에 한 줄 · 빨간 고삐 · 원을 따라 휨 |
 *   | 트리       | 가운데 높이 약 54칸 크리스마스트리           | 5층, 층마다 아래 끝이 바깥으로 퍼짐 · 꼭대기 금색 오각별   |
 *   | 과자집     | 트리 둘레 과자집 8채 (8개체)                 | 흰 아이싱 박공지붕 · 갈색 벽돌 벽 · 문이 트리를 봄        |
 *   | 굴뚝 연기  | 굴뚝마다 연기가 뭉게뭉게 (3개체)             | 흰 뭉게구름이 위로 커지며 옅어짐                         |
 *   딸기(지름 4칸)·굴뚝(2×2)은 요청 크기가 기준보다 작아 과자집의 형태 요구로 확인한다.
 * ===================================================================== */
const D = createDiorama({ canvas: document.getElementById('view'), bw: 320, bh: 240, pitch: 30, spin: 0.4,
  fit: 0.96, extraTop: 10, sky: ['#0b0d1e', '#1f2750'] });

const SLEIGH_ID = D.subject('썰매 행렬', { need: '산타 썰매가 트리 둘레를 돌며 나는', count: 6,
  looks: ['루돌프 5마리가 썰매 앞에 한 줄로 서서 끈다', '루돌프 사이와 썰매를 빨간 고삐 줄로 잇는다'] });
const TREE_ID = D.subject('트리', { need: '가운데 높이 약 54칸 크리스마스트리',
  looks: ['5층으로 나뉘어 층마다 아래 끝이 바깥으로 퍼진다', '꼭대기에 금색 오각별'] });
const HOUSE_ID = D.subject('과자집', { need: '트리 둘레에 과자집 8채', count: 8,
  looks: ['흰 아이싱 박공지붕에 색색 사탕', '진저브레드 갈색 벽', '마주 보는 두 채 지붕 위 빨간 딸기', '세 채의 지붕 뒤 벽돌 굴뚝'] });
const SMOKE_ID = D.subject('굴뚝 연기', { need: '굴뚝마다 연기가 뭉게뭉게 피어올라', count: 3, rgb: [236, 236, 246],
  looks: ['흰 뭉게구름 덩어리가 위로 떠오르며 점점 커지고 옅어진다'] });
const SNOW = [240, 246, 255], GOLD = [255, 204, 70], ICING = [250, 244, 234];
const LIGHT_COL = [[255, 240, 160], [255, 80, 72], [120, 200, 255], [255, 255, 255]];
const hash = (a, b, c) => { let h = (a * 374761393 + b * 668265263 + c * 2147483647) | 0; h = (h ^ (h >>> 13)) * 1274126177; return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
const LIGHTS = [], CHIM = [];
const TREE_Y0 = 5, TREE_H = 48;                    // 잎은 y 5~53, 별은 그 위(높이 약 54+별)
const rad = y => {                                  // 5층 원뿔: 층마다 아래 끝이 바깥으로 퍼짐
  const t = (y - TREE_Y0) / TREE_H; if (t < 0 || t >= 1) return 0;
  const f = (t * 5) % 1; return 14 * (1 - t) * (0.62 + 0.38 * (1 - f)) + 1.2 * (1 - f);
};

function buildScene(B, diam) {
  const R0 = diam / 2, ring = diam / 120, rnd = B.rng(12);
  LIGHTS.length = 0; CHIM.length = 0;
  // 받침: 윗면 눈, 아래 3칸 밝은 흙, 그 아래 짙은 흙 + 눈 덩어리 6%
  for (let x = -R0; x < R0; x++) for (let z = -R0; z < R0; z++) {
    if (Math.hypot(x + 0.5, z + 0.5) > R0) continue;
    for (let y = -6; y < 0; y++) B.set(x, y, z, y === -1 ? (rnd() < 0.15 ? [226, 234, 248] : SNOW) : y >= -4 ? [168, 118, 74] : [104, 68, 44]);
    if (rnd() < 0.06) B.set(x, 0, z, [252, 253, 255]);
  }
  // 줄기 4×4, 받침 위 6칸
  for (let y = 0; y < 6; y++) for (let x = -2; x < 2; x++) for (let z = -2; z < 2; z++) B.set(x, y, z, [112, 68, 36]);
  // 잎: 층 안 높이에 따라 밝기, 복셀마다 얼룩
  B.as(TREE_ID);
  for (let y = TREE_Y0; y < TREE_Y0 + TREE_H; y++) {
    const r = rad(y), f = (((y - TREE_Y0) / TREE_H) * 5) % 1;
    for (let x = -16; x <= 16; x++) for (let z = -16; z <= 16; z++) {
      const d = Math.hypot(x + 0.5, z + 0.5); if (d > r) continue;
      const m = 0.82 + 0.3 * rnd(), lift = 0.85 + 0.35 * f;
      let c = [26 * m * lift | 0, 112 * m * lift | 0, 52 * m * lift | 0];
      if (f < 0.22 && d > r - 1.6 && rnd() < 0.5) c = SNOW;              // 층 아래 끝(퍼진 가장자리) 위쪽 눈
      B.set(x, y, z, c);
    }
  }
  const onTree = (t, turns, off, extra) => { const y = TREE_Y0 + 2 + t * (TREE_H - 6), a = t * Math.PI * 2 * turns + off, r = rad(y) + extra;
    return [Math.round(Math.cos(a) * r), Math.round(y), Math.round(Math.sin(a) * r)]; };
  for (let i = 0; i < 1400; i++) { const [x, y, z] = onTree(i / 1400, 6, 0, 0.5); B.set(x, y, z, GOLD); }        // 가랜드 6바퀴
  for (let i = 0; i < 120; i++) { const [x, y, z] = onTree(i / 120, 4.3, 1.7, 0.8); B.set(x, y, z, LIGHT_COL[i % 4], 2 + i % 4); LIGHTS.push([x + 0.5, y + 0.5, z + 0.5, i % 4]); }
  const ORN = [[220, 40, 44], [255, 200, 60], [50, 104, 236], [240, 240, 250], [255, 136, 40]];
  for (let n = 0; n < 30; n++) {                    // 오너먼트: 반지름 2 구
    const y = TREE_Y0 + 3 + rnd() * (TREE_H - 12), a = rnd() * Math.PI * 2, r = rad(y) + 0.5;
    const cx = Math.round(Math.cos(a) * r), cy = Math.round(y), cz = Math.round(Math.sin(a) * r);
    for (let dx = -2; dx <= 2; dx++) for (let dy = -2; dy <= 2; dy++) for (let dz = -2; dz <= 2; dz++)
      if (dx * dx + dy * dy + dz * dz <= 4.4) B.set(cx + dx, cy + dy, cz + dz, ORN[n % 5]);
  }
  B.as(0);
  // 선물 4개: 리본 십자
  [[0.5, 5, [214, 36, 40]], [2.1, 4, [40, 150, 66]], [3.6, 5, [36, 92, 210]], [5.2, 4, [236, 236, 244]]].forEach(([a, s, c]) => {
    const gx = Math.round(Math.cos(a) * 18 - s / 2), gz = Math.round(Math.sin(a) * 18 - s / 2), m = s >> 1;
    for (let x = 0; x < s; x++) for (let y = 0; y < s; y++) for (let z = 0; z < s; z++) B.set(gx + x, y, gz + z, x === m || z === m ? GOLD : c);
  });
  // 과자집 8채: 반지름 36·44 번갈아, 정면이 트리를 봄
  for (let i = 0; i < 8; i++) {
    const a = i / 8 * Math.PI * 2 + 0.2, r = (i % 2 ? 44 : 36) * ring;
    B.as(HOUSE_ID); house(B, i, Math.cos(a) * r, Math.sin(a) * r, 4 + (i % 2), 4 + ((i >> 1) % 2), 7 + (i % 3)); B.as(0);
  }
}

// 집: 로컬 좌표(lx 오른쪽, lz 트리 쪽)로 모양을 정하고 월드 칸마다 역변환해서 채운다(비스듬해도 구멍 없음)
function house(B, i, cx, cz, hw, hd, wh) {
  const L = Math.hypot(cx, cz), fx = -cx / L, fz = -cz / L, rx = -fz, rz = fx;
  const wall = i % 2 ? [204, 116, 52] : [178, 96, 44], mortar = [240, 178, 112], ext = Math.max(hw, hd) + 5;
  const CANDY = [[255, 70, 80], [90, 190, 255], [255, 220, 60], [110, 220, 110], [190, 110, 255], [255, 150, 200]];
  const local = (lx, lz) => [Math.floor(cx + lx * rx + lz * fx), Math.floor(cz + lx * rz + lz * fz)];
  for (let X = Math.floor(cx - ext); X <= cx + ext; X++) for (let Z = Math.floor(cz - ext); Z <= cz + ext; Z++) {
    const dx = X + 0.5 - cx, dz = Z + 0.5 - cz, lx = dx * rx + dz * rz, lz = dx * fx + dz * fz, ax = Math.abs(lx), az = Math.abs(lz);
    if (ax <= hw && az <= hd) for (let y = 0; y < wh; y++) {          // 벽
      let c = y % 3 === 2 ? mortar : wall;
      if (lz > hd - 1) {                                                 // 정면: 문과 창
        if (ax <= 1.1 && y <= 4) c = y === 4 ? mortar : [104, 56, 26];
        else if (Math.abs(ax - (hw - 1.8)) <= 1 && y >= 3 && y <= 5) c = (y + Math.round(lx)) % 2 ? [252, 244, 228] : [112, 60, 28];
      }
      const edge = ax > hw - 1 || az > hd - 1;
      if (edge && (y === wh - 1 || (y === wh - 2 && hash(X, Z, 1) < 0.4) || (y === wh - 3 && hash(X, Z, 2) < 0.12))) c = ICING;  // 처마 아이싱
      B.set(X, y, Z, c);
    }
    for (let ry = 0; ry <= hd + 1; ry++) {                              // 박공지붕(용마루는 lx 방향)
      const halfz = hd + 1.5 - ry; if (az > halfz || ax > hw + 1) continue;
      const surf = az > halfz - 1.5; if (!surf && ax > hw) continue;
      let c = surf ? ICING : wall;
      if (surf && hash(X, Z, ry) < 0.13) c = CANDY[(hash(Z, X, ry) * 6) | 0];
      B.set(X, wh + ry, Z, c);
    }
  }
  const top = wh + hd + 1, [qx, qz] = local(0, 0);
  B.set(qx, top + 1, qz, [220, 28, 40]); B.set(qx, top + 2, qz, [220, 28, 40]); B.set(qx, top + 3, qz, [40, 140, 60]);   // 체리
  if (i === 1 || i === 5) strawberry(B, ...local(hw - 1.5, 0), top + 1);
  if (i === 0 || i === 3 || i === 6) {                                   // 굴뚝: 뒤쪽 경사에서 솟음
    const lz = -hd * 0.5, [X0, Z0] = local(hw - 2, lz), yTop = wh + Math.ceil(hd + 1.5 - Math.abs(lz)) + 3;
    for (let y = wh; y <= yTop; y++) for (let a = 0; a < 2; a++) for (let b = 0; b < 2; b++)
      B.set(X0 + a, y, Z0 + b, y === yTop ? ICING : (y + a + b) % 2 ? [150, 66, 40] : [178, 86, 50]);
    CHIM.push({ x: X0 + 1, y: yTop + 1, z: Z0 + 1, ph: CHIM.length * 0.37 });
  }
  for (const s of [-1, 1]) {                                             // 문 양옆 장식
    const plx = s * 2.6, plz = hd + 1.6;
    for (let X = Math.floor(cx - ext); X <= cx + ext; X++) for (let Z = Math.floor(cz - ext); Z <= cz + ext; Z++) {
      const dx = X + 0.5 - cx, dz = Z + 0.5 - cz, lx = dx * rx + dz * rz, lz = dx * fx + dz * fz;
      if (Math.abs(lz - plz) > 0.6) continue;
      if (i % 2 === 0) {                                                 // 막대사탕
        if (Math.abs(lx - plx) < 0.6) for (let y = 0; y < 4; y++) B.set(X, y, Z, [244, 244, 244]);
        for (let y = 4; y <= 9; y++) { const u = lx - plx, v = y - 6.5, r = Math.hypot(u, v);
          if (r <= 2.3) B.set(X, y, Z, (Math.floor(Math.atan2(v, u) / (Math.PI / 3) + r * 0.9) & 1) ? [232, 36, 48] : [255, 246, 246]); }
      } else {                                                           // 지팡이 사탕(높이 7)
        if (Math.abs(lx - plx) < 0.6) for (let y = 0; y < 7; y++) B.set(X, y, Z, y % 2 ? [230, 36, 40] : [252, 252, 252]);
        if (Math.abs(lx - (plx + s)) < 0.6) B.set(X, 7, Z, [252, 252, 252]);
        if (Math.abs(lx - (plx + 2 * s)) < 0.6) B.set(X, 6, Z, [230, 36, 40]);
      }
    }
  }
}

function strawberry(B, cx, cz, y0) {                                     // 지름·높이 약 4, 아래가 뾰족
  const rr = [0.7, 1.4, 2, 1.9];
  for (let y = 0; y < 4; y++) for (let x = -2; x <= 2; x++) for (let z = -2; z <= 2; z++) {
    const d = Math.hypot(x, z); if (d > rr[y]) continue;
    B.set(cx + x, y0 + y, cz + z, d > rr[y] - 1 && hash(x + 9, y, z + 9) < 0.3 ? [255, 226, 90] : [222, 34, 52]);
  }
  for (let x = -2; x <= 2; x++) for (let z = -2; z <= 2; z++) { const d = Math.hypot(x, z), a = Math.atan2(z, x);
    if (d <= 0.7 + 1.6 * Math.abs(Math.cos(a * 2.5))) B.set(cx + x, y0 + 4, cz + z, [54, 164, 70]); }
  B.set(cx, y0 + 5, cz, [40, 120, 50]);
}

const diamFor = l => (l === 0 ? 80 : 120);
let builtDiam = diamFor(D.quality.level);
D.build(B => buildScene(B, builtDiam));
D.onQuality = l => { const d = diamFor(l); if (d !== builtDiam) { builtDiam = d; D.rebuild(B => buildScene(B, d)); } };

D.shade = (tag, x, y, z, t, o) => {
  if (tag >= 2 && tag <= 5) {                       // 조명 깜빡임: 켜짐 1.35 / 꺼짐 .45 (한 단계 이상 차이)
    o.L = Math.sin(t * 3 + hash(x, y, z) * 6.28) > 0 ? 1.35 : 0.45;
  }
};

// 썰매: 그림(_draw_sleigh.py 로 그림)을 40×30 으로 샘플링, 왼쪽 18칸 루돌프 / 나머지 썰매
let RUDOLPH = null, SLEIGH = null;
D.loadSprite('SLEIGH_PNG', { cols: 40, rows: 30 }).then(s => {
  if (!s) return;                                    // 못 불러오면 썰매만 빠진다
  RUDOLPH = D.sliceSprite(s, 0, 18); SLEIGH = D.sliceSprite(s, 18, 40); D.redraw();
});

// 별: 늘 카메라를 보는 오각별(폭 11, 두께 2)
const STAR = [];
for (let v = -5; v <= 5; v++) for (let u = -5; u <= 5; u++) {
  const a = Math.atan2(v, u) - Math.PI / 2, r = Math.hypot(u, v), k = Math.abs(((a / (Math.PI * 2 / 5)) % 1 + 1) % 1 - 0.5) * 2;
  if (r <= 2.2 + 3.4 * Math.pow(k, 2.2)) STAR.push([u, v]);
}
const STAR_C = [255, 214, 70], STAR_Y = TREE_Y0 + TREE_H + 4.5, REIN = [200, 24, 28], OUTLINE = [36, 18, 22];

D.dynamic = (R, t) => {
  const P0 = R.project(0, 0, 0), P1 = R.project(1, 0, 0), rxs = P1.x - P0.x, rzs = (R.project(0, 0, 1).x - P0.x);
  const len = Math.hypot(rxs, rzs) || 1, cx = rxs / len, cz = rzs / len;   // 화면 가로 = 월드 (cx,0,cz)
  R.as(TREE_ID);
  for (const [u, v] of STAR) for (let w = 0; w < 2; w++) {
    const dz = w - 0.5; R.voxel(u * cx - dz * cz, STAR_Y + v, u * cz + dz * cx, STAR_C, 1.2);
  }
  R.as(0);
  R.glow(0, STAR_Y, 0, [255, 220, 120], 22, 0.7);
  const q = R.quality.level;
  if (q > 0) for (let i = 0; i < LIGHTS.length; i += q === 2 ? 1 : 3) {
    const [x, y, z, ci] = LIGHTS[i];
    if (Math.sin(t * 3 + hash(x - 0.5, y - 0.5, z - 0.5) * 6.28) > 0) R.glow(x, y, z, LIGHT_COL[ci], 3.2, 0.35);
  }
  R.as(SMOKE_ID);
  // 굴뚝 연기: 7덩이가 20칸까지 오르며 커지고(1→4) 옅어짐, 굴뚝마다 시작이 다름
  for (const c of CHIM) for (let k = 0; k < 7; k++) {
    const u = ((t * 0.2 + c.ph + k / 7) % 1 + 1) % 1, wy = c.y + u * 20, rr = 1 + 3 * u;
    const wx = c.x + Math.sin(u * 6 + k + c.ph * 5) * 1.2 + u * 4, wz = c.z + Math.cos(u * 5 + k) * 0.8;
    const p = R.project(wx, wy, wz), pr = rr * R.S, al = 0.95 * Math.min(1, u * 5) * (1 - u * u);   // 흰 뭉게구름이 끝까지 하얗게 남다가 사라짐
    for (let j = -Math.ceil(pr); j <= pr; j++) for (let i = -Math.ceil(pr); i <= pr; i++) {
      const r = Math.hypot(i, j) / pr; if (r > 1) continue;
      const sh = j < 0 ? 248 : 222; R.blend(p.x + i, p.y + j, p.d + rr * 0.6, [sh, sh, sh + 6], al * (r > 0.8 ? 0.55 : 1));
    }
  }
  R.as(SLEIGH_ID);
  // 썰매 행렬: 반지름 27, 높이 26, 0.3rad 간격(요청 약 0.2 — 장면 배율로 키운 개체가 서로 덮지 않게 넓힘), 오르내림 엇갈림, 진행 방향으로 좌우 뒤집기, 1px 외곽선
  if (SLEIGH) {
    const A0 = t * 0.9, pts = [];
    for (let k = 0; k <= 5; k++) {
      const A = A0 + k * 0.3, y = 26 + Math.sin(t * 2.2 - k * 0.7) * 2.2;
      const x = Math.cos(A) * 27, z = Math.sin(A) * 27, vx = -Math.sin(A), vz = Math.cos(A);
      const p = R.project(x, y, z), flip = (vx * cx + vz * cz) > 0;
      // 크기: 원본 스프라이트 한 칸 = 복셀 한 칸으로 보고 0.6배(장면 배율 R.S 를 곱함) — 버퍼 px 0.6배로 읽으면 개체가 검사 기준보다 작다
      pts.push({ x, y, z, flip, scale: 0.6 * R.S * (1 + p.d / 220) });
    }
    for (let k = 0; k < 5; k++) { const a = pts[k], b = pts[k + 1]; R.line([a.x, a.y - 1.5, a.z], [b.x, b.y - 1.5, b.z], REIN); }
    pts.forEach((p, k) => R.sprite(k ? RUDOLPH : SLEIGH, p.x, p.y, p.z, { scale: p.scale, flip: p.flip, outline: OUTLINE, bias: 0.5 }));
  }
  R.as(0);
  // 눈송이 160개: 시간의 함수, 디오라마 뒤 빈 하늘에만
  const n = Math.round(160 * Math.max(0.5, R.quality.particles));
  for (let i = 0; i < n; i++) {
    const sp = 5 + hash(i, 1, 2) * 12, x = hash(i, 3, 4) * R.BW + Math.sin(t * 0.8 + i) * 3, y = (hash(i, 5, 6) * R.BH + t * sp) % R.BH;
    R.sky(x, y, [228, 234, 250], 0.85);
  }
};
D.start();
