import os
import json
import math
import base64
import struct


DETAIL_BONE_KEYWORDS = (
    "finger", "thumb", "index", "middle", "ring", "pinky", "little",
    "eye", "lid", "brow", "lip", "mouth", "jaw", "tooth", "teeth", "tongue",
    "nose", "cheek", "ear", "face", "facial", "iris", "pupil", "lash",
    "hair", "bang", "ponytail", "braid", "strand", "ahoge",
    "skirt", "dress", "cloth", "cape", "coat", "tie", "ribbon", "frill", "sleeve",
    "breast", "boob", "bust", "pect", "nipple", "butt", "glute",
    "twist", "helper", "ik", "pole", "target", "ctrl", "control", "leaf", "nub",
    "指", "目", "眉", "口", "歯", "舌", "髪", "スカート", "胸", "リボン"
)


def is_detail_bone_name(name):
    low = (name or "").lower()
    for kw in DETAIL_BONE_KEYWORDS:
        if kw in low:
            return True
    return False


def _mat_identity():
    return [
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]


def _mat_mul(a, b):
    out = [0.0] * 16
    for col in range(4):
        c4 = col * 4
        b0, b1, b2, b3 = b[c4], b[c4 + 1], b[c4 + 2], b[c4 + 3]
        out[c4] = a[0] * b0 + a[4] * b1 + a[8] * b2 + a[12] * b3
        out[c4 + 1] = a[1] * b0 + a[5] * b1 + a[9] * b2 + a[13] * b3
        out[c4 + 2] = a[2] * b0 + a[6] * b1 + a[10] * b2 + a[14] * b3
        out[c4 + 3] = a[3] * b0 + a[7] * b1 + a[11] * b2 + a[15] * b3
    return out


def _euler_matrix(rx_deg, ry_deg, rz_deg):
    rx = math.radians(rx_deg)
    ry = math.radians(ry_deg)
    rz = math.radians(rz_deg)

    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    r00 = cy * cz
    r01 = -cy * sz
    r02 = sy

    r10 = sx * sy * cz + cx * sz
    r11 = -sx * sy * sz + cx * cz
    r12 = -sx * cy

    r20 = -cx * sy * cz + sx * sz
    r21 = cx * sy * sz + sx * cz
    r22 = cx * cy

    return [
        r00, r10, r20, 0.0,
        r01, r11, r21, 0.0,
        r02, r12, r22, 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]


def _axis_rot_matrix(ax_idx, deg):
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    if ax_idx == 0:
        return [
            1.0, 0.0, 0.0, 0.0,
            0.0,   c,   s, 0.0,
            0.0,  -s,   c, 0.0,
            0.0, 0.0, 0.0, 1.0,
        ]
    if ax_idx == 1:
        return [
              c, 0.0,  -s, 0.0,
            0.0, 1.0, 0.0, 0.0,
              s, 0.0,   c, 0.0,
            0.0, 0.0, 0.0, 1.0,
        ]
    return [
          c,   s, 0.0, 0.0,
         -s,   c, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]


def _matrix_to_euler_xyz(m):
    sy = max(-1.0, min(1.0, m[8]))
    ry = math.asin(sy)
    if abs(sy) < 0.999999:
        rx = math.atan2(-m[9], m[10])
        rz = math.atan2(-m[4], m[0])
    else:
        rz = 0.0
        if sy > 0.0:
            rx = math.atan2(m[1], m[5])
        else:
            rx = math.atan2(-m[1], m[5])
    return math.degrees(rx), math.degrees(ry), math.degrees(rz)


def _inv3x3_mul_vec(m, vx, vy, vz):
    c0x, c0y, c0z = m[0], m[1], m[2]
    c1x, c1y, c1z = m[4], m[5], m[6]
    c2x, c2y, c2z = m[8], m[9], m[10]

    x12 = c1y * c2z - c1z * c2y
    y12 = c1z * c2x - c1x * c2z
    z12 = c1x * c2y - c1y * c2x
    det = c0x * x12 + c0y * y12 + c0z * z12
    if abs(det) < 1e-12:
        return vx, vy, vz

    rx = (vx * x12 + vy * y12 + vz * z12) / det

    xv2 = vy * c2z - vz * c2y
    yv2 = vz * c2x - vx * c2z
    zv2 = vx * c2y - vy * c2x
    ry = (c0x * xv2 + c0y * yv2 + c0z * zv2) / det

    x1v = c1y * vz - c1z * vy
    y1v = c1z * vx - c1x * vz
    z1v = c1x * vy - c1y * vx
    rz = (c0x * x1v + c0y * y1v + c0z * z1v) / det

    return rx, ry, rz


def _node_local_matrix(node):
    if "matrix" in node and len(node["matrix"]) == 16:
        return [float(v) for v in node["matrix"]]

    tx, ty, tz = node.get("translation", [0.0, 0.0, 0.0])
    qx, qy, qz, qw = node.get("rotation", [0.0, 0.0, 0.0, 1.0])
    sx, sy, sz = node.get("scale", [1.0, 1.0, 1.0])

    ql = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw) or 1.0
    qx, qy, qz, qw = qx / ql, qy / ql, qz / ql, qw / ql

    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz

    r00 = 1.0 - 2.0 * (yy + zz)
    r01 = 2.0 * (xy - wz)
    r02 = 2.0 * (xz + wy)
    r10 = 2.0 * (xy + wz)
    r11 = 1.0 - 2.0 * (xx + zz)
    r12 = 2.0 * (yz - wx)
    r20 = 2.0 * (xz - wy)
    r21 = 2.0 * (yz + wx)
    r22 = 1.0 - 2.0 * (xx + yy)

    return [
        r00 * sx, r10 * sx, r20 * sx, 0.0,
        r01 * sy, r11 * sy, r21 * sy, 0.0,
        r02 * sz, r12 * sz, r22 * sz, 0.0,
        float(tx), float(ty), float(tz), 1.0,
    ]


def _transform_point(m, x, y, z):
    return (
        m[0] * x + m[4] * y + m[8] * z + m[12],
        m[1] * x + m[5] * y + m[9] * z + m[13],
        m[2] * x + m[6] * y + m[10] * z + m[14],
    )


