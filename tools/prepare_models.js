// GLB (glTF 2.0) -> компактные модели для Debris Globe.
// node tools/prepare_models.js <папка с .glb> <site/models> [draco_decoder.js]
// Для каждой модели из MODELS: запекает иерархию узлов в вершины, центрирует, масштабирует
// до реального размера, квантует (позиции int16, нормали int8, uv int16), перекодирует
// текстуры в JPEG/PNG до 1024 px и пишет site/models/<id>.b64.txt + картинки + models.json.
'use strict';
const fs = require('fs'), path = require('path');
let sharp; try { sharp = require('sharp') } catch (e) { sharp = require('/opt/npm-tools/node_modules/sharp') }

// id, файл, NORAD-номера, длина по наибольшей оси (м, приблизительно), подпись
const MODELS = [
  ['landsat123', 'Landsat_1_2_and_3.glb', [6126, 7615, 10702], 4.0, 'Landsat 1–3 (NASA)'],
  ['landsat45', 'Landsat_4_and_5.glb', [13367, 14780], 6.5, 'Landsat 4–5 (NASA)'],
  ['acrimsat', 'Active_Cavity_Irradiance_Monitor_Satellite_AcrimSAT_A.glb', [26033], 1.6, 'ACRIMSAT (NASA)'],
  ['astp', 'Apollo_Soyuz.glb', [8032], 21.0, 'Аполлон — Союз (NASA)'],
  ['chandra', 'Chandra_X-ray_Observatory.glb', [25867], 19.5, 'Chandra (NASA)'],
  ['aqua', 'Aqua_B.glb', [27424], 16.7, 'Aqua (NASA)'],
  ['aquarius', 'Aquarius_B_unfurled.glb', [37673], 5.4, 'SAC-D/Aquarius (NASA)'],
  ['aim', 'Aeronomy_of_Ice_in_the_Mesosphere.glb', [31304], 2.0, 'AIM (NASA)'],
  ['ace', 'Advanced_Composition_Explorer.glb', [24912], 8.3, 'ACE (NASA)'],
  ['iss', 'International Space Station (ISS) (B).glb', [25544], 109, 'МКС (NASA)'],
  ['hubble', 'Hubble Space Telescope (A).glb', [20580], 13.2, 'Хаббл (NASA)'],
  ['terra', 'Terra.glb', [25994], 17, 'Terra (NASA)'],
  ['aura', 'Aura (B).glb', [28376], 17.3, 'Aura (NASA)'],
  ['goes', 'Geostationary Operational Environmental Satellites.glb', [41866, 43226, 51850, 60133], 18, 'GOES-R (NASA/NOAA)'],
  ['icesat2', 'Ice, Clouds, and Land Elevation Satellite-2 (ICESat-2) (B).glb', [43613], 7.3, 'ICESat-2 (NASA)'],
  ['jason1', 'Jason 1.glb', [26997], 9.5, 'Jason-1 (NASA)'],
  ['jason2', 'Ocean Surface Topography Mission (OSTM Jason-2).glb', [33105, 41240], 9.5, 'Jason-2 (NASA)'],
  ['sentinel6', 'Jason Continuity of Service (Sentinel-6).glb', [46984, 66514], 5.1, 'Sentinel-6 (NASA)'],
  ['suomi', 'Suomi National Polar-orbiting Partnership (Suomi NPP).glb', [37849], 9, 'Suomi NPP (NASA)'],
  ['tdrs', 'Tracking and Data Relay Satellites (TDRS) (C).glb', [13969, 19548, 19883, 21639, 22314, 23613, 26388, 27389, 27566, 39070, 39504, 42915], 21, 'TDRS (NASA)'],
  ['tdrsb', 'Tracking and Data Relay Satellites (TDRS) (B).glb', [26388, 27389, 27566, 39070, 39504, 42915], 21, 'TDRS (NASA)'],
  ['starlink', 'SpaceXStarlinkSatelliteHighRes.glb', [], 11.9, 'Starlink (модель: codec, CGTrader)'],
  ['glonassm', 'glonass-m.glb', [], 7.2, 'ГЛОНАСС-М (модель: tashtego, Sketchfab, CC BY 4.0)'],
  ['glonassk1', 'glonass_k1.glb', [], 15.2, 'ГЛОНАСС-К1 (модель: Ilya, Sketchfab, CC BY-NC-ND 4.0)'],
];
const TEX_MAX = 1024;

