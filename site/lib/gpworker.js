/* Debris Globe — пересчёт всех реальных орбит (SGP4) в фоновом потоке.
   Главный поток присылает строки gp.json один раз ('init'), затем просит пересчитать на момент ms ('pass').
   Ответ: Float32Array по 8 чисел на объект — a/RE, e, i, Ω, ω, M0 (= M − n·tSim), n, ok (1/0) —
   те же величины, что пишет setFromRV() в index.html. */
importScripts('satellite.min.js');
const MU = 398600.4418, RE = 6371;
let recs = [];

function elements(r, v, tSim, out, o) {
  const rr = Math.hypot(r.x, r.y, r.z), vv2 = v.x * v.x + v.y * v.y + v.z * v.z;
  const hx = r.y * v.z - r.z * v.y, hy = r.z * v.x - r.x * v.z, hz = r.x * v.y - r.y * v.x, h = Math.hypot(hx, hy, hz);
  const rv = r.x * v.x + r.y * v.y + r.z * v.z, k1 = vv2 - MU / rr;
  const ex = (k1 * r.x - rv * v.x) / MU, ey = (k1 * r.y - rv * v.y) / MU, ez = (k1 * r.z - rv * v.z) / MU;
  let e = Math.hypot(ex, ey, ez);
  const a = 1 / (2 / rr - vv2 / MU);
  if (!(a > 0) || e >= 0.999) { out[o + 7] = 0; return }
  const inc = Math.acos(Math.max(-1, Math.min(1, hz / h)));
  let O = Math.atan2(hx, -hy); if (Math.hypot(hx, hy) < 1e-9 * h) O = 0;
  const px = Math.cos(O), py = Math.sin(O);
  const qx = (-hz * py) / h, qy = (hz * px) / h, qz = (hx * py - hy * px) / h;
  const u = Math.atan2(r.x * qx + r.y * qy + r.z * qz, r.x * px + r.y * py);
  let w = 0, nu = u;
  if (e > 1e-7) { w = Math.atan2(ex * qx + ey * qy + ez * qz, ex * px + ey * py); nu = u - w } else e = 0;
  const E = Math.atan2(Math.sqrt(1 - e * e) * Math.sin(nu), e + Math.cos(nu)), M = E - e * Math.sin(E), n = Math.sqrt(MU / (a * a * a));
  out[o] = a / RE; out[o + 1] = e; out[o + 2] = inc; out[o + 3] = O; out[o + 4] = w; out[o + 5] = M - n * tSim; out[o + 6] = n; out[o + 7] = 1;
}

onmessage = ev => {
  const m = ev.data;
  if (m.type === 'init') {
    recs = [];
    for (const o of m.objs) { let sr = null; try { sr = satellite.json2satrec(o) } catch (e) { } recs.push(sr && !sr.error ? sr : null) }
    postMessage({ type: 'ready', n: recs.length });
  } else if (m.type === 'pass') {
    const t0 = performance.now(), date = new Date(m.ms), out = new Float32Array(recs.length * 8);
    for (let k = 0; k < recs.length; k++) {
      const sr = recs[k]; if (!sr) continue;
      try { const pv = satellite.propagate(sr, date); if (pv && pv.position && pv.velocity) elements(pv.position, pv.velocity, m.tSim, out, k * 8) } catch (e) { }
    }
    postMessage({ type: 'pass', id: m.id, ms: m.ms, epoch: m.epoch, out, took: performance.now() - t0 }, [out.buffer]);
  }
};