def _transform_normal(m, nx, ny, nz):
    c00 = m[5] * m[10] - m[6] * m[9]
    c01 = m[6] * m[8] - m[4] * m[10]
    c02 = m[4] * m[9] - m[5] * m[8]
    c10 = m[2] * m[9] - m[1] * m[10]
    c11 = m[0] * m[10] - m[2] * m[8]
    c12 = m[1] * m[8] - m[0] * m[9]
    c20 = m[1] * m[6] - m[2] * m[5]
    c21 = m[2] * m[4] - m[0] * m[6]
    c22 = m[0] * m[5] - m[1] * m[4]

    tx = c00 * nx + c10 * ny + c20 * nz
    ty = c01 * nx + c11 * ny + c21 * nz
    tz = c02 * nx + c12 * ny + c22 * nz
    nl = math.hypot(tx, ty, tz)
    if nl < 1e-12 or not math.isfinite(nl):
        return (0.0, 1.0, 0.0)
    return (tx / nl, ty / nl, tz / nl)


def _norm_vec(x, y, z, fallback=(1.0, 0.0, 0.0)):
    l = math.hypot(x, y, z)
    if l < 1e-10 or not math.isfinite(l):
        return fallback
    return (x / l, y / l, z / l)


def _read_vec3_accessor(gltf, bin_chunk, acc_idx):
    accessors = gltf.get("accessors", [])
    buffer_views = gltf.get("bufferViews", [])
    if acc_idx is None or acc_idx < 0 or acc_idx >= len(accessors):
        return []
    acc = accessors[acc_idx]
    count = int(acc.get("count", 0) or 0)
    if count <= 0 or acc.get("componentType", 5126) != 5126:
        return []

    bv_idx = acc.get("bufferView")
    sparse = acc.get("sparse")
    pts = []

    if bv_idx is not None and 0 <= bv_idx < len(buffer_views):
        bv = buffer_views[bv_idx]
        base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = bv.get("byteStride", 0) or 12
        end_limit = len(bin_chunk) - 12
        for i in range(count):
            off = base + i * stride
            if off < 0 or off > end_limit:
                break
            x, y, z = struct.unpack_from("<fff", bin_chunk, off)
            if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
                x, y, z = 0.0, 0.0, 0.0
            pts.append((x, y, z))
    elif isinstance(sparse, dict):
        pts = [(0.0, 0.0, 0.0)] * count
    else:
        return []

    if isinstance(sparse, dict):
        sp_count = int(sparse.get("count", 0) or 0)
        sp_idx = sparse.get("indices") or {}
        sp_val = sparse.get("values") or {}
        i_bv_idx = sp_idx.get("bufferView")
        v_bv_idx = sp_val.get("bufferView")
        fmt_map = {5121: ("<B", 1), 5123: ("<H", 2), 5125: ("<I", 4)}
        idx_ct = sp_idx.get("componentType", 5123)
        if (
            sp_count > 0
            and idx_ct in fmt_map
            and i_bv_idx is not None
            and 0 <= i_bv_idx < len(buffer_views)
            and v_bv_idx is not None
            and 0 <= v_bv_idx < len(buffer_views)
        ):
            i_fmt, i_sz = fmt_map[idx_ct]
            i_bv = buffer_views[i_bv_idx]
            v_bv = buffer_views[v_bv_idx]
            i_base = i_bv.get("byteOffset", 0) + sp_idx.get("byteOffset", 0)
            v_base = v_bv.get("byteOffset", 0) + sp_val.get("byteOffset", 0)
            v_stride = v_bv.get("byteStride", 0) or 12
            i_limit = len(bin_chunk) - i_sz
            v_limit = len(bin_chunk) - 12
            n_pts = len(pts)
            for k in range(sp_count):
                i_off = i_base + k * i_sz
                v_off = v_base + k * v_stride
                if i_off < 0 or i_off > i_limit or v_off < 0 or v_off > v_limit:
                    break
                vi = struct.unpack_from(i_fmt, bin_chunk, i_off)[0]
                if 0 <= vi < n_pts:
                    x, y, z = struct.unpack_from("<fff", bin_chunk, v_off)
                    if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
                        x, y, z = 0.0, 0.0, 0.0
                    pts[vi] = (x, y, z)
    return pts


def _extract_morph_targets(gltf, bin_chunk, mesh, prim, vert_count):
    targets = prim.get("targets") or []
    if not targets:
        return [], []
    raw_names = (mesh.get("extras") or {}).get("targetNames") or []
    raw_weights = mesh.get("weights") or []
    out_targets = []
    out_defaults = []
    for ti, tgt in enumerate(targets):
        if ti < len(raw_names) and raw_names[ti]:
            t_name = str(raw_names[ti]).strip()
        else:
            t_name = f"Shape {ti + 1}"
        if not t_name:
            t_name = f"Shape {ti + 1}"

        pos_deltas = []
        if "POSITION" in tgt:
            p_list = _read_vec3_accessor(gltf, bin_chunk, tgt["POSITION"])
            for vi in range(min(len(p_list), vert_count)):
                dx, dy, dz = p_list[vi]
                if dx * dx + dy * dy + dz * dz > 1e-12:
                    pos_deltas.append((vi, dx, dy, dz))

        norm_deltas = []
        if "NORMAL" in tgt:
            n_list = _read_vec3_accessor(gltf, bin_chunk, tgt["NORMAL"])
            for vi in range(min(len(n_list), vert_count)):
                dx, dy, dz = n_list[vi]
                if dx * dx + dy * dy + dz * dz > 1e-12:
                    norm_deltas.append((vi, dx, dy, dz))

        def_w = 0.0
        if ti < len(raw_weights):
            try:
                dw = float(raw_weights[ti])
                if math.isfinite(dw):
                    def_w = max(0.0, min(1.0, dw))
            except (TypeError, ValueError):
                def_w = 0.0

        out_targets.append({
            "name": t_name,
            "pos_deltas": pos_deltas,
            "norm_deltas": norm_deltas,
        })
        out_defaults.append((t_name, def_w))
    return out_targets, out_defaults


def _read_vec2_accessor(gltf, bin_chunk, acc_idx):
    accessors = gltf.get("accessors", [])
    buffer_views = gltf.get("bufferViews", [])
    if acc_idx is None or acc_idx < 0 or acc_idx >= len(accessors):
        return []
    acc = accessors[acc_idx]
    bv_idx = acc.get("bufferView")
    if bv_idx is None or bv_idx < 0 or bv_idx >= len(buffer_views):
        return []
    bv = buffer_views[bv_idx]
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    comp = acc.get("componentType", 5126)
    count = acc.get("count", 0)

    if comp == 5126:
        fmt, item_sz, scale = "<ff", 8, 1.0
    elif comp == 5121:
        fmt, item_sz, scale = "<BB", 2, 1.0 / 255.0
    elif comp == 5123:
        fmt, item_sz, scale = "<HH", 4, 1.0 / 65535.0
    else:
        return []

    stride = bv.get("byteStride", 0) or item_sz
    end_limit = len(bin_chunk) - item_sz
    uvs = []
    for i in range(count):
        off = base + i * stride
        if off < 0 or off > end_limit:
            break
        u, v = struct.unpack_from(fmt, bin_chunk, off)
        u *= scale
        v *= scale
        if not (math.isfinite(u) and math.isfinite(v)):
            u, v = 0.0, 0.0
        uvs.append((u, v))
    return uvs