const [, , srcDir, outDir, dracoPath] = process.argv;
if (!srcDir || !outDir) { console.log('usage: node tools/prepare_models.js <glb dir> <site/models> [draco_decoder.js]'); process.exit(1) }
fs.mkdirSync(outDir, { recursive: true });

let draco = null;
async function getDraco() {
  if (draco || !dracoPath) return draco;
  const M = require(path.resolve(dracoPath));
  draco = await (typeof M === 'function' ? M({}) : M.DracoDecoderModule({}));
  return draco;
}

function readGLB(buf) {
  if (buf.readUInt32LE(0) !== 0x46546C67) throw new Error('not a GLB');
  let o = 12, json = null, bin = null;
  while (o < buf.length) {
    const len = buf.readUInt32LE(o), type = buf.readUInt32LE(o + 4), d = buf.subarray(o + 8, o + 8 + len); o += 8 + len;
    if (type === 0x4E4F534A) json = JSON.parse(d.toString('utf8')); else if (type === 0x004E4942) bin = d;
  }
  return { json, bin };
}
const NC = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
function readAccessor(g, ai) {
  const a = g.json.accessors[ai], n = NC[a.type], out = new Float32Array(a.count * n);
  if (a.bufferView === undefined) return out;
  const bv = g.json.bufferViews[a.bufferView];
  const csize = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 }[a.componentType];
  const stride = bv.byteStride || csize * n, base = (bv.byteOffset || 0) + (a.byteOffset || 0);
  const dv = new DataView(g.bin.buffer, g.bin.byteOffset);
  const rd = { 5126: o => dv.getFloat32(o, true), 5125: o => dv.getUint32(o, true), 5123: o => dv.getUint16(o, true), 5121: o => dv.getUint8(o), 5122: o => dv.getInt16(o, true), 5120: o => dv.getInt8(o) }[a.componentType];
  const norm = a.normalized ? { 5121: 255, 5123: 65535, 5120: 127, 5122: 32767 }[a.componentType] : 0;
  for (let i = 0; i < a.count; i++) for (let k = 0; k < n; k++) {
    let v = rd(base + i * stride + k * csize); if (norm) v = Math.max(-1, v / norm); out[i * n + k] = v;
  }
  return out;
}
async function decodeDraco(g, prim) {
  const ext = prim.extensions.KHR_draco_mesh_compression, D = await getDraco();
  if (!D) throw new Error('нужен draco_decoder.js');
  const bv = g.json.bufferViews[ext.bufferView];
  const data = new Int8Array(g.bin.buffer, g.bin.byteOffset + (bv.byteOffset || 0), bv.byteLength);
  const dec = new D.Decoder(), buf = new D.DecoderBuffer(); buf.Init(data, data.length);
  const mesh = new D.Mesh(); const st = dec.DecodeBufferToMesh(buf, mesh);
  if (!st.ok() || !mesh.ptr) throw new Error('draco: ' + st.error_msg());
  const out = {}, nv = mesh.num_points();
  for (const [name, id] of Object.entries(ext.attributes)) {
    const att = dec.GetAttributeByUniqueId(mesh, id), nc = att.num_components();
    const arr = new D.DracoFloat32Array(); dec.GetAttributeFloatForAllPoints(mesh, att, arr);
    const f = new Float32Array(nv * nc); for (let i = 0; i < f.length; i++) f[i] = arr.GetValue(i); D.destroy(arr);
    out[name] = { data: f, n: nc };
  }
  const nf = mesh.num_faces(), idx = new Uint32Array(nf * 3), fa = new D.DracoInt32Array();
  for (let i = 0; i < nf; i++) { dec.GetFaceFromMesh(mesh, i, fa); idx[i * 3] = fa.GetValue(0); idx[i * 3 + 1] = fa.GetValue(1); idx[i * 3 + 2] = fa.GetValue(2) }
  D.destroy(fa); D.destroy(mesh); D.destroy(buf); D.destroy(dec);
  return { attrs: out, idx, nv };
}
function mat4Mul(a, b) { const o = new Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + j] * b[i * 4 + k]; o[i * 4 + j] = s } return o }
function nodeMatrix(n) {
  if (n.matrix) return n.matrix.slice();
  const [x, y, z, w] = n.rotation || [0, 0, 0, 1], [sx, sy, sz] = n.scale || [1, 1, 1], [tx, ty, tz] = n.translation || [0, 0, 0];
  return [(1 - 2 * (y * y + z * z)) * sx, (2 * (x * y + z * w)) * sx, (2 * (x * z - y * w)) * sx, 0,
  (2 * (x * y - z * w)) * sy, (1 - 2 * (x * x + z * z)) * sy, (2 * (y * z + x * w)) * sy, 0,
  (2 * (x * z + y * w)) * sz, (2 * (y * z - x * w)) * sz, (1 - 2 * (x * x + y * y)) * sz, 0, tx, ty, tz, 1];
}
async function encodeImage(g, ii, file, kind) {
  const im = g.json.images[ii]; let src;
  if (im.bufferView !== undefined) { const bv = g.json.bufferViews[im.bufferView]; src = g.bin.subarray(bv.byteOffset || 0, (bv.byteOffset || 0) + bv.byteLength) }
  else return null;
  let s = sharp(src); const meta = await s.metadata();
  s = s.resize({ width: Math.min(TEX_MAX, meta.width), height: Math.min(TEX_MAX, meta.height), fit: 'fill' });
  const alpha = kind === 'base' && meta.hasAlpha && (await sharp(src).stats()).channels[3]?.min < 250;
  const ext = alpha ? 'png' : 'jpg';
  await (alpha ? s.png({ compressionLevel: 9, palette: false }) : s.flatten({ background: '#000' }).jpeg({ quality: kind === 'nrm' ? 92 : 85, mozjpeg: true })).toFile(file + '.' + ext);
  return path.basename(file) + '.' + ext;
}

