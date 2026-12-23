// title: 일본식 정원 픽셀 디오라마
// hint: 드래그 회전 · 휠 확대 · Space 정지 · N 낮/밤
/* =====================================================================
 * 장면 — 일본식 정원 픽셀 디오라마 (examples 전용 모형: 집·연못·폭포·잉어·다리·석등·벚나무)
 *  요청 목록(주인공·움직임·성능)
 *   주인공: 둥근 받침(r46)+흰 단 두 겹 · 연못·폭포·연잎/연꽃·잉어 4 · 붉은 아치 다리 · 목조 집(툇마루·장지문·등롱)
 *           · 큰 석등+작은 석등 2 · 물받이·수반 · 벚나무 2 · 소나무 2 · 관목 22 · 디딤돌 7
 *   움직임: 좌우 흔들기(±35°) · 폭포 흐름 무늬 · 물 일렁임·반짝임 · 잉어 헤엄 · 꽃잎 180 낙하 · 별 깜빡임 · 구름 · 등불 흔들림
 *   성능:   버벅이면 꽃잎·관목 수를 줄인다(품질 1·0단계)
 *   후처리: 밝기 4단계 · 채도 1.25 · 색 24단위 · 외곽선(밤 남보라/낮 짙은 초록) · 10단 띠 하늘+바둑판 디더링
 *  주인공 표(D.subject 로 등록)
 *   | 주인공  | 요구 원문                       | 형태·색 요구                              |
 *   | 폭포    | 바위 언덕에서 연못으로 폭포 (폭 3) | 흰·파랑 줄무늬가 아래로 흐름 · 아래 물보라 |
 *   | 큰 석등 | 집 오른쪽 앞 큰 석등             | 회색 돌 석등 · 불창에 따뜻한 빛           |
 *   | 잉어    | 연못에 잉어 4마리 (4개체)         | 빨강·흰 몸통 6칸, 꼬리 살랑              |
 *   | 다리    | 붉은 아치 다리                   | 가운데가 솟은 붉은 아치 · 난간 기둥       |
 * ===================================================================== */
const qs = new URLSearchParams(location.search);
let night = !qs.get('day');
const D = createDiorama({ canvas: document.getElementById('view'), bw: 264, bh: 198, pitch: 33,
  yaw: 0, sway: 0.61, swayPeriod: 30, zoomMin: 0.7, zoomMax: 2.5, fit: 0.98, extraTop: 0, sky: ['#0a0c34', '#f6c2c8'] });
const FALL_ID = D.subject('폭포', { need: '바위 언덕에서 연못으로 떨어지는 폭포', looks: ['흰·파랑 줄무늬가 아래로 흐른다', '아래에 흰 물보라'] });
const LANTERN_ID = D.subject('큰 석등', { need: '집 오른쪽 앞 큰 석등', looks: ['회색 돌 석등', '불창에 따뜻한 빛'] });
const KOI_ID = D.subject('잉어', { need: '연못에서 헤엄치는 잉어 4마리', count: 4, looks: ['빨강·흰 몸통', '꼬리가 살랑인다'] });
const BRIDGE_ID = D.subject('다리', { need: '연못을 건너는 붉은 아치 다리', looks: ['가운데가 솟은 붉은 아치', '난간 기둥'] });