def _read_vec4_joints_accessor(gltf, bin_chunk, acc_idx):
    accessors = gltf.get("accessors", [])
    buffer_views = gltf.get("bufferViews", [])
    if acc_idx is None or acc_idx < 0 or acc_idx >= len(accessors):
        return []
    acc = accessors[acc_idx]
    bv_idx = acc.get("bufferView")
    if bv_idx is None or bv_idx < 0 or bv_idx >= len(buffer_views):
        return []
    bv = buffer_views[bv_idx]
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    comp = acc.get("componentType", 5121)
    count = acc.get("count", 0)

    if comp == 5121:
        fmt, item_sz = "<BBBB", 4
    elif comp == 5123:
        fmt, item_sz = "<HHHH", 8
    elif comp == 5125:
        fmt, item_sz = "<IIII", 16
    else:
        return []

    stride = bv.get("byteStride", 0) or item_sz
    end_limit = len(bin_chunk) - item_sz
    out = []
    for i in range(count):
        off = base + i * stride
        if off < 0 or off > end_limit:
            break
        out.append(struct.unpack_from(fmt, bin_chunk, off))
    return out


def _read_vec4_weights_accessor(gltf, bin_chunk, acc_idx):
    accessors = gltf.get("accessors", [])
    buffer_views = gltf.get("bufferViews", [])
    if acc_idx is None or acc_idx < 0 or acc_idx >= len(accessors):
        return []
    acc = accessors[acc_idx]
    bv_idx = acc.get("bufferView")
    if bv_idx is None or bv_idx < 0 or bv_idx >= len(buffer_views):
        return []
    bv = buffer_views[bv_idx]
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    comp = acc.get("componentType", 5126)
    count = acc.get("count", 0)

    if comp == 5126:
        fmt, item_sz, scale = "<ffff", 16, 1.0
    elif comp == 5121:
        fmt, item_sz, scale = "<BBBB", 4, 1.0 / 255.0
    elif comp == 5123:
        fmt, item_sz, scale = "<HHHH", 8, 1.0 / 65535.0
    else:
        return []

    stride = bv.get("byteStride", 0) or item_sz
    end_limit = len(bin_chunk) - item_sz
    out = []
    for i in range(count):
        off = base + i * stride
        if off < 0 or off > end_limit:
            break
        w0, w1, w2, w3 = struct.unpack_from(fmt, bin_chunk, off)
        w0 *= scale
        w1 *= scale
        w2 *= scale
        w3 *= scale
        s = w0 + w1 + w2 + w3
        if s > 1e-8 and math.isfinite(s):
            inv = 1.0 / s
            out.append((w0 * inv, w1 * inv, w2 * inv, w3 * inv))
        else:
            out.append((1.0, 0.0, 0.0, 0.0))
    return out


def _read_mat4_accessor(gltf, bin_chunk, acc_idx):
    accessors = gltf.get("accessors", [])
    buffer_views = gltf.get("bufferViews", [])
    if acc_idx is None or acc_idx < 0 or acc_idx >= len(accessors):
        return []
    acc = accessors[acc_idx]
    bv_idx = acc.get("bufferView")
    if bv_idx is None or bv_idx < 0 or bv_idx >= len(buffer_views):
        return []
    bv = buffer_views[bv_idx]
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 0) or 64
    count = acc.get("count", 0)
    end_limit = len(bin_chunk) - 64

    mats = []
    for i in range(count):
        off = base + i * stride
        if off < 0 or off > end_limit:
            break
        mats.append(list(struct.unpack_from("<16f", bin_chunk, off)))
    return mats


def _read_indices_accessor(gltf, bin_chunk, acc_idx):
    accessors = gltf.get("accessors", [])
    buffer_views = gltf.get("bufferViews", [])
    if acc_idx < 0 or acc_idx >= len(accessors):
        return []
    acc = accessors[acc_idx]
    bv_idx = acc.get("bufferView")
    if bv_idx is None or bv_idx < 0 or bv_idx >= len(buffer_views):
        return []
    bv = buffer_views[bv_idx]
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    comp = acc.get("componentType", 5123)
    count = acc.get("count", 0)

    if comp == 5121:
        fmt, item_sz = "<B", 1
    elif comp == 5123:
        fmt, item_sz = "<H", 2
    elif comp == 5125:
        fmt, item_sz = "<I", 4
    else:
        return []

    stride = bv.get("byteStride", 0) or item_sz
    end_limit = len(bin_chunk) - item_sz
    idxs = []
    for i in range(count):
        off = base + i * stride
        if off < 0 or off > end_limit:
            break
        idxs.append(struct.unpack_from(fmt, bin_chunk, off)[0])
    return idxs


def _extract_images(gltf, bin_chunk, filepath):
    images_out = {}
    buffer_views = gltf.get("bufferViews", [])
    base_dir = os.path.dirname(filepath)
    for idx, img_def in enumerate(gltf.get("images", [])):
        if "bufferView" in img_def:
            bv_idx = img_def["bufferView"]
            if 0 <= bv_idx < len(buffer_views):
                bv = buffer_views[bv_idx]
                off = bv.get("byteOffset", 0)
                length = bv.get("byteLength", 0)
                if 0 <= off and off + length <= len(bin_chunk):
                    images_out[idx] = bytes(bin_chunk[off:off + length])
        elif "uri" in img_def:
            uri = img_def["uri"]
            if uri.startswith("data:") and "," in uri:
                try:
                    images_out[idx] = base64.b64decode(uri.split(",", 1)[1])
                except Exception:
                    pass
            else:
                ext_path = os.path.join(base_dir, uri)
                if os.path.exists(ext_path):
                    try:
                        with open(ext_path, "rb") as f:
                            images_out[idx] = f.read()
                    except Exception:
                        pass
    return images_out


