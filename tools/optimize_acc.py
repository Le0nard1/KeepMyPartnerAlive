"""Shrink Meshy accessory GLBs (static, ~1M triangles, 4k textures) for the web app. Only needs Pillow + numpy.

- vertex-clustering decimation: vertices in the same grid cell AND the same UV area are merged, so texture seams stay intact
- recenters the model (bounding box center at the origin), keeps Meshy's orientation (Y up, front = +Z)
- base color texture only, resized to a JPEG; no normals stored (three.js computes them)

Usage: python tools/optimize_acc.py <in.glb> <out.glb> [grid=90] [tex=512] [cut]
  cut: numpy expression on face centers x, y, z (original model units), faces where it's true are removed,
       e.g. mustache clip: "(y < -0.15) & (abs(x) < 0.22)"
  bend: "z0,degrees,length" bends everything in front of z0 (output units) downwards, e.g. scarf tail: "0.3,75,0.4"
"""
import io, json, struct, sys
import numpy as np
from PIL import Image

COMP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def read_glb(path):
    b = open(path, 'rb').read()
    jlen = struct.unpack_from('<I', b, 12)[0]
    j = json.loads(b[20:20 + jlen])
    off = 20 + jlen
    blen = struct.unpack_from('<I', b, off)[0]
    return j, b[off + 8: off + 8 + blen]


def acc(j, binb, ai):
    a = j['accessors'][ai]; bv = j['bufferViews'][a['bufferView']]
    n = NCOMP[a['type']]; dt = COMP[a['componentType']]
    start = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride')
    if stride and stride != n * np.dtype(dt).itemsize:
        raw = np.frombuffer(binb, dtype=np.uint8, count=stride * a['count'], offset=start).reshape(a['count'], stride)
        return raw[:, :n * np.dtype(dt).itemsize].copy().view(dt).reshape(a['count'], n)
    return np.frombuffer(binb, dtype=dt, count=a['count'] * n, offset=start).reshape(a['count'], n)


def node_matrix(n):
    if 'matrix' in n: return np.array(n['matrix'], dtype=np.float64).reshape(4, 4).T
    t = np.array(n.get('translation', [0, 0, 0])); s = np.array(n.get('scale', [1, 1, 1]))
    x, y, z, w = n.get('rotation', [0, 0, 0, 1])
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4); m[:3, :3] = r * s; m[:3, 3] = t
    return m


