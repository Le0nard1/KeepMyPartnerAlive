"""Shrink a Meshy/Mixamo GLB for the web app (no Node needed, only Pillow + numpy).

- keeps only the listed animations and flattens root motion (Hips X/Z) so they play in place
- resizes the base color texture to a JPEG, drops normal / metallic-roughness maps and tangents
- drops everything no longer referenced

Usage: python tools/optimize_glb.py <in.glb> <out.glb>
"""
import io, json, struct, sys
import numpy as np
from PIL import Image

KEEP = ['Idle_03', 'Short_Breathe_and_Look_Around', 'Stand_and_Drink', 'Cheer_with_Both_Hands_Up',
        'Clapping_Run', 'Happy_jump_f', 'Wave_One_Hand', 'Catching_Breath']
TEX_SIZE = 1024
COMP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def read_glb(path):
    b = open(path, 'rb').read()
    jlen = struct.unpack_from('<I', b, 12)[0]
    j = json.loads(b[20:20 + jlen])
    off = 20 + jlen
    blen = struct.unpack_from('<I', b, off)[0]
    return j, bytearray(b[off + 8: off + 8 + blen])


def accessor_array(j, binb, ai):
    a = j['accessors'][ai]; bv = j['bufferViews'][a['bufferView']]
    n = NCOMP[a['type']]; dt = COMP[a['componentType']]
    assert not bv.get('byteStride') or bv['byteStride'] == n * np.dtype(dt).itemsize
    start = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    return np.frombuffer(binb, dtype=dt, count=a['count'] * n, offset=start).reshape(a['count'], n)


def main(src, dst):
    j, binb = read_glb(src)
    nodes = j['nodes']

    # 1. animations: keep a subset, flatten root motion
    j['animations'] = [a for a in j['animations'] if a['name'] in KEEP]
    for a in j['animations']:
        for ch in a['channels']:
            t = ch['target']
            if nodes[t['node']].get('name') == 'mixamorig:Hips' and t['path'] == 'translation':
                ai = a['samplers'][ch['sampler']]['output']
                arr = accessor_array(j, binb, ai).copy()
                arr[:, 0] = arr[0, 0]; arr[:, 2] = arr[0, 2]
                acc = j['accessors'][ai]; bv = j['bufferViews'][acc['bufferView']]
                s = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
                binb[s:s + arr.nbytes] = arr.astype(np.float32).tobytes()
                acc['min'] = arr.min(0).tolist(); acc['max'] = arr.max(0).tolist()

    # 2. material: base color only
    base_tex = None
    for m in j['materials']:
        pbr = m.setdefault('pbrMetallicRoughness', {})
        base_tex = pbr.get('baseColorTexture', {}).get('index', base_tex)
        pbr.pop('metallicRoughnessTexture', None)
        pbr['metallicFactor'] = 0.0; pbr['roughnessFactor'] = 0.85
        for k in ('normalTexture', 'occlusionTexture', 'emissiveTexture'): m.pop(k, None)
    for me in j['meshes']:
        for p in me['primitives']: p['attributes'].pop('TANGENT', None)

    # 3. collect used accessors
    used = []
    def use(ai):
        if ai is not None and ai not in used: used.append(ai)
    for me in j['meshes']:
        for p in me['primitives']:
            for ai in p['attributes'].values(): use(ai)
            use(p.get('indices'))
    for s in j.get('skins', []): use(s.get('inverseBindMatrices'))
    for a in j['animations']:
        for s in a['samplers']: use(s['input']); use(s['output'])

    # 4. rebuild buffer
    out = bytearray(); new_bvs = []; bv_map = {}
    def add_bytes(data, extra=None):
        while len(out) % 4: out.append(0)
        v = {'buffer': 0, 'byteOffset': len(out), 'byteLength': len(data)}
        if extra: v.update(extra)
        out.extend(data); new_bvs.append(v); return len(new_bvs) - 1
    new_acc = []; acc_map = {}
    for ai in used:
        a = dict(j['accessors'][ai]); obv = a['bufferView']
        if obv not in bv_map:
            bv = j['bufferViews'][obv]; s = bv.get('byteOffset', 0)
            extra = {k: bv[k] for k in ('byteStride', 'target') if k in bv}
            bv_map[obv] = add_bytes(bytes(binb[s:s + bv['byteLength']]), extra)
        a['bufferView'] = bv_map[obv]; acc_map[ai] = len(new_acc); new_acc.append(a)

    # 5. texture -> JPEG
    img_i = j['textures'][base_tex]['source']; im = j['images'][img_i]
    bv = j['bufferViews'][im['bufferView']]; s = bv.get('byteOffset', 0)
    pic = Image.open(io.BytesIO(bytes(binb[s:s + bv['byteLength']]))).convert('RGB')
    print('texture', pic.size, '->', TEX_SIZE)
    pic = pic.resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS)
    buf = io.BytesIO(); pic.save(buf, 'JPEG', quality=86, optimize=True)
    img_bv = add_bytes(buf.getvalue())
    tex = dict(j['textures'][base_tex]); tex['source'] = 0
    j['images'] = [{'name': 'base', 'mimeType': 'image/jpeg', 'bufferView': img_bv}]
    j['textures'] = [tex]
    for m in j['materials']:
        m['pbrMetallicRoughness']['baseColorTexture'] = {'index': 0}

    # 6. remap accessor references
    for me in j['meshes']:
        for p in me['primitives']:
            p['attributes'] = {k: acc_map[v] for k, v in p['attributes'].items()}
            if 'indices' in p: p['indices'] = acc_map[p['indices']]
    for sk in j.get('skins', []):
        if 'inverseBindMatrices' in sk: sk['inverseBindMatrices'] = acc_map[sk['inverseBindMatrices']]
    for a in j['animations']:
        for s in a['samplers']: s['input'] = acc_map[s['input']]; s['output'] = acc_map[s['output']]
    j['accessors'] = new_acc; j['bufferViews'] = new_bvs
    while len(out) % 4: out.append(0)
    j['buffers'] = [{'byteLength': len(out)}]

    # 7. write GLB
    js = json.dumps(j, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(out)
    with open(dst, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, total))
        f.write(struct.pack('<I4s', len(js), b'JSON')); f.write(js)
        f.write(struct.pack('<I4s', len(out), b'BIN\0')); f.write(out)
    print('wrote', dst, round(total / 1e6, 2), 'MB; animations:', [a['name'] for a in j['animations']])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
