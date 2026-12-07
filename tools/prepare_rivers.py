#!/usr/bin/env python3
"""Реки Natural Earth -> site/data/rivers.json (слой «Реки» на глобусе).

Вход: zip «Rivers + lake centerlines» с naturalearthdata.com (1:10m или 1:50m),
      или распакованный .shp (рядом должен лежать .dbf).
Запуск: python3 prepare_rivers.py ne_10m_rivers_lake_centerlines.zip [site/data/rivers.json]

Без сторонних библиотек: читает shapefile (PolyLine, тип 3) и dbf вручную.
Формат выхода: {"q":[lon*100,lat*100,...], "n":[точек в линии...], "r":[scalerank линии...]}
"""
import io, json, struct, sys, zipfile, os

def read_dbf(b):
    n, hlen, rlen = struct.unpack('<IHH', b[4:12])
    fields, off = [], 32
    while b[off] != 0x0D:
        name = b[off:off + 11].split(b'\0')[0].decode('latin1'); flen = b[off + 16]
        fields.append((name, flen)); off += 32
    rows = []
    for i in range(n):
        p = hlen + i * rlen + 1; row = {}
        for name, flen in fields:
            row[name.lower()] = b[p:p + flen].decode('utf-8', 'replace').replace('\x00', '').strip(); p += flen
        rows.append(row)
    return rows

def read_shp(b):
    shapes, off = [], 100
    while off < len(b):
        _, clen = struct.unpack('>II', b[off:off + 8]); rec = b[off + 8: off + 8 + clen * 2]; off += 8 + clen * 2
        st = struct.unpack('<i', rec[:4])[0]
        if st not in (3, 13, 23, 5, 15, 25): shapes.append([]); continue
        nparts, npts = struct.unpack('<ii', rec[36:44])
        parts = list(struct.unpack('<%di' % nparts, rec[44:44 + 4 * nparts])) + [npts]
        base = 44 + 4 * nparts
        pts = struct.unpack('<%dd' % (2 * npts), rec[base:base + 16 * npts])
        shapes.append([[(pts[2 * j], pts[2 * j + 1]) for j in range(parts[k], parts[k + 1])] for k in range(nparts)])
    return shapes

def main():
    src = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else 'site/data/rivers.json'
    if src.endswith('.zip'):
        z = zipfile.ZipFile(src)
        shp = next(n for n in z.namelist() if n.endswith('.shp')); dbf = shp[:-4] + '.dbf'
        bs, bd = z.read(shp), z.read(dbf)
    else:
        bs, bd = open(src, 'rb').read(), open(src[:-4] + '.dbf', 'rb').read()
    shapes, rows = read_shp(bs), read_dbf(bd)
    q, n, r = [], [], []
    for parts, row in zip(shapes, rows):
        if row.get('featurecla', '').startswith('Lake'): continue  # осевые линии озёр не рисуем: озёра есть в маске воды
        try: rank = int(float(row.get('scalerank') or 10))
        except ValueError: rank = 10
        for line in parts:
            last = None; cnt = 0
            for lon, lat in line:
                p = (round(lon * 100), round(lat * 100))
                if p == last: continue
                q += p; last = p; cnt += 1
            if cnt >= 2: n.append(cnt); r.append(rank)
            else: del q[len(q) - 2 * cnt:]
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    json.dump({'src': 'Natural Earth rivers + lake centerlines (public domain)', 'q': q, 'n': n, 'r': r},
              open(out, 'w'), separators=(',', ':'))
    print('lines', len(n), 'points', len(q) // 2, 'bytes', os.path.getsize(out))

if __name__ == '__main__':
    main()