def main(src, dst, grid=90, tex=512, cut=None, bend=None):
    j, binb = read_glb(src)
    node = next(n for n in j['nodes'] if 'mesh' in n)
    prim = j['meshes'][node['mesh']]['primitives'][0]
    P = acc(j, binb, prim['attributes']['POSITION']).astype(np.float64)
    UV = acc(j, binb, prim['attributes']['TEXCOORD_0']).astype(np.float64)
    F = acc(j, binb, prim['indices']).reshape(-1, 3).astype(np.int64)
    M = node_matrix(node); P = P @ M[:3, :3].T + M[:3, 3]
    if cut:                                                    # drop faces whose center matches, e.g. a clip/pin
        c = P[F].mean(1); x, y, z = c[:, 0], c[:, 1], c[:, 2]
        drop = eval(cut, {'abs': np.abs}, {'x': x, 'y': y, 'z': z})
        print(f'cut {drop.sum()} of {len(F)} faces'); F = F[~drop]

    lo, hi = P.min(0), P.max(0); size = (hi - lo).max()
    cell = size / grid
    ci = np.floor((P - lo) / cell).astype(np.int64)
    # UV islands = connected parts of the index graph (glTF splits vertices at texture seams),
    # so merging only inside one island never mixes texture from neighbouring patches
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = len(P); e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]]])
    _, island = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
    key = ((ci[:, 0] * 131 + ci[:, 1]) * 131 + ci[:, 2]) * 2_000_000 + island
    uniq, inv = np.unique(key, return_inverse=True)
    cnt = np.bincount(inv).astype(np.float64)[:, None]
    # position: average over the whole grid cell (all islands), so neighbouring islands stay stitched together
    ckey = (ci[:, 0] * 131 + ci[:, 1]) * 131 + ci[:, 2]
    cu, cinv = np.unique(ckey, return_inverse=True)
    CP = np.zeros((len(cu), 3)); np.add.at(CP, cinv, P); CP /= np.bincount(cinv)[:, None]
    NP = np.zeros((len(uniq), 3)); NP[inv] = CP[cinv]
    NUV = np.zeros((len(uniq), 2)); np.add.at(NUV, inv, UV); NUV /= cnt
    NF = inv[F]
    ok = (NF[:, 0] != NF[:, 1]) & (NF[:, 1] != NF[:, 2]) & (NF[:, 0] != NF[:, 2])
    NF = NF[ok]
    NF = np.unique(NF, axis=0)                                 # drop exact duplicates
    used = np.unique(NF); remap = -np.ones(len(NP), np.int64); remap[used] = np.arange(len(used))
    NP, NUV, NF = NP[used], NUV[used], remap[NF]
    NP -= (NP.min(0) + NP.max(0)) / 2                          # center
    if bend:   # scarf tail: parts in front of z0 are bent down by up to `deg`, then center on the rest (the ring)
        z0, deg, L = (float(v) for v in bend.split(','))
        ring = NP[:, 2] <= z0; piv = np.array([NP[ring, 1].mean(), z0])
        t = np.clip((NP[:, 2] - z0) / L, 0, 1) * np.radians(deg)
        dy, dz = NP[:, 1] - piv[0], NP[:, 2] - piv[1]
        m = NP[:, 2] > z0
        NP[m, 1] = piv[0] + dy[m] * np.cos(t[m]) - dz[m] * np.sin(t[m])
        NP[m, 2] = piv[1] + dy[m] * np.sin(t[m]) + dz[m] * np.cos(t[m])
        c = (NP[ring].min(0) + NP[ring].max(0)) / 2; NP -= c
    print(f'islands {island.max()+1:6d} '); print(f'{src.split("/")[-1][8:40]:34s} {len(F):>8} -> {len(NF):>6} tris, {len(NP)} verts, size {np.round(NP.max(0) * 2, 3)}')

    # base color texture -> small JPEG
    mat = j['materials'][prim.get('material', 0)]
    ti = mat['pbrMetallicRoughness']['baseColorTexture']['index']
    im = j['images'][j['textures'][ti]['source']]; bv = j['bufferViews'][im['bufferView']]; s = bv.get('byteOffset', 0)
    pic = Image.open(io.BytesIO(binb[s:s + bv['byteLength']])).convert('RGB').resize((tex, tex), Image.LANCZOS)
    jb = io.BytesIO(); pic.save(jb, 'JPEG', quality=85, optimize=True); jpg = jb.getvalue()

    out = bytearray(); views = []
    def add(data, target=None):
        while len(out) % 4: out.append(0)
        v = {'buffer': 0, 'byteOffset': len(out), 'byteLength': len(data)}
        if target: v['target'] = target
        out.extend(data); views.append(v); return len(views) - 1
    pos = NP.astype(np.float32); uv = NUV.astype(np.float32)
    idx = NF.astype(np.uint16 if len(NP) < 65536 else np.uint32)
    vp, vu, vi, vimg = add(pos.tobytes(), 34962), add(uv.tobytes(), 34962), add(idx.tobytes(), 34963), add(jpg)
    g = {
        'asset': {'version': '2.0', 'generator': 'optimize_acc.py'},
        'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': 'acc'}],
        'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'TEXCOORD_0': 1}, 'indices': 2, 'material': 0}]}],
        'materials': [{'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0, 'roughnessFactor': .8}}],
        'textures': [{'source': 0, 'sampler': 0}], 'samplers': [{'magFilter': 9729, 'minFilter': 9987}],
        'images': [{'mimeType': 'image/jpeg', 'bufferView': vimg}],
        'accessors': [
            {'bufferView': vp, 'componentType': 5126, 'count': len(pos), 'type': 'VEC3', 'min': pos.min(0).tolist(), 'max': pos.max(0).tolist()},
            {'bufferView': vu, 'componentType': 5126, 'count': len(uv), 'type': 'VEC2'},
            {'bufferView': vi, 'componentType': 5123 if idx.dtype == np.uint16 else 5125, 'count': idx.size, 'type': 'SCALAR'}],
        'bufferViews': views, 'buffers': [{'byteLength': 0}]}
    while len(out) % 4: out.append(0)
    g['buffers'][0]['byteLength'] = len(out)
    js = json.dumps(g, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(out)
    with open(dst, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, total))
        f.write(struct.pack('<I4s', len(js), b'JSON')); f.write(js)
        f.write(struct.pack('<I4s', len(out), b'BIN\0')); f.write(out)
    print(f'{"":34s} wrote {dst} {total / 1e3:.0f} KB')


if __name__ == '__main__':
    a = sys.argv
    main(a[1], a[2], int(a[3]) if len(a) > 3 else 90, int(a[4]) if len(a) > 4 else 512, a[5] if len(a) > 5 and a[5] else None, a[6] if len(a) > 6 else None)