async function convert([id, file, norads, size, label]) {
  const fp = path.join(srcDir, file);
  if (!fs.existsSync(fp)) { console.log('нет файла', file); return null }
  const g = readGLB(fs.readFileSync(fp));
  const used = g.json.extensionsUsed || [];
  if (used.includes('KHR_draco_mesh_compression') && !dracoPath) { console.log('пропуск (Draco, нет распаковщика):', file); return null }
  const prims = [];
  const scene = g.json.scenes[g.json.scene || 0];
  const walk = (ni, parent) => {
    const n = g.json.nodes[ni], m = mat4Mul(parent, nodeMatrix(n));
    if (n.mesh !== undefined) for (const p of g.json.meshes[n.mesh].primitives) if ((p.mode ?? 4) === 4) prims.push({ p, m });
    for (const c of n.children || []) walk(c, m);
  };
  for (const r of scene.nodes) walk(r, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
  const out = [];
  let mn = [1e30, 1e30, 1e30], mx = [-1e30, -1e30, -1e30];
  for (const { p, m } of prims) {
    let pos, nrm, uv, idx, nv;
    if (p.extensions && p.extensions.KHR_draco_mesh_compression) {
      const d = await decodeDraco(g, p); nv = d.nv; pos = d.attrs.POSITION.data; nrm = d.attrs.NORMAL ? d.attrs.NORMAL.data : null; uv = d.attrs.TEXCOORD_0 ? d.attrs.TEXCOORD_0.data : null; idx = d.idx;
    } else {
      pos = readAccessor(g, p.attributes.POSITION); nv = pos.length / 3;
      nrm = p.attributes.NORMAL !== undefined ? readAccessor(g, p.attributes.NORMAL) : null;
      uv = p.attributes.TEXCOORD_0 !== undefined ? readAccessor(g, p.attributes.TEXCOORD_0) : null;
      idx = p.indices !== undefined ? Uint32Array.from(readAccessor(g, p.indices)) : Uint32Array.from({ length: nv }, (_, i) => i);
    }
    // запекаем матрицу узла
    const P = new Float32Array(nv * 3), Nn = new Float32Array(nv * 3);
    const det = m[0] * (m[5] * m[10] - m[6] * m[9]) - m[4] * (m[1] * m[10] - m[2] * m[9]) + m[8] * (m[1] * m[6] - m[2] * m[5]);
    for (let i = 0; i < nv; i++) {
      const x = pos[i * 3], y = pos[i * 3 + 1], z = pos[i * 3 + 2];
      P[i * 3] = m[0] * x + m[4] * y + m[8] * z + m[12]; P[i * 3 + 1] = m[1] * x + m[5] * y + m[9] * z + m[13]; P[i * 3 + 2] = m[2] * x + m[6] * y + m[10] * z + m[14];
      for (let k = 0; k < 3; k++) { mn[k] = Math.min(mn[k], P[i * 3 + k]); mx[k] = Math.max(mx[k], P[i * 3 + k]) }
      if (nrm) { const a = nrm[i * 3], b = nrm[i * 3 + 1], c = nrm[i * 3 + 2]; // нормаль: обратная транспонированная (для масштаба достаточно поделить на квадрат масштаба)
        const sx = m[0] * m[0] + m[1] * m[1] + m[2] * m[2], sy = m[4] * m[4] + m[5] * m[5] + m[6] * m[6], sz = m[8] * m[8] + m[9] * m[9] + m[10] * m[10];
        const u = a / sx, v = b / sy, w = c / sz;
        let X = m[0] * u + m[4] * v + m[8] * w, Y = m[1] * u + m[5] * v + m[9] * w, Z = m[2] * u + m[6] * v + m[10] * w; const L = Math.hypot(X, Y, Z) || 1;
        Nn[i * 3] = X / L; Nn[i * 3 + 1] = Y / L; Nn[i * 3 + 2] = Z / L;
      }
    }
    if (det < 0) for (let t = 0; t < idx.length; t += 3) { const q = idx[t + 1]; idx[t + 1] = idx[t + 2]; idx[t + 2] = q }
    if (!nrm) { // плоские нормали по треугольникам
      for (let t = 0; t < idx.length; t += 3) { const a = idx[t] * 3, b = idx[t + 1] * 3, c = idx[t + 2] * 3;
        const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2];
        const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; for (const q of [a, b, c]) { Nn[q] += nx; Nn[q + 1] += ny; Nn[q + 2] += nz } }
      for (let i = 0; i < nv; i++) { const L = Math.hypot(Nn[i * 3], Nn[i * 3 + 1], Nn[i * 3 + 2]) || 1; Nn[i * 3] /= L; Nn[i * 3 + 1] /= L; Nn[i * 3 + 2] /= L }
    }
    let UV = uv;
    const mat = g.json.materials ? g.json.materials[p.material ?? -1] : null;
    const tt = mat && mat.pbrMetallicRoughness && mat.pbrMetallicRoughness.baseColorTexture && mat.pbrMetallicRoughness.baseColorTexture.extensions && mat.pbrMetallicRoughness.baseColorTexture.extensions.KHR_texture_transform;
    if (UV && tt) { const [ox, oy] = tt.offset || [0, 0], [sx, sy] = tt.scale || [1, 1]; UV = Float32Array.from(UV, (v, i) => i % 2 ? v * sy + oy : v * sx + ox) }
    out.push({ P, N: Nn, UV, idx, nv, mat: p.material ?? -1 });
  }
  // центр и масштаб
  const ext = [mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]], c = [(mx[0] + mn[0]) / 2, (mx[1] + mn[1]) / 2, (mx[2] + mn[2]) / 2];
  const k = size / Math.max(...ext);
  // материалы и текстуры
  const texCache = new Map(), mats = [];
  const texOf = async (ti, kind) => {
    if (ti === undefined) return -1; const t = g.json.textures[ti]; const src = t.source ?? (t.extensions && t.extensions.EXT_texture_webp && t.extensions.EXT_texture_webp.source);
    const key = src + ':' + kind; if (texCache.has(key)) return texCache.get(key);
    const name = await encodeImage(g, src, path.join(outDir, `${id}_t${texCache.size}`), kind); if (!name) { texCache.set(key, -1); return -1 } const j = files.length; files.push(name); texCache.set(key, j); return j;
  };
  const files = [];
  for (const m of g.json.materials || []) {
    const pb = m.pbrMetallicRoughness || {};
    mats.push({
      name: m.name || '', base: pb.baseColorFactor || [1, 1, 1, 1], metal: pb.metallicFactor ?? 1, rough: pb.roughnessFactor ?? 1, emis: m.emissiveFactor || [0, 0, 0],
      tBase: await texOf(pb.baseColorTexture && pb.baseColorTexture.index, 'base'), tMR: await texOf(pb.metallicRoughnessTexture && pb.metallicRoughnessTexture.index, 'mr'),
      tNrm: await texOf(m.normalTexture && m.normalTexture.index, 'nrm'), tEm: await texOf(m.emissiveTexture && m.emissiveTexture.index, 'base'),
      alpha: m.alphaMode || 'OPAQUE', cut: m.alphaCutoff ?? .5, ds: !!m.doubleSided,
    });
  }
  if (!mats.length) mats.push({ name: 'default', base: [.8, .8, .8, 1], metal: 0, rough: .6, emis: [0, 0, 0], tBase: -1, tMR: -1, tNrm: -1, tEm: -1, alpha: 'OPAQUE', cut: .5, ds: true });
  // упаковка: позиции int16 в кубе [-size/2, size/2], нормали int8, uv int16 с диапазоном на примитив, индексы uint16/uint32
  const half = size / 2 * 1.0001, chunks = [], header = { id, label, norads, size, half, mats, files, prims: [] };
  let off = 0; const push = (ta) => { const b = Buffer.from(ta.buffer, ta.byteOffset, ta.byteLength); const pad = (4 - (b.length % 4)) % 4; chunks.push(b, Buffer.alloc(pad)); const o = off; off += b.length + pad; return o };
  let tris = 0;
  for (const pr of out) {
    const q = new Int16Array(pr.nv * 3), n8 = new Int8Array(pr.nv * 4);
    for (let i = 0; i < pr.nv; i++) {
      for (let a = 0; a < 3; a++) q[i * 3 + a] = Math.round(Math.max(-1, Math.min(1, (pr.P[i * 3 + a] - c[a]) * k / half)) * 32767);
      for (let a = 0; a < 3; a++) n8[i * 4 + a] = Math.round(pr.N[i * 3 + a] * 127);
    }
    const h = { mat: Math.max(0, pr.mat), nv: pr.nv, ni: pr.idx.length, pos: push(q), nrm: push(n8) };
    if (pr.UV) { let u0 = 1e9, u1 = -1e9, v0 = 1e9, v1 = -1e9; for (let i = 0; i < pr.nv; i++) { u0 = Math.min(u0, pr.UV[i * 2]); u1 = Math.max(u1, pr.UV[i * 2]); v0 = Math.min(v0, pr.UV[i * 2 + 1]); v1 = Math.max(v1, pr.UV[i * 2 + 1]) }
      const du = Math.max(1e-6, u1 - u0), dv = Math.max(1e-6, v1 - v0), uq = new Uint16Array(pr.nv * 2);
      for (let i = 0; i < pr.nv; i++) { uq[i * 2] = Math.round((pr.UV[i * 2] - u0) / du * 65535); uq[i * 2 + 1] = Math.round((pr.UV[i * 2 + 1] - v0) / dv * 65535) }
      h.uv = push(uq); h.uvr = [u0, v0, du, dv];
    }
    { // склейка одинаковых вершин (многие модели NASA без индексов)
      const map = new Map(), remap = new Int32Array(pr.nv), uqv = h.uv !== undefined ? null : null; let nn = 0;
      const UVq = pr.UV ? (() => { let u0 = h.uvr[0], v0 = h.uvr[1], du = h.uvr[2], dv = h.uvr[3]; return i => Math.round((pr.UV[i * 2] - u0) / du * 65535) + ',' + Math.round((pr.UV[i * 2 + 1] - v0) / dv * 65535) })() : () => '';
      const nq = new Int16Array(pr.nv * 3), nn8 = new Int8Array(pr.nv * 4), uvn = pr.UV ? new Uint16Array(pr.nv * 2) : null, oldUv = pr.UV ? new Uint16Array(chunks[chunks.length - 2].buffer, chunks[chunks.length - 2].byteOffset, pr.nv * 2) : null;
      for (let i = 0; i < pr.nv; i++) { const key = q[i * 3] + ',' + q[i * 3 + 1] + ',' + q[i * 3 + 2] + ',' + n8[i * 4] + ',' + n8[i * 4 + 1] + ',' + n8[i * 4 + 2] + ',' + UVq(i);
        let j = map.get(key); if (j === undefined) { j = nn++; map.set(key, j); nq.set(q.subarray(i * 3, i * 3 + 3), j * 3); nn8.set(n8.subarray(i * 4, i * 4 + 4), j * 4); if (uvn) uvn.set(oldUv.subarray(i * 2, i * 2 + 2), j * 2) } remap[i] = j }
      if (nn < pr.nv * 0.9) { // перезаписываем уже добавленные куски
        chunks.length -= (pr.UV ? 6 : 4); off = h.pos; const q2 = nq.slice(0, nn * 3), n2 = nn8.slice(0, nn * 4); h.pos = push(q2); h.nrm = push(n2); if (uvn) h.uv = push(uvn.slice(0, nn * 2));
        pr.idx = Uint32Array.from(pr.idx, k => remap[k]); pr.nv = nn; h.nv = nn }
    }
    const big = pr.nv > 65535; h.i32 = big; h.idx = push(big ? pr.idx : Uint16Array.from(pr.idx)); tris += pr.idx.length / 3;
    header.prims.push(h);
  }
  const bin = Buffer.concat(chunks), hj = Buffer.from(JSON.stringify(header)), hl = Buffer.alloc(4); hl.writeUInt32LE(hj.length);
  const all = Buffer.concat([Buffer.from('DBM1'), hl, hj, Buffer.alloc((4 - (hj.length % 4)) % 4), bin]);
  fs.writeFileSync(path.join(outDir, id + '.b64.txt'), all.toString('base64'));
  const tsize = files.reduce((s, f) => s + fs.statSync(path.join(outDir, f)).size, 0);
  console.log(`${id}: ${out.length} частей, ${tris} треугольников, геометрия ${(all.length / 1e6).toFixed(2)} МБ, текстур ${files.length} (${(tsize / 1e6).toFixed(2)} МБ), исходный размер ${ext.map(v => v.toFixed(2)).join('×')} → ×${k.toPrecision(3)}`);
  return { id, label, norads, size, file: id + '.b64.txt', files };
}

(async () => {
  const list = [];
  for (const m of MODELS) { try { const r = await convert(m); if (r) list.push(r) } catch (e) { console.log('ошибка', m[1], e.message) } }
  fs.writeFileSync(path.join(outDir, 'models.json'), JSON.stringify({ models: list }, null, 0));
  console.log('моделей:', list.length);
})();