def _parse_materials(gltf):
    textures = gltf.get("textures", [])
    mat_info = {}
    for idx, mat in enumerate(gltf.get("materials", [])):
        pbr = mat.get("pbrMetallicRoughness", {})
        factor = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
        tex_ref = pbr.get("baseColorTexture")

        if tex_ref is None:
            sg = mat.get("extensions", {}).get("KHR_materials_pbrSpecularGlossiness", {})
            if sg:
                factor = sg.get("diffuseFactor", factor)
                tex_ref = sg.get("diffuseTexture")

        r = float(factor[0]) if len(factor) >= 3 else 1.0
        g = float(factor[1]) if len(factor) >= 3 else 1.0
        b = float(factor[2]) if len(factor) >= 3 else 1.0

        img_idx = None
        if isinstance(tex_ref, dict) and "index" in tex_ref:
            t_idx = tex_ref["index"]
            if 0 <= t_idx < len(textures):
                src_idx = textures[t_idx].get("source")
                if src_idx is not None:
                    img_idx = int(src_idx)

        mat_info[idx] = {
            "base_color": (r, g, b),
            "image_idx": img_idx,
        }
    return mat_info


def _compute_smooth_normals(pos_list, idx_list):
    n_verts = len(pos_list)
    nx_arr = [0.0] * n_verts
    ny_arr = [0.0] * n_verts
    nz_arr = [0.0] * n_verts

    for t in range(0, len(idx_list) - 2, 3):
        i0, i1, i2 = idx_list[t], idx_list[t + 1], idx_list[t + 2]
        if i0 >= n_verts or i1 >= n_verts or i2 >= n_verts:
            continue
        p0, p1, p2 = pos_list[i0], pos_list[i1], pos_list[i2]
        ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        fnx = uy * vz - uz * vy
        fny = uz * vx - ux * vz
        fnz = ux * vy - uy * vx
        nx_arr[i0] += fnx
        ny_arr[i0] += fny
        nz_arr[i0] += fnz
        nx_arr[i1] += fnx
        ny_arr[i1] += fny
        nz_arr[i1] += fnz
        nx_arr[i2] += fnx
        ny_arr[i2] += fny
        nz_arr[i2] += fnz

    out = []
    for i in range(n_verts):
        nl = math.hypot(nx_arr[i], ny_arr[i], nz_arr[i])
        if nl > 1e-12 and math.isfinite(nl):
            out.append((nx_arr[i] / nl, ny_arr[i] / nl, nz_arr[i] / nl))
        else:
            out.append((0.0, 1.0, 0.0))
    return out