const hash = (a, b, c) => { let h = (a * 374761393 + b * 668265263 + c * 1440662683) | 0; h = (h ^ (h >>> 13)) * 1274126177 | 0; return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
const RAD = 46;
const GRASS = [[104, 164, 70], [90, 148, 60], [120, 176, 80]], ROCK = [[150, 138, 120], [128, 118, 102], [170, 158, 138]];
const WOOD = [186, 138, 86], WOOD2 = [150, 104, 62], DARKW = [96, 62, 38], ROOF = [124, 80, 52], ROOF2 = [100, 64, 42];
const SHOJI = [248, 240, 220], SHOJI_BAR = [206, 184, 146], TATAMI = [204, 198, 132], STONE = [156, 148, 134], BARK = [98, 60, 40];
const PINK = [[252, 192, 212], [244, 168, 196], [255, 214, 228], [234, 146, 180]];
const inA = (x, z) => ((x - 3) / 19) ** 2 + ((z - 25) / 9) ** 2 < 1, inB = (x, z) => ((x + 11) / 9) ** 2 + ((z - 19) / 7) ** 2 < 1;
const inPond = (x, z) => inA(x, z) || inB(x, z);
const pondEdge = (x, z) => Math.min(Math.hypot((x - 3) / 19, (z - 25) / 9), Math.hypot((x + 11) / 9, (z - 19) / 7));
const LAMPS = [];       // 발광 후광 자리 [x,y,z,색,반지름,세기]
// 태그: 3 장지문(밤에 안에서 불 켠 듯) · 6 물 · 7 폭포 · 8 붉은 등롱 · 9 석등 불창 · 11 폭포 물보라

function rock(B, cx, cy, cz, r, h = 1) {
  for (let dx = -r; dx <= r; dx++) for (let dz = -r; dz <= r; dz++) for (let dy = -1; dy <= r * h; dy++) {
    const d = Math.hypot(dx, dz, dy / h); if (d > r + 0.35 - hash(cx + dx, cy + dy, cz + dz) * 0.6) continue;
    B.set(cx + dx, cy + dy, cz + dz, ROCK[(hash(dx + cx, dy, dz + cz) * 3) | 0]);
  }
}

function buildScene(B, q) {
  const rnd = B.rng(31); LAMPS.length = 0;
  // 받침: 잔디 세 톤 / 밝은 흙 / 짙은 흙, 연못은 2칸 낮게 판다
  for (let x = -RAD; x <= RAD; x++) for (let z = -RAD; z <= RAD; z++) {
    if (Math.hypot(x + 0.5, z + 0.5) > RAD) continue;
    const p = inPond(x + 0.5, z + 0.5);
    for (let y = -5; y < 0; y++) {
      if (p && y >= -2) continue;
      if (p && y === -3) { const e = pondEdge(x + 0.5, z + 0.5); B.set(x, y, z, e > 0.7 ? [96, 206, 206] : e > 0.4 ? [70, 182, 196] : [52, 156, 182], 6); continue; }
      B.set(x, y, z, y === -1 ? GRASS[(hash(x, 0, z) * 3) | 0] : y >= -3 ? [150, 112, 72] : [100, 74, 50]);
    }
  }
  // 흰 단 두 겹(안쪽 높고 바깥 낮음, 폭 2) + 금색 줄
  for (let x = -RAD - 5; x <= RAD + 5; x++) for (let z = -RAD - 5; z <= RAD + 5; z++) {
    const r = Math.hypot(x + 0.5, z + 0.5); if (r <= RAD || r > RAD + 4) continue;
    const outer = r > RAD + 2, top = outer ? -2 : 0;
    for (let y = -6; y <= top; y++) B.set(x, y, z, y === top - 1 ? [222, 184, 96] : [240, 236, 226]);
  }
  // 바위 26개(연못 둘레) + 왼쪽 큰 바위, 폭포 앞은 비움
  for (let i = 0; i < 26; i++) {
    const a = i / 26 * Math.PI * 2, x = Math.round(3 + Math.cos(a) * 21), z = Math.round(25 + Math.sin(a) * 10.6);
    if (x >= -18 && x <= -10 && z <= 17) continue;
    if (x >= 3 && x <= 11 && (z < 17 || z > 33)) continue;                    // 다리 자리
    if (Math.hypot(x, z) > RAD - 2) continue;
    rock(B, x, -2, z, 1 + (i % 5 === 0 ? 1 : 0), 0.8);                        // 낮은 바위: 물 위 잉어를 가리지 않게
  }
  for (const [x, z, r] of [[-21, 21, 2], [-20, 15, 2], [-23, 26, 2], [-2, 13, 1]]) rock(B, x, -2, z, r, 1.2);
  // 바위 언덕 + 폭포(폭 3, 앞면이 연못 쪽을 봄)
  rock(B, -14, -2, 9, 5, 1.9);
  B.as(FALL_ID);
  for (let x = -15; x <= -13; x++) {
    for (let z = 12; z <= 16; z++) for (let y = -2; y <= 9; y++) B.del(x, y, z);
    for (let y = -2; y <= 7; y++) B.set(x, y, 13, [196, 236, 246], 7);         // 떨어지는 물
    for (let z = 8; z <= 13; z++) { B.set(x, 8, z, [120, 200, 220], 7); B.del(x, 9, z); }
    for (const dz of [14, 15]) B.set(x, -3, dz, [240, 250, 252], 11);           // 물보라
  }
  B.as(0);
  // 연잎 5장(3×3 에서 한 칸 빠짐), 그중 4장에 연꽃
  [[10, 22, 0], [16, 28, 1], [-3, 27, 2], [19, 22, 3], [-1, 21, -1]].forEach(([x, z, f]) => {
    for (let dx = -1; dx <= 1; dx++) for (let dz = -1; dz <= 1; dz++) if (!(dx === 1 && dz === -1)) B.set(x + dx, -2, z + dz, [118, 176, 74]);
    if (f >= 0) { const c = f % 2 ? [252, 248, 242] : [246, 150, 190];
      B.set(x, -1, z, [255, 214, 90]); B.set(x - 1, -1, z, c); B.set(x + 1, -1, z, c); B.set(x, -1, z + 1, c); B.set(x, -1, z - 1, c); B.set(x, 0, z, c); }
  });
  // 붉은 아치 다리: z 12~36, 폭 5, 가운데 4칸 솟음, 난간 기둥 3칸마다
  B.as(BRIDGE_ID);
  for (let z = 12; z <= 36; z++) {
    const u = (z - 12) / 24, h = Math.round(4 * Math.sin(u * Math.PI));
    for (let x = 5; x <= 9; x++) { B.set(x, h, z, z % 2 ? [150, 96, 66] : [136, 84, 58]); B.set(x, h - 1, z, [110, 64, 44]); }
    for (const x of [4, 10]) { B.set(x, h, z, [214, 46, 34]); if (z % 3 === 0) { B.set(x, h + 1, z, [228, 54, 38]); B.set(x, h + 2, z, [240, 70, 44]); } else B.set(x, h + 2, z, [240, 70, 44]); }
  }
  B.as(0);
  // 집: x -15..15(31), z -17..-2(16), 툇마루 z -1..3
  const X0 = -15, X1 = 15, Z0 = -17, Z1 = -2;
  for (let x = X0; x <= X1; x++) for (let z = Z0; z <= Z1 + 5; z++) {
    if (z <= Z1) B.set(x, 0, z, STONE); else if (z === Z1 + 1) B.set(x, 0, z, STONE);
    for (let y = 1; y <= 2; y++) B.set(x, y, z, z > Z1 ? (z % 2 ? WOOD : [196, 150, 98]) : WOOD2);
  }
  for (let x = X0 + 1; x < X1; x++) for (let z = Z0 + 1; z < Z1; z++) B.set(x, 2, z, (x + z) % 7 === 0 ? [176, 172, 110] : TATAMI);
  for (let x = -3; x <= 3; x++) for (let z = -11; z <= -8; z++) B.set(x, 3, z, DARKW);       // 낮은 상
  for (let x = X0; x <= X1; x++) for (let z = Z0; z <= Z1; z++) {
    const edge = x === X0 || x === X1 || z === Z0 || z === Z1; if (!edge) continue;
    for (let y = 3; y <= 9; y++) {
      const post = ((x - X0) % 5 === 0 && (z === Z0 || z === Z1)) || ((z - Z0) % 5 === 0 && (x === X0 || x === X1)) || ((x === X0 || x === X1) && (z === Z0 || z === Z1));
      if (z === Z1 && !post && x > -6 && x < 6 && y < 9 && y > 3) continue;                 // 앞 장지문 가운데는 열림
      if (post) B.set(x, y, z, DARKW);
      else if (y === 3 || y === 9) B.set(x, y, z, WOOD);
      else { const bar = (x + z) % 2 === 0 || y % 2 === 0; B.set(x, y, z, bar ? SHOJI_BAR : SHOJI, 3); }
    }
  }
  // 박공지붕: 용마루 x 방향, 처마 2칸, 기와 두 톤 줄무늬
  const ZC = -9.5;
  for (let x = X0 - 2; x <= X1 + 2; x++) for (let z = Z0 - 2; z <= Z1 + 2; z++) {
    const dz = Math.abs(z + 0.5 - ZC), y = 10 + Math.floor(10 - dz);
    B.set(x, y, z, x % 2 ? ROOF : ROOF2); if (dz < 1) B.set(x, y + 1, z, DARKW);
  }
  for (const x of [X0, X1]) for (let z = Z0; z <= Z1; z++) {                                   // 박공 벽(크림 삼각형 + 나무 줄)
    const dz = Math.abs(z + 0.5 - ZC), yt = 10 + Math.floor(10 - dz);
    for (let y = 10; y < yt; y++) B.set(x, y, z, (y - 10) % 3 === 2 ? WOOD : [232, 214, 178]);
  }
  for (const x of [X0 + 1, X1 - 1]) { B.set(x, 9, Z1 + 3, DARKW); B.set(x, 8, Z1 + 3, [226, 52, 40], 8); B.set(x, 7, Z1 + 3, [226, 52, 40], 8);
    LAMPS.push([x + 0.5, 7.5, Z1 + 3.5, [255, 90, 60], 9, 0.55]); }
  // 디딤돌 7개: 앞 왼쪽 가장자리 → 툇마루
  for (let i = 0; i < 7; i++) { const u = i / 6, x = Math.round(-33 + 19 * u), z = Math.round(30 - 26 * u + Math.sin(u * 3) * 2);
    for (let dx = -1; dx <= 1; dx++) for (let dz = -1; dz <= 1; dz++) B.set(x + dx, 0, z + dz, [200, 196, 186]); }
  // 큰 석등(집 오른쪽 앞) + 흰 자갈
  const LX = 23, LZ = 7;
  for (let dx = -5; dx <= 5; dx++) for (let dz = -5; dz <= 5; dz++) if (Math.hypot(dx, dz) < 5) { const v = B.get(LX + dx, -1, LZ + dz); if (v) B.set(LX + dx, -1, LZ + dz, hash(dx, 1, dz) < 0.5 ? [236, 230, 214] : [214, 206, 190]); }
  B.as(LANTERN_ID); stoneLantern(B, LX, LZ, 6, true); B.as(0);
  stoneLantern(B, -26, 33, 3, false); stoneLantern(B, 26, 26, 3, false);
  // 대나무 물받이 + 돌 수반
  for (let y = 0; y < 6; y++) B.set(33, y, 15, [204, 186, 96]);
  for (let x = 29; x <= 33; x++) B.set(x, 5, 15, [214, 196, 104]);
  rock(B, 29, 0, 16, 1, 1); B.set(29, 2, 16, [70, 170, 180], 6);
  // 벚나무 두 그루(오른쪽 .85배), 떨어진 꽃잎
  sakura(B, -24, -27, 1, rnd); sakura(B, 24, -25, 0.85, rnd);
  pine(B, -36, -10, 1); pine(B, 37, 4, -1);
  // 관목: 품질에 따라 22 / 15 / 9
  const want = [9, 15, 22][q]; let placed = 0;
  for (let tries = 0; placed < want && tries < 400; tries++) {
    const x = Math.round(-40 + rnd() * 80), z = Math.round(-40 + rnd() * 80);
    if (Math.hypot(x, z) > RAD - 4 || pondEdge(x, z) < 1.35 || (x > -20 && x < 20 && z > -22 && z < 7) || B.has(x, 0, z) || B.has(x, 1, z)) continue;
    if (Math.hypot(x - LX, z - LZ) < 7 || (x > 2 && x < 12 && z > 8 && z < 40)) continue;
    const r = 1.6 + rnd() * 1.4, flower = placed % 2 === 0; placed++;
    for (let a = -3; a <= 3; a++) for (let b = -3; b <= 3; b++) for (let c = 0; c < 3; c++)
      if (Math.hypot(a, b, c * 1.3) < r) B.set(x + a, c, z + b, flower && hash(a + x, c, b + z) < 0.22 ? [214, 54, 60] : (a + b + c) & 1 ? [62, 124, 62] : [84, 146, 66]);
  }
  // 원판 밖으로 나간 땅 위 복셀 정리(흰 단은 남김)
  B.each((x, y, z) => { if (y >= 1 && y <= 3 && Math.hypot(x + 0.5, z + 0.5) > RAD) B.del(x, y, z); });
}

function stoneLantern(B, x0, z0, h, big) {
  const S1 = [176, 168, 150], S2 = [158, 150, 134];
  for (let y = 0; y < h; y++) B.set(x0, y, z0, S1), big && B.set(x0 + 1, y, z0, S1), big && B.set(x0, y, z0 + 1, S1), big && B.set(x0 + 1, y, z0 + 1, S1);
  const c = big ? 0.5 : 0, R1 = big ? 2.6 : 1.6;
  const ring = (y, r, col) => { for (let dx = -3; dx <= 4; dx++) for (let dz = -3; dz <= 4; dz++) if (Math.abs(dx - c) + Math.abs(dz - c) <= r) B.set(x0 + dx, y, z0 + dz, col); };
  ring(h, R1, S2);
  const fy = big ? [h + 1, h + 2, h + 3] : [h + 1];
  for (const y of fy) for (let dx = big ? -1 : -1; dx <= (big ? 2 : 1); dx++) for (let dz = big ? -1 : -1; dz <= (big ? 2 : 1); dz++) {
    const edge = big ? (dx === -1 || dx === 2 || dz === -1 || dz === 2) : (dx !== 0 || dz !== 0);
    const corner = big ? ((dx === -1 || dx === 2) && (dz === -1 || dz === 2)) : (dx !== 0 && dz !== 0);
    if (!edge && big) continue;
    const win = !corner;
    B.set(x0 + dx, y, z0 + dz, win ? [255, 222, 140] : S1, win ? 9 : 0);
  }
  const top = fy[fy.length - 1] + 1;
  ring(top, R1 + (big ? 1.5 : 1), S2); ring(top + 1, R1 - 0.2, S2); B.set(x0, top + 2, z0, S1); if (big) { B.set(x0 + 1, top + 2, z0 + 1, S1); B.set(x0, top + 3, z0, S1); }
  LAMPS.push([x0 + c + 0.5, fy[0] + (big ? 1 : 0) + 0.5, z0 + c + 0.5, [255, 210, 120], big ? 22 : 11, big ? 0.75 : 0.55]);
}

function sakura(B, TX, TZ, sc, rnd) {
  const H = Math.round(17 * sc);
  for (let y = 0; y < H; y++) { const wx = Math.round(Math.sin(y * 0.32) * 1.2);
    for (let dx = -2; dx <= 1; dx++) for (let dz = -2; dz <= 1; dz++) if (Math.hypot(dx + 0.5, dz + 0.5) < 2.2 + (y < 3 ? 0.6 : 0)) B.set(TX + dx + wx, y, TZ + dz, BARK); }
  const BR = [[-13, 24, 4], [12, 25, 7], [-5, 29, 11], [8, 30, -7], [-1, 33, -2]];
  for (const [bx, by, bz] of BR) for (let k = 0; k <= 24; k++) { const u = k / 24, x = Math.round(TX + bx * sc * u), y = Math.round(H - 2 + (by * sc - H + 2) * u), z = Math.round(TZ + bz * sc * u);
    B.set(x, y, z, BARK); B.set(x, y + 1, z, BARK); }
  const CL = [[0, 34, 0, 10], [-13, 28, 4, 8], [12, 29, 7, 9], [-5, 32, 11, 8], [8, 33, -7, 9], [-10, 31, -8, 8], [3, 38, 2, 7], [14, 26, -3, 6]];
  for (const [bx, by, bz, r] of CL) { const R = Math.round(r * sc);
    for (let a = -R; a <= R; a++) for (let b = -R; b <= R; b++) for (let c = -Math.round(R * 0.6); c <= Math.round(R * 0.6); c++) {
      if (Math.hypot(a, b, c / 0.6) > R || rnd() < 0.12) continue;
      const x = TX + Math.round(bx * sc) + a, y = Math.round(by * sc) + c, z = TZ + Math.round(bz * sc) + b;
      if (Math.hypot(x, z) > RAD + 2) continue;
      B.set(x, y, z, PINK[(hash(a, b, c) * 4) | 0]);
    } }
  for (let i = 0; i < 240; i++) { const x = Math.round(TX - 16 + rnd() * 32), z = Math.round(TZ - 10 + rnd() * 24);   // 떨어진 꽃잎(잔디 색을 바꿈)
    const v = B.get(x, -1, z); if (v && !B.has(x, 0, z) && Math.hypot(x, z) < RAD) B.set(x, -1, z, PINK[i & 3]); }
}

function pine(B, x0, z0, dir) {
  let x = x0;
  for (let y = 0; y < 11; y++) { B.set(Math.round(x), y, z0, BARK); B.set(Math.round(x) + 1, y, z0, BARK); B.set(Math.round(x), y, z0 + 1, BARK); x += dir * (y < 6 ? 0.55 : -0.25); }
  [[0, 11, 5], [-dir * 5, 8, 4], [dir * 4, 6, 3.5], [dir * 1, 13, 3.5]].forEach(([dx, y, r]) => {
    for (let a = -6; a <= 6; a++) for (let b = -6; b <= 6; b++) for (let c = 0; c < 2; c++)
      if (Math.hypot(a, b * 1.15) < r - c * 1.1) B.set(Math.round(x) + dx + a, y + c, z0 + b, c ? [96, 148, 62] : (a + b) & 1 ? [66, 118, 52] : [80, 134, 58]);
  });
}

let builtQ = D.quality.level;
D.build(B => buildScene(B, builtQ));
D.onQuality = l => { builtQ = l; D.rebuild(B => buildScene(B, l)); };

// ---- 낮밤
const NIGHT_SKY = [[10, 12, 52], [16, 26, 104], [30, 46, 170], [56, 72, 214], [96, 88, 226], [142, 98, 220], [190, 112, 206], [228, 142, 200], [248, 182, 206], [252, 214, 210]];
const DAY_SKY = [[84, 162, 238], [104, 176, 244], [126, 190, 248], [148, 204, 250], [170, 216, 252], [192, 228, 252], [210, 236, 252], [226, 244, 252], [238, 248, 250], [246, 252, 248]];
function moonPos() { const m = Math.min(D.BW, D.BH * 1.33); return [D.BW / 2 + m * 0.3, D.BH / 2 - m * 0.27, m * 0.085]; }
function skyFn(x, y) {
  const P = night ? NIGHT_SKY : DAY_SKY, v = y / (D.BH - 1) * 10; let i = Math.floor(v);
  if (v - i > 0.72 && (x + y) & 1) i++;                     // 띠 경계 바둑판 디더링
  let c = P[Math.min(9, i)].slice();
  if (night) {
    const [mx, my, mr] = moonPos(), d = Math.hypot(x - mx, y - my);
    if (d < mr - 1.5) c = [255, 242, 206]; else if (d < mr) c = [255, 150, 180];
    else if (d < mr * 2.2) { const f = ((1 - (d - mr) / (mr * 1.2)) ** 2) * 0.4; const ring = Math.floor(f * 6) / 6;  // 계단진 달무리
      c = c.map((v2, j) => v2 + ([250, 226, 190][j] - v2) * ring); }
  }
  return c;
}
function applyMode() {
  const o = D.opts; o.ambient = night ? 0.34 : 0.66; o.diffuse = night ? 0.46 : 0.5;
  o.sky = night ? ['#0a0c34', '#fcd6d2'] : ['#54a2ee', '#f6fcf8']; D.setSky(skyFn); D.redraw();
}
D.onKey = e => { if (e.key === 'n' || e.key === 'N') { night = !night; applyMode(); } };

D.shade = (tag, x, y, z, t, o) => {
  if (tag === 6) {                                          // 물: 월드 좌표 물결(진폭이 한 단계 이상), 반짝 칸
    const w = Math.sin(x * 0.55 + z * 0.35 + t * 1.8) + Math.sin(x * -0.3 + z * 0.8 - t * 1.3);
    o.L *= w > 0.9 ? 1.32 : w < -0.9 ? 0.82 : 1;
    if (hash(x, z, Math.floor(t * 2.5)) > 0.985) { o.r = 236; o.g = 252; o.b = 250; o.L = 1.2; }
  } else if (tag === 7) {                                   // 폭포: 월드 y 기준 줄무늬가 아래로 흐름. 1.45 / .7 은 셀 셰이딩 한 단계(.25)를 넘는다
    const on = Math.sin(y * 1.5 + z * 1.5 + x * 0.6 + t * 9) > 0.1;
    if (on) { o.r = 236; o.g = 252; o.b = 255; o.L = 1.3; } else { o.r = 70; o.g = 150; o.b = 200; o.L = night ? 0.95 : 1; }
  } else if (tag === 11) {                                  // 물보라
    o.L = Math.sin(t * 11 + x * 2.1 + z) > 0 ? 1.4 : 0.95;
  } else if (tag === 3 && night) { o.r = 255; o.g = 232; o.b = 176; o.L = 1.05; }
  else if (tag === 8) o.L = night ? 1.45 : 1.1;
  else if (tag === 9) o.L = night ? 1.35 + 0.15 * Math.sin(t * 13 + x) * Math.sin(t * 7.3) : 1.05;
};

// ---- 움직이는 것
const KOI = [
  { a: [236, 50, 36], b: [255, 248, 240], cx: -6, cz: 24, rx: 6, rz: 3.5, s: 0.55, p: 0 },
  { a: [255, 132, 30], b: [236, 50, 36], cx: 16, cz: 25, rx: 4.5, rz: 4, s: -0.6, p: 2 },
  { a: [255, 250, 244], b: [230, 52, 40], cx: 15, cz: 26, rx: 2.5, rz: 3.5, s: 0.7, p: 4 },
  { a: [255, 250, 236], b: [222, 200, 160], cx: -11, cz: 19, rx: 4.5, rz: 3, s: -0.65, p: 1 },
];
const STAR_COL = [[255, 120, 220], [110, 240, 255], [150, 255, 140], [255, 232, 110], [255, 255, 255]];
const CLOUDS = [[0.1, 0.12, 26], [0.32, 0.07, 18], [0.62, 0.15, 30], [0.86, 0.09, 20], [0.48, 0.3, 16]];
const TREES = [[-24, -27, 1], [24, -25, 0.85]];

D.dynamic = (R, t) => {
  // 잉어: 머리 쪽으로 몸통 6칸, 꼬리 살랑. 짙은 그림자 칸을 먼저 깔아 물빛과 대비를 만든다
  R.as(KOI_ID);
  for (const k of KOI) {
    const a = k.p + t * k.s, sg = Math.sign(k.s);
    const hx = k.cx + Math.cos(a) * k.rx, hz = k.cz + Math.sin(a) * k.rz;
    let tx = -Math.sin(a) * k.rx * sg, tz = Math.cos(a) * k.rz * sg; const tl = Math.hypot(tx, tz); tx /= tl; tz /= tl;
    for (let s = 0; s < 6; s++) {
      const w = Math.sin(t * 7 - s * 0.9) * s * 0.16, x = hx - tx * s * 1.1 + tz * w, z = hz - tz * s * 1.1 - tx * w;
      if (!inPond(x, z)) continue;
      R.voxel(x + 0.35, -2.75, z + 0.35, [16, 60, 74], 1);
      const col = s % 3 === 1 ? k.b : k.a, L = night ? 1.0 : 1.08;
      R.voxel(x, -2.0, z, col, L);
      if (s < 5) R.voxel(x + tz * 0.7, -2.0, z - tx * 0.7, s === 0 ? k.a : col, L);       // 몸통 2칸 폭(꼬리 끝만 1칸)
    }
  }
  R.as(0);
  // 꽃잎: 시간의 함수(떨어져 닿으면 다시 위에서), 수는 품질 단계로
  const n = Math.round(180 * R.quality.particles);
  for (let i = 0; i < n; i++) {
    const [TX, TZ] = TREES[i % 2], per = 9 + hash(i, 1, 0) * 8, u = ((t / per + hash(i, 2, 0)) % 1 + 1) % 1;
    const y = 36 - u * 36, x = TX - 14 + hash(i, 3, 0) * 28 + Math.sin(t * 1.3 + i) * 2 + u * 7, z = TZ - 8 + hash(i, 4, 0) * 22 + Math.cos(t + i) * 1.5;
    if (Math.hypot(x, z) > RAD) continue;
    R.voxel(x, y, z, PINK[i & 3], night ? 0.95 : 1.1, 0.45);
  }
  // 발광 후광(밤): 등롱·석등, 등불 흔들림
  if (night) for (const [x, y, z, c, r, s] of LAMPS) R.glow(x, y, z, c, r, s * (0.88 + 0.12 * Math.sin(t * 9 + x) * Math.sin(t * 5.3 + z)));
  if (night) R.glow(0, 6, -1, [255, 220, 160], 22, 0.22);   // 열린 장지문 안쪽 불빛
  // 하늘: 밤 별·구름 / 낮 뭉게구름
  if (night) {
    const [mx, my, mr] = moonPos();
    for (let i = 0; i < 46; i++) {
      const X = hash(i, 7, 1) * R.BW, Y = hash(i, 8, 1) * R.BH * 0.62, tw = Math.sin(t * 2.4 + i * 1.7); if (tw < -0.2) continue;
      const L = tw > 0.6 && i % 4 === 0 ? 2 : tw > 0.3 ? 1 : 0, c = STAR_COL[i % 5];
      R.sky(X, Y, c); for (let k = 1; k <= L; k++) { const f = k === L ? 0.55 : 1; R.sky(X + k, Y, c, f); R.sky(X - k, Y, c, f); R.sky(X, Y + k, c, f); R.sky(X, Y - k, c, f); }
    }
    for (const [dy, w, sp] of [[0.15, 1.6, 1.2], [0.55, 1.2, 0.8]]) {      // 달 앞을 지나는 보라 구름 두 줄
      const len = mr * w * 1.6, x0 = mx - mr * 2.5 + ((t * sp) % (mr * 5)), y0 = my - mr + mr * 2 * dy + 2;
      for (let x = 0; x < len; x++) for (let j = 0; j < 2; j++) if (!(j === 1 && (x < 3 || x > len - 3))) R.sky(x0 + x, y0 + j, [190, 120, 214]);
    }
  } else {
    for (const [cx0, cy, w] of CLOUDS) {
      const cx = ((cx0 + t * 0.006) % 1.25 - 0.12) * R.BW, Y0 = cy * R.BH;
      for (let y = -w * 0.5; y <= w * 0.3; y++) for (let x = -w; x <= w; x++) {
        const top = -w * 0.32 - Math.sin(x * 0.33) * w * 0.12 - Math.cos(x * 0.15) * w * 0.1 + Math.abs(x) * 0.26; if (y < top) continue;
        R.sky(cx + x, Y0 + y, y > w * 0.08 ? [204, 226, 248] : [255, 255, 255]);
      }
    }
  }
};

// ---- 후처리: 낮밤 색 보정 → 채도 1.25 → 밝기 4단계 → 색 24단위 → 외곽선
D.post = P => {
  const px = P.px, zb = P.zb, N = px.length;
  for (let q = 0; q < N; q++) {
    if (zb[q] <= -1e8) continue;
    const c = px[q]; let r = c & 255, g = c >> 8 & 255, b = c >> 16 & 255;
    const m = (r + g + b) / 3; r = m + (r - m) * 1.25; g = m + (g - m) * 1.25; b = m + (b - m) * 1.25;
    const lum = (r * 0.3 + g * 0.59 + b * 0.11) / 255;
    if (night) { const sh = Math.max(0, 0.5 - lum) * 0.9, hi = Math.max(0, lum - 0.6) * 0.7;
      r += (50 - r) * sh + (255 - r) * hi * 0.45; g += (40 - g) * sh + (206 - g) * hi * 0.3; b += (150 - b) * sh + (236 - b) * hi * 0.45; }
    else { if (g > r && g > b) { r += (g - r) * 0.42; b *= 0.72; }
      const sh = Math.max(0, 0.42 - lum) * 0.6, hi = Math.max(0, lum - 0.58) * 0.6;
      r += (56 - r) * sh + (255 - r) * hi * 0.4; g += (112 - g) * sh + (250 - g) * hi * 0.4; b += (124 - b) * sh + (212 - b) * hi * 0.4;
      r = r * 1.05 + 10; g = g * 1.05 + 10; b = b * 1.03 + 8; }
    px[q] = (0xff000000 | (Math.max(0, Math.min(255, b)) << 16) | (Math.max(0, Math.min(255, g)) << 8) | Math.max(0, Math.min(255, r))) >>> 0;
  }
  P.cel(4); P.posterize(24);
  P.outline(night ? [30, 18, 74] : [36, 62, 42], 5);
};

applyMode();
D.start();