class GlbModel:
    def __init__(
        self,
        name,
        prim_records=None,
        images=None,
        nodes_local_rest=None,
        nodes_parent=None,
        skins_data=None,
        joint_list=None,
        norm_params=None,
        morph_list=None,
        morph_defaults=None,
        error_msg=None,
    ):
        self.name = name
        self.prim_records = prim_records or []
        self.images = images or {}
        self.nodes_local_rest = nodes_local_rest or []
        self.nodes_parent = nodes_parent or []
        self.skins_data = skins_data or []
        self.joint_list = joint_list or []
        self.error_msg = error_msg

        self.is_rigged = len(self.joint_list) > 0
        self.joint_detail_map = {j_idx: is_detail_bone_name(j_name) for j_idx, j_name in self.joint_list}
        main_count = sum(1 for v in self.joint_detail_map.values() if not v)
        if main_count < 6:
            for j_idx in self.joint_detail_map:
                self.joint_detail_map[j_idx] = False

        self.joint_rot = {j_idx: [0.0, 0.0, 0.0] for j_idx, _ in self.joint_list}
        self.joint_pos_offset = {j_idx: [0.0, 0.0, 0.0] for j_idx, _ in self.joint_list}

        default_sel = None
        for j_idx, _ in self.joint_list:
            if not self.joint_detail_map.get(j_idx, False):
                default_sel = j_idx
                break
        if default_sel is None and self.is_rigged:
            default_sel = self.joint_list[0][0]
        self.selected_joint = default_sel

        cx, min_y, cz, s = norm_params or (0.0, 0.0, 0.0, 1.0)
        self.norm_cx = cx
        self.norm_min_y = min_y
        self.norm_cz = cz
        self.norm_scale = s
        self.norm_mat = [
            s, 0.0, 0.0, 0.0,
            0.0, s, 0.0, 0.0,
            0.0, 0.0, s, 0.0,
            -cx * s, -min_y * s, -cz * s, 1.0,
        ]

        self.pose_version = 1
        self._cached_batches = None
        self._cached_batches_ver = -1
        self._cached_joints = None
        self._cached_joints_ver = -1
        self._cached_world_mats = None
        self._cached_wm_ver = -1
        self.morph_list = list(morph_list) if morph_list else []
        m_defs = morph_defaults or {}
        self.morph_defaults = {nm: float(m_defs.get(nm, 0.0)) for nm in self.morph_list}
        self.morph_weights = {nm: self.morph_defaults[nm] for nm in self.morph_list}
        self.has_morphs = len(self.morph_list) > 0
        self._hidden_joint = None
        self._hidden_joint_set = set()
        self.joint_radius = 0.011

        if self.prim_records:
            self.compute_posed_batches()
            if self.is_rigged:
                jpos = self.get_joint_positions(include_detail=True)
                self._calibrate_joint_radius(jpos)

    @property
    def batches(self):
        return self.compute_posed_batches()

    def get_filtered_joint_list(self, include_detail=False):
        if include_detail:
            return list(self.joint_list)
        return [(j_idx, j_name) for j_idx, j_name in self.joint_list if not self.joint_detail_map.get(j_idx, False)]

    def _calibrate_joint_radius(self, jpos):
        main_pos = {jid: p for jid, _, p, is_det in jpos if not is_det}
        if len(main_pos) < 2:
            main_pos = {jid: p for jid, _, p, _ in jpos}
        if len(main_pos) < 2:
            self.joint_radius = 0.011
            return
        dists = []
        for jid, p in main_pos.items():
            pid = self.nodes_parent[jid] if 0 <= jid < len(self.nodes_parent) else -1
            while pid is not None and pid >= 0 and pid not in main_pos:
                pid = self.nodes_parent[pid] if pid < len(self.nodes_parent) else -1
            if pid in main_pos:
                pp = main_pos[pid]
                d = math.hypot(p[0] - pp[0], p[1] - pp[1], p[2] - pp[2])
                if d > 1e-4:
                    dists.append(d)
        if dists:
            dists.sort()
            med = dists[len(dists) // 2]
            self.joint_radius = max(0.007, min(0.014, med * 0.08))

    def set_hidden_joint(self, j_idx):
        target = int(j_idx) if j_idx is not None else None
        if target != getattr(self, "_hidden_joint", None):
            self._hidden_joint = target
            hset = set()
            if target is not None:
                hset.add(target)
                face_keys = (
                    "head", "cabeza", "skull", "craneo", "cráneo",
                    "eye", "ojo", "jaw", "mandib", "teeth", "diente",
                    "tongue", "lengua", "hair", "pelo", "cabello",
                    "ear", "oreja", "brow", "ceja", "lash", "pestan",
                    "lip", "labio", "nose", "nariz", "face", "cara",
                    "_end", ".end",
                )
                jname_map = {jid: jnm for jid, jnm in getattr(self, "joint_list", [])}
                n_nodes = len(self.nodes_parent)
                changed = True
                while changed:
                    changed = False
                    for nid in range(n_nodes):
                        if nid in hset:
                            continue
                        pid = self.nodes_parent[nid]
                        if pid in hset:
                            nm = str(jname_map.get(nid, "")).lower()
                            if any(k in nm for k in face_keys):
                                hset.add(nid)
                                changed = True
            self._hidden_joint_set = hset
            self._cached_batches = None
            self._cached_batches_ver = -1
            self.pose_version += 1

    def mark_pose_dirty(self):
        self.pose_version += 1

    def reset_bone(self, j_idx):
        if j_idx in self.joint_rot:
            self.joint_rot[j_idx] = [0.0, 0.0, 0.0]
        if j_idx in self.joint_pos_offset:
            self.joint_pos_offset[j_idx] = [0.0, 0.0, 0.0]
        self.mark_pose_dirty()

    def reset_pose(self):
        for j_idx in self.joint_rot:
            self.joint_rot[j_idx] = [0.0, 0.0, 0.0]
        for j_idx in self.joint_pos_offset:
            self.joint_pos_offset[j_idx] = [0.0, 0.0, 0.0]
        self.mark_pose_dirty()

    def pose_to_dict(self):
        by_name = {}
        by_idx = {}
        pos_by_name = {}
        pos_by_idx = {}
        for j_idx, j_name in self.joint_list:
            rot = [float(v) for v in self.joint_rot.get(j_idx, [0.0, 0.0, 0.0])]
            pos = [float(v) for v in self.joint_pos_offset.get(j_idx, [0.0, 0.0, 0.0])]
            by_name[j_name] = rot
            by_idx[str(j_idx)] = rot
            pos_by_name[j_name] = pos
            pos_by_idx[str(j_idx)] = pos
        return {
            "glb_joint_rot_by_name": by_name,
            "glb_joint_rot_by_idx": by_idx,
            "glb_joint_pos_by_name": pos_by_name,
            "glb_joint_pos_by_idx": pos_by_idx,
        }

    def pose_from_dict(self, data):
        by_name = data.get("glb_joint_rot_by_name", {})
        by_idx = data.get("glb_joint_rot_by_idx", {})
        pos_by_name = data.get("glb_joint_pos_by_name", {})
        pos_by_idx = data.get("glb_joint_pos_by_idx", {})
        for j_idx, j_name in self.joint_list:
            if j_name in by_name and len(by_name[j_name]) == 3:
                self.joint_rot[j_idx] = [float(v) for v in by_name[j_name]]
            elif str(j_idx) in by_idx and len(by_idx[str(j_idx)]) == 3:
                self.joint_rot[j_idx] = [float(v) for v in by_idx[str(j_idx)]]

            if j_name in pos_by_name and len(pos_by_name[j_name]) == 3:
                self.joint_pos_offset[j_idx] = [float(v) for v in pos_by_name[j_name]]
            elif str(j_idx) in pos_by_idx and len(pos_by_idx[str(j_idx)]) == 3:
                self.joint_pos_offset[j_idx] = [float(v) for v in pos_by_idx[str(j_idx)]]
        self.mark_pose_dirty()

    def morphs_to_dict(self):
        return {nm: float(self.morph_weights.get(nm, 0.0)) for nm in self.morph_list}

    def morphs_from_dict(self, data):
        if not isinstance(data, dict):
            return
        changed = False
        for nm in self.morph_list:
            if nm in data:
                try:
                    val = float(data[nm])
                    if math.isfinite(val):
                        self.morph_weights[nm] = max(0.0, min(1.0, val))
                        changed = True
                except (TypeError, ValueError):
                    pass
        if changed:
            self.mark_pose_dirty()

    def set_morph_weight(self, name, value):
        if name not in self.morph_weights:
            return
        try:
            v = float(value)
        except (TypeError, ValueError):
            return
        if not math.isfinite(v):
            return
        v = max(0.0, min(1.0, v))
        if abs(self.morph_weights[name] - v) > 1e-6:
            self.morph_weights[name] = v
            self.mark_pose_dirty()

    def reset_morphs(self):
        for nm in self.morph_list:
            self.morph_weights[nm] = float(self.morph_defaults.get(nm, 0.0))
        self.mark_pose_dirty()

    def _evaluate_world_matrices(self):
        if self._cached_world_mats is not None and self._cached_wm_ver == self.pose_version:
            return self._cached_world_mats

        n_nodes = len(self.nodes_local_rest)
        world_mats = [None] * n_nodes
        inv_scale = (1.0 / self.norm_scale) if self.norm_scale > 1e-8 else 1.0

        def get_world(idx):
            if world_mats[idx] is not None:
                return world_mats[idx]
            loc = self.nodes_local_rest[idx]
            poff = self.joint_pos_offset.get(idx)
            if poff and (poff[0] != 0.0 or poff[1] != 0.0 or poff[2] != 0.0):
                loc = list(loc)
                loc[12] += poff[0] * inv_scale
                loc[13] += poff[1] * inv_scale
                loc[14] += poff[2] * inv_scale
            rot = self.joint_rot.get(idx)
            if rot and (rot[0] != 0.0 or rot[1] != 0.0 or rot[2] != 0.0):
                loc = _mat_mul(loc, _euler_matrix(rot[0], rot[1], rot[2]))
            pid = self.nodes_parent[idx]
            if pid is not None and pid >= 0:
                wm = _mat_mul(get_world(pid), loc)
            else:
                wm = loc
            world_mats[idx] = wm
            return wm

        for i in range(n_nodes):
            get_world(i)

        self._cached_world_mats = world_mats
        self._cached_wm_ver = self.pose_version
        return world_mats

    def get_joint_norm_basis(self, j_idx):
        world_mats = self._evaluate_world_matrices()
        if not (0 <= j_idx < len(world_mats)):
            return (0.0, 0.0, 0.0), ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))

        wm = world_mats[j_idx]
        pos = _transform_point(self.norm_mat, wm[12], wm[13], wm[14])
        rot_axes = (
            _norm_vec(wm[0], wm[1], wm[2], (1.0, 0.0, 0.0)),
            _norm_vec(wm[4], wm[5], wm[6], (0.0, 1.0, 0.0)),
            _norm_vec(wm[8], wm[9], wm[10], (0.0, 0.0, 1.0)),
        )

        move_axes = rot_axes
        return pos, rot_axes, move_axes

    def rotate_joint_local(self, j_idx, ax_idx, delta_deg):
        if j_idx not in self.joint_rot:
            return
        cur = self.joint_rot[j_idx]
        r_cur = _euler_matrix(cur[0], cur[1], cur[2])
        r_new = _mat_mul(r_cur, _axis_rot_matrix(ax_idx, delta_deg))
        rx, ry, rz = _matrix_to_euler_xyz(r_new)
        cur[0], cur[1], cur[2] = rx, ry, rz
        self.mark_pose_dirty()

    def translate_joint_along_local_axis(self, j_idx, ax_idx, dist_norm):
        if j_idx not in self.joint_pos_offset:
            return
        world_mats = self._evaluate_world_matrices()
        if not (0 <= j_idx < len(world_mats)):
            return
        wm = world_mats[j_idx]
        axes = (
            _norm_vec(wm[0], wm[1], wm[2], (1.0, 0.0, 0.0)),
            _norm_vec(wm[4], wm[5], wm[6], (0.0, 1.0, 0.0)),
            _norm_vec(wm[8], wm[9], wm[10], (0.0, 0.0, 1.0)),
        )
        ax = axes[ax_idx]
        vx, vy, vz = ax[0] * dist_norm, ax[1] * dist_norm, ax[2] * dist_norm
        pid = self.nodes_parent[j_idx] if 0 <= j_idx < len(self.nodes_parent) else -1
        if pid is not None and 0 <= pid < len(world_mats):
            dx, dy, dz = _inv3x3_mul_vec(world_mats[pid], vx, vy, vz)
        else:
            dx, dy, dz = vx, vy, vz
        poff = self.joint_pos_offset[j_idx]
        poff[0] = max(-2.0, min(2.0, poff[0] + dx))
        poff[1] = max(-2.0, min(2.0, poff[1] + dy))
        poff[2] = max(-2.0, min(2.0, poff[2] + dz))
        self.mark_pose_dirty()

    def get_joint_positions(self, include_detail=False):
        if not self.is_rigged:
            return []
        if self._cached_joints is None or self._cached_joints_ver != self.pose_version:
            world_mats = self._evaluate_world_matrices()
            all_out = []
            for j_idx, j_name in self.joint_list:
                if 0 <= j_idx < len(world_mats):
                    wm = world_mats[j_idx]
                    nx, ny, nz = _transform_point(self.norm_mat, wm[12], wm[13], wm[14])
                    is_det = self.joint_detail_map.get(j_idx, False)
                    all_out.append((j_idx, j_name, (nx, ny, nz), is_det))
            self._cached_joints = all_out
            self._cached_joints_ver = self.pose_version

        if include_detail:
            return self._cached_joints
        return [item for item in self._cached_joints if not item[3]]

    def get_bone_segments(self, include_detail=False):
        joints = self.get_joint_positions(include_detail=include_detail)
        pos_map = {j_idx: (pos, is_det) for j_idx, _, pos, is_det in joints}
        segs = []
        for j_idx, (c_pos, is_det) in pos_map.items():
            pid = self.nodes_parent[j_idx] if 0 <= j_idx < len(self.nodes_parent) else -1
            while pid is not None and pid >= 0 and pid not in pos_map:
                pid = self.nodes_parent[pid] if pid < len(self.nodes_parent) else -1
            if pid in pos_map:
                p_pos, _ = pos_map[pid]
                segs.append((p_pos, c_pos, pid, j_idx, is_det))
        return segs

    def compute_posed_batches(self):
        if self._cached_batches is not None and self._cached_batches_ver == self.pose_version:
            return self._cached_batches

        world_mats = self._evaluate_world_matrices()

        skin_palette = {}
        for s_idx, (joint_nodes, ibms) in enumerate(self.skins_data):
            palette = []
            for k, j_node in enumerate(joint_nodes):
                wm = world_mats[j_node] if 0 <= j_node < len(world_mats) else _mat_identity()
                ibm = ibms[k] if k < len(ibms) else _mat_identity()
                palette.append(_mat_mul(self.norm_mat, _mat_mul(wm, ibm)))
            skin_palette[s_idx] = palette

        batches_out = []
        for rec in self.prim_records:
            pos_list = rec["positions"]
            norm_list = rec["normals"]
            uv_list = rec["uvs"]
            indices = rec["indices"]
            base_color = rec["base_color"]
            image_idx = rec["image_idx"]
            skin_idx = rec["skin_idx"]
            node_idx = rec["node_idx"]
            influences = rec["influences"]

            n_verts = len(pos_list)
            m_targets = rec.get("morph_targets")
            if m_targets and self.morph_weights:
                active_mt = []
                for mt in m_targets:
                    mw = float(self.morph_weights.get(mt["name"], 0.0))
                    if abs(mw) > 1e-6:
                        active_mt.append((mt, mw))
                if active_mt:
                    pos_cur = list(pos_list)
                    norm_cur = list(norm_list)
                    for mt, mw in active_mt:
                        for vi, dx, dy, dz in mt["pos_deltas"]:
                            px, py, pz = pos_cur[vi]
                            pos_cur[vi] = (px + mw * dx, py + mw * dy, pz + mw * dz)
                        for vi, dx, dy, dz in mt["norm_deltas"]:
                            nx, ny, nz = norm_cur[vi]
                            norm_cur[vi] = (nx + mw * dx, ny + mw * dy, nz + mw * dz)
                    pos_list = pos_cur
                    norm_list = norm_cur
            verts_flat = [0.0] * (n_verts * 8)

            if skin_idx is not None and skin_idx in skin_palette and influences is not None:
                pal = skin_palette[skin_idx]
                n_pal = len(pal)
                for v in range(n_verts):
                    px, py, pz = pos_list[v]
                    nx, ny, nz = norm_list[v]
                    u, tv = uv_list[v]
                    inf = influences[v]

                    if len(inf) == 1:
                        j0, _ = inf[0]
                        m = pal[j0] if 0 <= j0 < n_pal else self.norm_mat
                        sx = m[0] * px + m[4] * py + m[8] * pz + m[12]
                        sy = m[1] * px + m[5] * py + m[9] * pz + m[13]
                        sz = m[2] * px + m[6] * py + m[10] * pz + m[14]
                        snx = m[0] * nx + m[4] * ny + m[8] * nz
                        sny = m[1] * nx + m[5] * ny + m[9] * nz
                        snz = m[2] * nx + m[6] * ny + m[10] * nz
                    else:
                        sx = sy = sz = 0.0
                        snx = sny = snz = 0.0
                        for j_k, w in inf:
                            m = pal[j_k] if 0 <= j_k < n_pal else self.norm_mat
                            sx += w * (m[0] * px + m[4] * py + m[8] * pz + m[12])
                            sy += w * (m[1] * px + m[5] * py + m[9] * pz + m[13])
                            sz += w * (m[2] * px + m[6] * py + m[10] * pz + m[14])
                            snx += w * (m[0] * nx + m[4] * ny + m[8] * nz)
                            sny += w * (m[1] * nx + m[5] * ny + m[9] * nz)
                            snz += w * (m[2] * nx + m[6] * ny + m[10] * nz)

                    nl = math.hypot(snx, sny, snz)
                    if nl > 1e-12:
                        inv_n = 1.0 / nl
                        snx *= inv_n
                        sny *= inv_n
                        snz *= inv_n
                    else:
                        snx, sny, snz = 0.0, 1.0, 0.0

                    base = v * 8
                    verts_flat[base] = sx
                    verts_flat[base + 1] = sy
                    verts_flat[base + 2] = sz
                    verts_flat[base + 3] = snx
                    verts_flat[base + 4] = sny
                    verts_flat[base + 5] = snz
                    verts_flat[base + 6] = u
                    verts_flat[base + 7] = tv
            else:
                wm = world_mats[node_idx] if 0 <= node_idx < len(world_mats) else _mat_identity()
                m = _mat_mul(self.norm_mat, wm)
                for v in range(n_verts):
                    px, py, pz = pos_list[v]
                    nx, ny, nz = norm_list[v]
                    u, tv = uv_list[v]
                    sx, sy, sz = _transform_point(m, px, py, pz)
                    snx, sny, snz = _transform_normal(m, nx, ny, nz)
                    base = v * 8
                    verts_flat[base] = sx
                    verts_flat[base + 1] = sy
                    verts_flat[base + 2] = sz
                    verts_flat[base + 3] = snx
                    verts_flat[base + 4] = sny
                    verts_flat[base + 5] = snz
                    verts_flat[base + 6] = u
                    verts_flat[base + 7] = tv

            batch_indices = indices
            hset = getattr(self, "_hidden_joint_set", None)
            if (
                hset
                and skin_idx is not None
                and influences is not None
                and 0 <= skin_idx < len(self.skins_data)
            ):
                skin_nodes = self.skins_data[skin_idx][0]
                n_sn = len(skin_nodes)
                n_inf = len(influences)
                kept = []
                for t in range(0, len(indices) - 2, 3):
                    i0, i1, i2 = indices[t], indices[t + 1], indices[t + 2]
                    hide_tri = False
                    for vi in (i0, i1, i2):
                        if 0 <= vi < n_inf:
                            inf_v = influences[vi]
                            dom_w = 0.0
                            dom_jn = -1
                            for j_k, w in inf_v:
                                if w > dom_w:
                                    dom_w = w
                                    dom_jn = skin_nodes[j_k] if 0 <= j_k < n_sn else -1
                            if dom_jn in hset and dom_w >= 0.45:
                                hide_tri = True
                                break
                    if not hide_tri:
                        kept.append(i0)
                        kept.append(i1)
                        kept.append(i2)
                batch_indices = kept

            batches_out.append({
                "vertices": verts_flat,
                "indices": batch_indices,
                "base_color": base_color,
                "image_idx": image_idx,
            })

        self._cached_batches = batches_out
        self._cached_batches_ver = self.pose_version
        return batches_out


def load_glb_model(filepath):
    name = os.path.basename(filepath)
    with open(filepath, "rb") as f:
        raw = f.read()

    if len(raw) < 20 or raw[:4] != b"glTF":
        return GlbModel(name, error_msg="Archivo GLB inválido o corrupto.")

    offset = 12
    gltf = None
    bin_chunk = b""

    while offset + 8 <= len(raw):
        chunk_len, chunk_type = struct.unpack_from("<II", raw, offset)
        offset += 8
        chunk_data = raw[offset:offset + chunk_len]
        offset += chunk_len
        if chunk_type == 0x4E4F534A:
            gltf = json.loads(chunk_data.decode("utf-8"))
        elif chunk_type == 0x004E4942:
            bin_chunk = chunk_data

    if not gltf:
        return GlbModel(name, error_msg="No se encontró bloque JSON en el archivo GLB.")

    used_exts = gltf.get("extensionsRequired", []) + gltf.get("extensionsUsed", [])
    if "KHR_draco_mesh_compression" in used_exts or "EXT_meshopt_compression" in used_exts:
        return GlbModel(
            name,
            error_msg="Este modelo usa compresión Draco/Meshopt. Ábrelo en Blender y expórtalo como .glb sin compresión Draco."
        )

    images_map = _extract_images(gltf, bin_chunk, filepath)
    materials_map = _parse_materials(gltf)

    meshes = gltf.get("meshes", [])
    nodes = gltf.get("nodes", [])
    scenes = gltf.get("scenes", [])
    skins = gltf.get("skins", [])

    n_nodes = len(nodes)
    nodes_local_rest = [_node_local_matrix(n) for n in nodes]
    nodes_parent = [-1] * n_nodes
    for p_idx, node in enumerate(nodes):
        for c_idx in node.get("children", []):
            if 0 <= c_idx < n_nodes:
                nodes_parent[c_idx] = p_idx

    skins_data = []
    joint_node_set = set()
    for skin in skins:
        j_nodes = [int(j) for j in skin.get("joints", []) if 0 <= int(j) < n_nodes]
        ibms = _read_mat4_accessor(gltf, bin_chunk, skin.get("inverseBindMatrices"))
        while len(ibms) < len(j_nodes):
            ibms.append(_mat_identity())
        skins_data.append((j_nodes, ibms))
        for jn in j_nodes:
            joint_node_set.add(jn)

    joint_list = []
    if joint_node_set:
        ordered_joints = []
        visited_j = set()

        def collect_joints(idx):
            if idx in visited_j or idx < 0 or idx >= n_nodes:
                return
            visited_j.add(idx)
            if idx in joint_node_set:
                ordered_joints.append(idx)
            for c_idx in nodes[idx].get("children", []):
                collect_joints(c_idx)

        for i in range(n_nodes):
            if nodes_parent[i] == -1:
                collect_joints(i)
        for jn in sorted(joint_node_set):
            if jn not in visited_j:
                ordered_joints.append(jn)

        non_end = [
            jn for jn in ordered_joints
            if not nodes[jn].get("name", "").lower().endswith(("_end", ".end", "end_site"))
        ]
        final_joints = non_end if len(non_end) >= 2 else ordered_joints
        for jn in final_joints:
            jname = nodes[jn].get("name") or f"Hueso #{jn}"
            joint_list.append((jn, jname))

    decoded_meshes = {}
    for m_idx, mesh in enumerate(meshes):
        prims_out = []
        for prim in mesh.get("primitives", []):
            mode = prim.get("mode", 4)
            if mode != 4:
                continue
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                continue
            pos_list = _read_vec3_accessor(gltf, bin_chunk, attrs["POSITION"])
            if not pos_list:
                continue
            if "indices" in prim:
                idx_list = _read_indices_accessor(gltf, bin_chunk, prim["indices"])
            else:
                idx_list = list(range(len(pos_list)))
            if len(idx_list) < 3:
                continue

            norm_list = _read_vec3_accessor(gltf, bin_chunk, attrs.get("NORMAL"))
            if len(norm_list) != len(pos_list):
                norm_list = _compute_smooth_normals(pos_list, idx_list)

            uv_list = _read_vec2_accessor(gltf, bin_chunk, attrs.get("TEXCOORD_0"))
            if len(uv_list) != len(pos_list):
                uv_list = [(0.0, 0.0)] * len(pos_list)

            j0_list = _read_vec4_joints_accessor(gltf, bin_chunk, attrs.get("JOINTS_0"))
            w0_list = _read_vec4_weights_accessor(gltf, bin_chunk, attrs.get("WEIGHTS_0"))
            influences = None
            if len(j0_list) == len(pos_list) and len(w0_list) == len(pos_list):
                influences = []
                for v in range(len(pos_list)):
                    js = j0_list[v]
                    ws = w0_list[v]
                    pairs = [(js[k], ws[k]) for k in range(4) if ws[k] > 1e-5]
                    if not pairs:
                        pairs = [(js[0], 1.0)]
                    influences.append(pairs)

            morph_targets, morph_defaults = _extract_morph_targets(
                gltf, bin_chunk, mesh, prim, len(pos_list)
            )
            mat_idx = prim.get("material", -1)
            prims_out.append({
                "positions": pos_list,
                "normals": norm_list,
                "uvs": uv_list,
                "indices": idx_list,
                "influences": influences,
                "morph_targets": morph_targets,
                "morph_defaults": morph_defaults,
                "mat_idx": mat_idx,
            })
        decoded_meshes[m_idx] = prims_out

    mesh_instances = []
    visited_nodes = set()

    def traverse(node_idx):
        if node_idx < 0 or node_idx >= n_nodes or node_idx in visited_nodes:
            return
        visited_nodes.add(node_idx)
        node = nodes[node_idx]
        if "mesh" in node:
            s_idx = node.get("skin")
            if s_idx is not None and not (0 <= s_idx < len(skins_data)):
                s_idx = None
            mesh_instances.append((node["mesh"], node_idx, s_idx))
        for child_idx in node.get("children", []):
            traverse(child_idx)

    if scenes:
        default_scene = gltf.get("scene", 0)
        scene_obj = scenes[default_scene] if 0 <= default_scene < len(scenes) else scenes[0]
        for root_idx in scene_obj.get("nodes", []):
            traverse(root_idx)
    elif nodes:
        for i in range(n_nodes):
            if nodes_parent[i] == -1:
                traverse(i)
    else:
        for m_idx in range(len(meshes)):
            mesh_instances.append((m_idx, -1, None))

    prim_records = []
    morph_list = []
    morph_defaults = {}
    total_tris = 0

    for m_idx, node_idx, skin_idx in mesh_instances:
        for prim in decoded_meshes.get(m_idx, []):
            minfo = materials_map.get(prim["mat_idx"], {"base_color": (0.82, 0.85, 0.90), "image_idx": None})
            img_idx = minfo["image_idx"]
            if img_idx is not None and img_idx not in images_map:
                img_idx = None

            for m_name, m_def in prim.get("morph_defaults", []):
                if m_name not in morph_defaults:
                    morph_list.append(m_name)
                    morph_defaults[m_name] = m_def

            use_skin = skin_idx if (skin_idx is not None and prim["influences"] is not None) else None
            prim_records.append({
                "positions": prim["positions"],
                "normals": prim["normals"],
                "uvs": prim["uvs"],
                "indices": prim["indices"],
                "influences": prim["influences"] if use_skin is not None else None,
                "morph_targets": prim.get("morph_targets"),
                "skin_idx": use_skin,
                "node_idx": node_idx,
                "base_color": minfo["base_color"],
                "image_idx": img_idx,
            })
            total_tris += len(prim["indices"]) // 3

    if total_tris == 0 or not prim_records:
        return GlbModel(name, error_msg="No se encontraron triángulos válidos en el archivo GLB.")

    temp_model = GlbModel(
        name,
        prim_records=prim_records,
        images=images_map,
        nodes_local_rest=nodes_local_rest,
        nodes_parent=nodes_parent,
        skins_data=skins_data,
        joint_list=joint_list,
        norm_params=(0.0, 0.0, 0.0, 1.0),
        morph_list=morph_list,
        morph_defaults=morph_defaults,
    )

    xs, ys, zs = [], [], []
    for b in temp_model.batches:
        vf = b["vertices"]
        for i in range(0, len(vf), 8):
            xs.append(vf[i])
            ys.append(vf[i + 1])
            zs.append(vf[i + 2])

    if not xs:
        return GlbModel(name, error_msg="No se pudieron evaluar vértices válidos en el modelo GLB.")

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)

    cx = (min_x + max_x) * 0.5
    cz = (min_z + max_z) * 0.5
    span = max(max_x - min_x, max_y - min_y, max_z - min_z, 0.0001)
    is_rigged = len(joint_list) > 0
    target_span = 2.4 if is_rigged else (4.6 if total_tris > 8000 else 2.4)
    s = target_span / span

    return GlbModel(
        name,
        prim_records=prim_records,
        images=images_map,
        nodes_local_rest=nodes_local_rest,
        nodes_parent=nodes_parent,
        skins_data=skins_data,
        joint_list=joint_list,
        norm_params=(cx, min_y, cz, s),
        morph_list=morph_list,
        morph_defaults=morph_defaults,
    )
