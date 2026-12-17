import math
from PyQt5.QtGui import QMatrix4x4, QVector3D

JOINTS_ORDER = [
    ("pelvis", "Pelvis / Cadera", None),
    ("spine", "Abdomen / Cintura", "pelvis"),
    ("chest", "Pecho / Tórax", "spine"),
    ("neck", "Cuello (Base)", "chest"),
    ("head", "Cabeza (Cráneo)", "neck"),
    ("shoulder_l", "Hombro Izq.", "chest"),
    ("elbow_l", "Codo Izq.", "shoulder_l"),
    ("wrist_l", "Muñeca Izq.", "elbow_l"),
    ("shoulder_r", "Hombro Der.", "chest"),
    ("elbow_r", "Codo Der.", "shoulder_r"),
    ("wrist_r", "Muñeca Der.", "elbow_r"),
    ("hip_l", "Muslo Izq.", "pelvis"),
    ("knee_l", "Rodilla Izq.", "hip_l"),
    ("ankle_l", "Tobillo Izq.", "knee_l"),
    ("hip_r", "Muslo Der.", "pelvis"),
    ("knee_r", "Rodilla Der.", "hip_r"),
    ("ankle_r", "Tobillo Der.", "knee_r"),
]


def _v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _v_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _v_norm(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if l < 1e-8:
        return (0.0, 1.0, 0.0)
    return (v[0] / l, v[1] / l, v[2] / l)


def build_loft_mesh(rings, n_seg=18, cap_bottom=True, cap_top=True):
    """
    Genera una malla cerrada low-poly suavizada verificando que todas las
    normales y triángulos apunten estrictamente hacia el exterior.
    """
    n_rings = len(rings)
    if n_rings < 2:
        return []

    if rings[-1][0] < rings[0][0]:
        rings = list(reversed(rings))

    angles = [(2.0 * math.pi * i) / float(n_seg) for i in range(n_seg)]
    cos_a = [math.cos(a) for a in angles]
    sin_a = [math.sin(a) for a in angles]

    grid = []
    centers = []
    for r_spec in rings:
        y, rx, rz, cx, cz = r_spec[0], r_spec[1], r_spec[2], r_spec[3], r_spec[4]
        prof = r_spec[5] if len(r_spec) > 5 else None
        centers.append((cx, y, cz))
        row = []
        for i in range(n_seg):
            ca = cos_a[i]
            sa = sin_a[i]
            lx = rx * ca
            ly = y
            lz = rz * sa

            if prof is not None:
                if sa > 0.0 and "front_z" in prof:
                    lz += prof["front_z"] * (sa ** 1.3)
                if sa < 0.0 and "back_z" in prof:
                    lz -= prof["back_z"] * ((-sa) ** 1.3)
                if sa < 0.0 and "glute" in prof:
                    lobe = math.sin(abs(ca) * math.pi) ** 1.15
                    lz -= prof["glute"] * ((-sa) ** 1.2) * (0.55 + 0.45 * lobe)
                if sa > 0.0 and "jaw_taper" in prof:
                    taper = prof["jaw_taper"] * (sa ** 1.1)
                    lx *= max(0.40, 1.0 - taper)
                if "brow" in prof and sa > 0.35:
                    center_line = math.exp(-((ca * 3.4) ** 2))
                    lz += prof["brow"] * (0.35 + 0.65 * center_line)
                if "nose" in prof and sa > 0.55:
                    nose_ridge = math.exp(-((ca * 5.2) ** 2))
                    lz += prof["nose"] * nose_ridge * (sa ** 2)
                if "lips" in prof and sa > 0.50:
                    lip_w = math.exp(-((ca * 3.6) ** 2))
                    lz += prof["lips"] * lip_w * (sa ** 2)
                if "sq" in prof and prof["sq"] > 0.0:
                    s_amt = prof["sq"]
                    boost = 1.0 + s_amt * (ca * ca) * (sa * sa) * 2.0
                    lx *= boost
                    lz *= boost
                # Busto femenino integrado continuamente en la malla del tórax
                if sa > 0.0 and "bust_w" in prof and prof.get("bust_amt", 0.0) > 0.0:
                    b_w = prof["bust_w"]
                    b_amt = prof["bust_amt"]
                    lobe_l = math.exp(-(((ca - 0.42) / 0.36) ** 2))
                    lobe_r = math.exp(-(((ca + 0.42) / 0.36) ** 2))
                    front_mask = sa ** 1.35
                    lz += b_amt * b_w * (lobe_l + lobe_r) * front_mask
                    ly -= 0.012 * b_amt * b_w * (lobe_l + lobe_r) * sa
                # Pectoral masculino integrado
                if sa > 0.0 and "pec_w" in prof and prof.get("pec_amt", 0.0) > 0.0:
                    p_w = prof["pec_w"]
                    p_amt = prof["pec_amt"]
                    pec_shelf = math.exp(-(((abs(ca) - 0.46) / 0.42) ** 2))
                    lz += p_amt * p_w * pec_shelf * (sa ** 1.3)

            row.append((cx + lx, ly, cz + lz))
        grid.append(row)

    v_norms = [[(0.0, 0.0, 0.0) for _ in range(n_seg)] for _ in range(n_rings)]
    quads = []

    for r in range(n_rings - 1):
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            p00 = grid[r][i]
            p01 = grid[r][inext]
            p10 = grid[r + 1][i]
            p11 = grid[r + 1][inext]

            fn1 = _v_cross(_v_sub(p10, p00), _v_sub(p11, p00))
            fn2 = _v_cross(_v_sub(p11, p00), _v_sub(p01, p00))

            for rr, ii, fn in (
                (r, i, fn1), (r + 1, i, fn1), (r + 1, inext, fn1),
                (r, i, fn2), (r + 1, inext, fn2), (r, inext, fn2),
            ):
                ox, oy, oz = v_norms[rr][ii]
                v_norms[rr][ii] = (ox + fn[0], oy + fn[1], oz + fn[2])

            quads.append((r, i, inext))

    for r in range(n_rings):
        c = centers[r]
        for i in range(n_seg):
            n = _v_norm(v_norms[r][i])
            out_dir = _v_sub(grid[r][i], c)
            if _v_dot(n, out_dir) < 0.0:
                n = (-n[0], -n[1], -n[2])
            v_norms[r][i] = n

    out = []
    for r, i, inext in quads:
        p00, n00 = grid[r][i], v_norms[r][i]
        p01, n01 = grid[r][inext], v_norms[r][inext]
        p10, n10 = grid[r + 1][i], v_norms[r + 1][i]
        p11, n11 = grid[r + 1][inext], v_norms[r + 1][inext]

        tri_n = _v_cross(_v_sub(p10, p00), _v_sub(p11, p00))
        if _v_dot(tri_n, n00) >= 0.0:
            tris = (
                (p00, n00), (p10, n10), (p11, n11),
                (p00, n00), (p11, n11), (p01, n01),
            )
        else:
            tris = (
                (p00, n00), (p11, n11), (p10, n10),
                (p00, n00), (p01, n01), (p11, n11),
            )
        for p, n in tris:
            out.extend([p[0], p[1], p[2], n[0], n[1], n[2]])

    if cap_bottom:
        r0 = grid[0]
        c_bot = (
            sum(p[0] for p in r0) / float(n_seg),
            sum(p[1] for p in r0) / float(n_seg),
            sum(p[2] for p in r0) / float(n_seg),
        )
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            p0, p1 = r0[i], r0[inext]
            fn = _v_norm(_v_cross(_v_sub(p0, c_bot), _v_sub(p1, c_bot)))
            if fn[1] > 0.0:
                fn = (-fn[0], -fn[1], -fn[2])
                verts = (c_bot, p1, p0)
            else:
                verts = (c_bot, p0, p1)
            for p in verts:
                out.extend([p[0], p[1], p[2], fn[0], fn[1], fn[2]])

    if cap_top:
        rt = grid[-1]
        c_top = (
            sum(p[0] for p in rt) / float(n_seg),
            sum(p[1] for p in rt) / float(n_seg),
            sum(p[2] for p in rt) / float(n_seg),
        )
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            p0, p1 = rt[i], rt[inext]
            fn = _v_norm(_v_cross(_v_sub(p1, c_top), _v_sub(p0, c_top)))
            if fn[1] < 0.0:
                fn = (-fn[0], -fn[1], -fn[2])
                verts = (c_top, p0, p1)
            else:
                verts = (c_top, p1, p0)
            for p in verts:
                out.extend([p[0], p[1], p[2], fn[0], fn[1], fn[2]])

    return out


def build_sculpted_ellipsoid(rx, ry, rz, cx=0.0, cy=0.0, cz=0.0, stacks=8, slices=14):
    rings = []
    for s in range(stacks + 1):
        t = s / float(stacks)
        phi = -0.5 * math.pi + math.pi * t
        cphi = max(0.012, math.cos(phi))
        sphi = math.sin(phi)
        rings.append((cy + ry * sphi, rx * cphi, rz * cphi, cx, cz))
    return build_loft_mesh(rings, n_seg=slices, cap_bottom=True, cap_top=True)


def transform_vert_list(data, tx=0.0, ty=0.0, tz=0.0, rx_deg=0.0, ry_deg=0.0, rz_deg=0.0):
    m = QMatrix4x4()
    m.translate(tx, ty, tz)
    if rx_deg != 0.0:
        m.rotate(rx_deg, 1.0, 0.0, 0.0)
    if ry_deg != 0.0:
        m.rotate(ry_deg, 0.0, 1.0, 0.0)
    if rz_deg != 0.0:
        m.rotate(rz_deg, 0.0, 0.0, 1.0)

    out = []
    for i in range(0, len(data), 6):
        vp = m.map(QVector3D(data[i], data[i + 1], data[i + 2]))
        vn = m.mapVector(QVector3D(data[i + 3], data[i + 4], data[i + 5])).normalized()
        out.extend([vp.x(), vp.y(), vp.z(), vn.x(), vn.y(), vn.z()])
    return out


class WoodenMannequin:
    def __init__(self, name="Muñeco F #1", preset="female"):
        self.name = name
        self.preset = preset
        self.pos = [0.0, 0.0, 0.0]
        self.rot = [0.0, 0.0, 0.0]
        self.scale = 1.0
        self.scale_xyz = [1.0, 1.0, 1.0]

        self.height = 1.00
        self.shoulders = 0.88
        self.hips = 1.08
        self.chest = 0.65
        self.bulk = 0.88
        self.thigh_bulk = 1.00
        self.shin_bulk = 0.96

        self.joint_rot = {j_id: [0.0, 0.0, 0.0] for j_id, _, _ in JOINTS_ORDER}
        self.morph_version = 0
        self.cached_segments = {}

        self.apply_preset(preset)

    def apply_preset(self, preset):
        self.preset = preset
        if preset == "male":
            self.height = 1.06
            self.shoulders = 1.18
            self.hips = 0.92
            self.chest = 0.12
            self.bulk = 1.06
            self.thigh_bulk = 1.04
            self.shin_bulk = 1.02
        else:
            self.height = 1.00
            self.shoulders = 0.88
            self.hips = 1.08
            self.chest = 0.65
            self.bulk = 0.88
            self.thigh_bulk = 1.00
            self.shin_bulk = 0.96
        self.mark_morph_dirty()

    def reset_pose(self):
        for j_id in self.joint_rot:
            self.joint_rot[j_id] = [0.0, 0.0, 0.0]

    def mark_morph_dirty(self):
        self.morph_version += 1
        self._rebuild_meshes()

    def to_dict(self):
        return {
            "preset": self.preset,
            "height": float(self.height),
            "shoulders": float(self.shoulders),
            "hips": float(self.hips),
            "chest": float(self.chest),
            "bulk": float(self.bulk),
            "thigh_bulk": float(self.thigh_bulk),
            "shin_bulk": float(self.shin_bulk),
            "scale_xyz": [float(v) for v in getattr(self, "scale_xyz", [self.scale, self.scale, self.scale])],
            "joint_rot": {k: [float(a) for a in v] for k, v in self.joint_rot.items()},
        }

    def from_dict(self, data, apply_morph=True):
        if not isinstance(data, dict):
            return
        self.preset = data.get("preset", self.preset)
        self.height = float(data.get("height", self.height))
        self.shoulders = float(data.get("shoulders", self.shoulders))
        self.hips = float(data.get("hips", self.hips))
        self.chest = float(data.get("chest", self.chest))
        self.bulk = float(data.get("bulk", self.bulk))
        self.thigh_bulk = float(data.get("thigh_bulk", self.thigh_bulk))
        self.shin_bulk = float(data.get("shin_bulk", self.shin_bulk))
        sxyz = data.get("scale_xyz")
        if isinstance(sxyz, (list, tuple)) and len(sxyz) >= 3:
            self.scale_xyz = [float(sxyz[0]), float(sxyz[1]), float(sxyz[2])]
            self.scale = sum(self.scale_xyz) / 3.0
        jrot = data.get("joint_rot", {})
        for j_id in self.joint_rot:
            if j_id in jrot and len(jrot[j_id]) >= 3:
                self.joint_rot[j_id] = [float(jrot[j_id][0]), float(jrot[j_id][1]), float(jrot[j_id][2])]
            else:
                self.joint_rot[j_id] = [0.0, 0.0, 0.0]
        if apply_morph:
            self.mark_morph_dirty()

    def _dims(self):
        is_fem = (self.preset == "female")
        h = self.height
        b = self.bulk
        hip_w = 0.142 * self.hips
        waist_w = 0.108 * b * (0.94 if is_fem else 1.06)
        sh_w = 0.184 * self.shoulders
        thigh_len = 0.51 * h
        shin_len = 0.49 * h
        uarm_len = 0.30 * h
        farm_len = 0.27 * h
        neck_h = (0.126 if is_fem else 0.108) * h
        return {
            "is_fem": is_fem,
            "h": h,
            "b": b,
            "hip_w": hip_w,
            "waist_w": waist_w,
            "sh_w": sh_w,
            "thigh_len": thigh_len,
            "shin_len": shin_len,
            "uarm_len": uarm_len,
            "farm_len": farm_len,
            "neck_h": neck_h,
        }

    def _rebuild_meshes(self):
        d = self._dims()
        is_fem = d["is_fem"]
        h = d["h"]
        b = d["b"]
        hip_w = d["hip_w"]
        waist_w = d["waist_w"]
        sh_w = d["sh_w"]
        thigh_len = d["thigh_len"]
        shin_len = d["shin_len"]
        uarm_len = d["uarm_len"]
        farm_len = d["farm_len"]
        neck_h = d["neck_h"]

        col_clay = (0.76, 0.78, 0.82)
        col_head = (0.79, 0.81, 0.85)
        col_joint_3d = (0.28, 0.78, 0.96)

        fem_factor = 1.0 if is_fem else 0.0
        glute_amt = (0.024 + 0.018 * fem_factor) * b

        # 1. PELVIS LOW-POLY (18 SEG)
        pelvis_rings = [
            (-0.115 * h, hip_w * 0.34, 0.058 * b, 0.0, 0.004),
            (-0.080 * h, hip_w * 0.78, 0.084 * b, 0.0, -0.002, {"glute": glute_amt * 0.78}),
            (-0.044 * h, hip_w * 0.95, 0.092 * b, 0.0, -0.004, {"glute": glute_amt, "front_z": 0.005}),
            (0.004 * h,  hip_w * 0.90, 0.086 * b, 0.0, -0.001, {"glute": glute_amt * 0.55, "front_z": 0.004}),
            (0.064 * h,  waist_w * 1.04, 0.075 * b, 0.0, 0.003),
        ]
        mesh_pelvis = build_loft_mesh(pelvis_rings, n_seg=18)

        # 2. CINTURA ARTICULAR CIAN + ABDOMEN LOW-POLY (16 SEG)
        spine_joint_rings = [
            (-0.014 * h, waist_w * 1.02, 0.074 * b, 0.0, 0.003),
            (0.032 * h,  waist_w * 0.95, 0.070 * b, 0.0, 0.005),
            (0.078 * h,  waist_w * 0.98, 0.073 * b, 0.0, 0.005),
        ]
        mesh_spine_joint = build_loft_mesh(spine_joint_rings, n_seg=16)

        spine_body_rings = [
            (0.072 * h,  waist_w * 0.99, 0.074 * b, 0.0, 0.005),
            (0.118 * h,  waist_w * 1.08, 0.080 * b, 0.0, 0.004, {"front_z": 0.005}),
            (0.166 * h,  waist_w * 1.18, 0.086 * b, 0.0, 0.001),
        ]
        mesh_spine_body = build_loft_mesh(spine_body_rings, n_seg=16)

        # 3. TÓRAX ÚNICO CONTINUO LOW-POLY (20 SEG x 8 ANILLOS)
        bust_amt = (0.056 * max(0.0, self.chest) * b) if is_fem else 0.0
        pec_amt = ((0.012 + 0.028 * max(0.0, self.chest)) * b) if not is_fem else (0.004 * b)

        chest_rings = [
            (-0.018 * h, waist_w * 1.16, 0.085 * b, 0.0, 0.001,  {"bust_w": 0.00, "bust_amt": bust_amt, "pec_w": 0.0,  "pec_amt": pec_amt}),
            (0.028 * h,  sh_w * 0.70,    0.089 * b, 0.0, -0.001, {"bust_w": 0.08, "bust_amt": bust_amt, "pec_w": 0.25, "pec_amt": pec_amt, "sq": 0.10}),
            (0.072 * h,  sh_w * 0.80,    0.093 * b, 0.0, -0.002, {"bust_w": 0.50, "bust_amt": bust_amt, "pec_w": 0.75, "pec_amt": pec_amt, "sq": 0.14}),
            (0.112 * h,  sh_w * 0.88,    0.096 * b, 0.0, -0.003, {"bust_w": 0.98, "bust_amt": bust_amt, "pec_w": 1.00, "pec_amt": pec_amt, "sq": 0.15}),
            (0.142 * h,  sh_w * 0.93,    0.095 * b, 0.0, -0.003, {"bust_w": 0.95, "bust_amt": bust_amt, "pec_w": 0.92, "pec_amt": pec_amt, "sq": 0.15}),
            (0.184 * h,  sh_w * 0.94,    0.090 * b, 0.0, -0.004, {"bust_w": 0.52, "bust_amt": bust_amt, "pec_w": 0.65, "pec_amt": pec_amt, "sq": 0.13}),
            (0.228 * h,  sh_w * 0.74,    0.072 * b, 0.0, -0.003, {"bust_w": 0.10, "bust_amt": bust_amt, "pec_w": 0.15, "pec_amt": pec_amt, "sq": 0.08}),
            (0.264 * h,  0.044 * b,      0.044 * b, 0.0, -0.001, {"bust_w": 0.00, "bust_amt": bust_amt}),
        ]
        mesh_chest = build_loft_mesh(chest_rings, n_seg=20)

        # 4. CUELLO ESTILIZADO LOW-POLY (ARTICULACIÓN 1: BASE CLAVICULAR)
        nr = 0.034 * b * (0.92 if is_fem else 1.08)
        neck_collar_rings = [
            (-0.014 * h, nr * 1.20, nr * 1.15, 0.0, -0.001),
            (0.018 * h,  nr * 1.04, nr * 1.02, 0.0, 0.001),
        ]
        mesh_neck_collar = build_loft_mesh(neck_collar_rings, n_seg=14)

        neck_shaft_rings = [
            (0.014 * h,     nr * 1.01, nr * 1.01, 0.0, 0.001),
            (neck_h * 0.52, nr * 0.94, nr * 0.96, 0.0, 0.004),
            (neck_h,        nr * 0.97, nr * 0.99, 0.0, 0.005),
        ]
        mesh_neck_shaft = build_loft_mesh(neck_shaft_rings, n_seg=14)

        # 5. CABEZA ESCULPIDA LOW-POLY + PIVOTE CRANEAL (ARTICULACIÓN 2)
        hs = 0.97 if is_fem else 1.01
        head_pivot_sphere = build_sculpted_ellipsoid(
            nr * 1.03, nr * 0.92, nr * 1.03,
            cy=-0.005 * hs, cz=-0.002 * hs,
            stacks=7, slices=12
        )

        head_rings = [
            (-0.046 * hs, 0.011 * hs, 0.011 * hs, 0.0, 0.068 * hs),
            (-0.026 * hs, 0.038 * hs, 0.048 * hs, 0.0, 0.042 * hs, {"jaw_taper": 0.36}),
            (0.004 * hs,  0.056 * hs, 0.068 * hs, 0.0, 0.025 * hs, {"jaw_taper": 0.25, "lips": 0.005 * hs}),
            (0.032 * hs,  0.068 * hs, 0.078 * hs, 0.0, 0.015 * hs, {"jaw_taper": 0.14, "nose": 0.014 * hs}),
            (0.066 * hs,  0.074 * hs, 0.086 * hs, 0.0, 0.010 * hs, {"brow": 0.006 * hs, "nose": 0.006 * hs}),
            (0.106 * hs,  0.078 * hs, 0.093 * hs, 0.0, 0.006 * hs),
            (0.150 * hs,  0.072 * hs, 0.087 * hs, 0.0, 0.001 * hs),
            (0.186 * hs,  0.052 * hs, 0.064 * hs, 0.0, -0.003 * hs),
            (0.208 * hs,  0.010 * hs, 0.012 * hs, 0.0, -0.005 * hs),
        ]
        mesh_head = build_loft_mesh(head_rings, n_seg=20)

        ear_l = build_sculpted_ellipsoid(0.007 * hs, 0.022 * hs, 0.012 * hs, stacks=5, slices=8)
        ear_l = transform_vert_list(ear_l, tx=0.072 * hs, ty=0.042 * hs, tz=0.003 * hs, ry_deg=-14.0, rz_deg=-6.0)
        ear_r = build_sculpted_ellipsoid(0.007 * hs, 0.022 * hs, 0.012 * hs, stacks=5, slices=8)
        ear_r = transform_vert_list(ear_r, tx=-0.072 * hs, ty=0.042 * hs, tz=0.003 * hs, ry_deg=14.0, rz_deg=6.0)
        mesh_head = mesh_head + ear_l + ear_r

        # 6. BRAZOS Y ARTICULACIONES LOW-POLY (14 SEG)
        arm_r = 0.041 * b * (0.91 if is_fem else 1.12)
        shoulder_joint_3d = build_sculpted_ellipsoid(arm_r * 1.10, arm_r * 1.10, arm_r * 1.10, stacks=8, slices=12)
        uarm_rings = [
            (-uarm_len + 0.018, arm_r * 0.74, arm_r * 0.76, 0.0, 0.0),
            (-uarm_len * 0.55,  arm_r * 0.90, arm_r * 0.92, 0.0, 0.0),
            (-0.015 * h,        arm_r * 1.05, arm_r * 1.05, 0.0, -0.002),
        ]
        mesh_uarm = build_loft_mesh(uarm_rings, n_seg=14)

        elbow_joint_3d = build_sculpted_ellipsoid(arm_r * 0.75, arm_r * 0.75, arm_r * 0.75, stacks=7, slices=12)
        farm_rings = [
            (-farm_len + 0.016, arm_r * 0.50, arm_r * 0.45, 0.0, 0.0),
            (-farm_len * 0.45,  arm_r * 0.74, arm_r * 0.76, 0.0, 0.002),
            (-0.012 * h,        arm_r * 0.72, arm_r * 0.74, 0.0, 0.0),
        ]
        mesh_farm = build_loft_mesh(farm_rings, n_seg=14)

        def build_hand_parts(side_sign):
            hs_w = arm_r * 0.52
            hs_d = arm_r * 0.32
            wrist_joint_3d = build_sculpted_ellipsoid(hs_w * 0.86, hs_d * 0.96, hs_d * 0.96, stacks=6, slices=10)
            palm_rings = [
                (-0.145 * h, hs_w * 0.54, hs_d * 0.36, -side_sign * 0.012, 0.009, {"sq": 0.22}),
                (-0.088 * h, hs_w * 1.12, hs_d * 0.68, -side_sign * 0.003, 0.004, {"sq": 0.34}),
                (-0.034 * h, hs_w * 1.10, hs_d * 0.92, 0.0, 0.002, {"sq": 0.34}),
                (-0.006 * h, hs_w * 0.82, hs_d * 0.92, 0.0, 0.0, {"sq": 0.24}),
            ]
            palm = build_loft_mesh(palm_rings, n_seg=12)
            thumb = build_sculpted_ellipsoid(hs_d * 0.70, 0.032 * h, hs_d * 0.80, stacks=5, slices=8)
            thumb = transform_vert_list(
                thumb,
                tx=-side_sign * hs_w * 0.92,
                ty=-0.046 * h,
                tz=hs_d * 0.82,
                rx_deg=24.0,
                rz_deg=side_sign * 26.0,
            )
            return wrist_joint_3d, palm + thumb

        wrist_j_l, mesh_hand_l = build_hand_parts(1.0)
        wrist_j_r, mesh_hand_r = build_hand_parts(-1.0)

        # 7. PIERNAS Y ARTICULACIONES LOW-POLY (16 SEG)
        tr = 0.075 * self.thigh_bulk * (0.97 if is_fem else 1.05)
        hip_joint_3d = build_sculpted_ellipsoid(tr * 1.04, tr * 1.04, tr * 1.04, stacks=8, slices=14)
        thigh_rings = [
            (-thigh_len + 0.026, tr * 0.68, tr * 0.72, 0.0, 0.004),
            (-thigh_len * 0.62,  tr * 0.88, tr * 0.92, 0.0, 0.001),
            (-thigh_len * 0.26,  tr * 1.05, tr * 1.09, 0.0, -0.004, {"back_z": 0.009}),
            (-0.022 * h,         tr * 1.05, tr * 1.08, 0.0, -0.004, {"back_z": 0.010}),
        ]
        mesh_thigh = build_loft_mesh(thigh_rings, n_seg=16)

        sr = 0.053 * self.shin_bulk
        knee_joint_3d = build_sculpted_ellipsoid(sr * 0.96, sr * 0.96, sr * 0.98, stacks=8, slices=14)
        shin_rings = [
            (-shin_len + 0.034, sr * 0.56, sr * 0.60, 0.0, 0.0),
            (-shin_len * 0.55,  sr * 0.83, sr * 0.89, 0.0, -0.005, {"back_z": 0.006}),
            (-shin_len * 0.25,  sr * 1.06, sr * 1.15, 0.0, -0.007, {"back_z": 0.014}),
            (-0.014 * h,        sr * 0.86, sr * 0.88, 0.0, 0.002),
        ]
        mesh_shin = build_loft_mesh(shin_rings, n_seg=16)

        ankle_joint_3d = build_sculpted_ellipsoid(sr * 0.60, sr * 0.60, sr * 0.60, stacks=7, slices=12)
        fw = 0.041 * b
        foot_rings = [
            (-0.076 * h, fw * 0.94, 0.095 * h, 0.0, 0.048,  {"sq": 0.34}),
            (-0.042 * h, fw * 0.96, 0.082 * h, 0.0, 0.034,  {"sq": 0.32}),
            (-0.006 * h, fw * 0.72, 0.042 * h, 0.0, -0.004, {"sq": 0.20}),
        ]
        mesh_foot = build_loft_mesh(foot_rings, n_seg=12)

        self.cached_segments = {
            "pelvis":         ("pelvis",     mesh_pelvis,       col_clay),
            "spine_joint":    ("spine",      mesh_spine_joint,  col_joint_3d),
            "spine":          ("spine",      mesh_spine_body,   col_clay),
            "chest":          ("chest",      mesh_chest,        col_clay),
            "neck_collar":    ("neck",       mesh_neck_collar,  col_joint_3d),
            "neck":           ("neck",       mesh_neck_shaft,   col_clay),
            "head_pivot":     ("head",       head_pivot_sphere, col_joint_3d),
            "head":           ("head",       mesh_head,         col_head),
            "sh_joint_l":     ("shoulder_l", shoulder_joint_3d, col_joint_3d),
            "upper_arm_l":    ("shoulder_l", mesh_uarm,         col_clay),
            "el_joint_l":     ("elbow_l",    elbow_joint_3d,    col_joint_3d),
            "forearm_l":      ("elbow_l",    mesh_farm,         col_clay),
            "wr_joint_l":     ("wrist_l",    wrist_j_l,         col_joint_3d),
            "hand_l":         ("wrist_l",    mesh_hand_l,       col_clay),
            "sh_joint_r":     ("shoulder_r", shoulder_joint_3d, col_joint_3d),
            "upper_arm_r":    ("shoulder_r", mesh_uarm,         col_clay),
            "el_joint_r":     ("elbow_r",    elbow_joint_3d,    col_joint_3d),
            "forearm_r":      ("elbow_r",    mesh_farm,         col_clay),
            "wr_joint_r":     ("wrist_r",    wrist_j_r,         col_joint_3d),
            "hand_r":         ("wrist_r",    mesh_hand_r,       col_clay),
            "hip_joint_l":    ("hip_l",      hip_joint_3d,      col_joint_3d),
            "thigh_l":        ("hip_l",      mesh_thigh,        col_clay),
            "knee_joint_l":   ("knee_l",     knee_joint_3d,     col_joint_3d),
            "shin_l":         ("knee_l",     mesh_shin,         col_clay),
            "ankle_joint_l":  ("ankle_l",    ankle_joint_3d,    col_joint_3d),
            "foot_l":         ("ankle_l",    mesh_foot,         col_clay),
            "hip_joint_r":    ("hip_r",      hip_joint_3d,      col_joint_3d),
            "thigh_r":        ("hip_r",      mesh_thigh,        col_clay),
            "knee_joint_r":   ("knee_r",     knee_joint_3d,     col_joint_3d),
            "shin_r":         ("knee_r",     mesh_shin,         col_clay),
            "ankle_joint_r":  ("ankle_r",    ankle_joint_3d,    col_joint_3d),
            "foot_r":         ("ankle_r",    mesh_foot,         col_clay),
        }

    def evaluate_skeleton(self):
        if not self.cached_segments:
            self._rebuild_meshes()

        d = self._dims()
        h = d["h"]
        hip_x = d["hip_w"] * 0.62
        sh_x = d["sh_w"] * 0.94
        thigh_len = d["thigh_len"]
        shin_len = d["shin_len"]
        uarm_len = d["uarm_len"]
        farm_len = d["farm_len"]
        neck_h = d["neck_h"]

        rest_angles = {
            "neck":       (3.0, 0.0, 0.0),
            "head":       (-3.0, 0.0, 0.0),
            "shoulder_l": (0.0, 0.0, 10.0),
            "elbow_l":    (-5.0, 0.0, 0.0),
            "shoulder_r": (0.0, 0.0, -10.0),
            "elbow_r":    (-5.0, 0.0, 0.0),
        }

        offsets = {
            "pelvis":     (0.0, -0.18 * h, 0.0),
            "spine":      (0.0, 0.064 * h, 0.0),
            "chest":      (0.0, 0.164 * h, 0.0),
            "neck":       (0.0, 0.262 * h, -0.002),
            "head":       (0.0, neck_h, 0.005),
            "shoulder_l": (sh_x, 0.212 * h, -0.005),
            "elbow_l":    (0.0, -uarm_len, 0.0),
            "wrist_l":    (0.0, -farm_len, 0.0),
            "shoulder_r": (-sh_x, 0.212 * h, -0.005),
            "elbow_r":    (0.0, -uarm_len, 0.0),
            "wrist_r":    (0.0, -farm_len, 0.0),
            "hip_l":      (hip_x, -0.066 * h, 0.003),
            "knee_l":     (0.0, -thigh_len, 0.0),
            "ankle_l":    (0.0, -shin_len, 0.0),
            "hip_r":      (-hip_x, -0.066 * h, 0.003),
            "knee_r":     (0.0, -thigh_len, 0.0),
            "ankle_r":    (0.0, -shin_len, 0.0),
        }

        root_m = QMatrix4x4()
        root_m.translate(self.pos[0], self.pos[1], self.pos[2])
        root_m.rotate(self.rot[0], 1.0, 0.0, 0.0)
        root_m.rotate(self.rot[1], 0.0, 1.0, 0.0)
        root_m.rotate(self.rot[2], 0.0, 0.0, 1.0)
        sxyz = getattr(self, "scale_xyz", [self.scale, self.scale, self.scale])
        root_m.scale(float(sxyz[0]), float(sxyz[1]), float(sxyz[2]))

        jmats = {}
        for j_id, _, parent_id in JOINTS_ORDER:
            local_m = QMatrix4x4()
            ox, oy, oz = offsets[j_id]
            local_m.translate(ox, oy, oz)

            rax, ray, raz = rest_angles.get(j_id, (0.0, 0.0, 0.0))
            rx, ry, rz = self.joint_rot[j_id]
            tx_r, ty_r, tz_r = rax + rx, ray + ry, raz + rz
            if tx_r != 0.0:
                local_m.rotate(tx_r, 1.0, 0.0, 0.0)
            if ty_r != 0.0:
                local_m.rotate(ty_r, 0.0, 1.0, 0.0)
            if tz_r != 0.0:
                local_m.rotate(tz_r, 0.0, 0.0, 1.0)

            parent_m = root_m if parent_id is None else jmats[parent_id]
            jmats[j_id] = parent_m * local_m

        joint_radii = {
            "pelvis": 0.052,
            "spine": 0.048,
            "chest": 0.050,
            "neck": 0.036,
            "head": 0.034,
            "shoulder_l": 0.044,
            "elbow_l": 0.036,
            "wrist_l": 0.028,
            "shoulder_r": 0.044,
            "elbow_r": 0.036,
            "wrist_r": 0.028,
            "hip_l": 0.050,
            "knee_l": 0.040,
            "ankle_l": 0.032,
            "hip_r": 0.050,
            "knee_r": 0.040,
            "ankle_r": 0.032,
        }

        joints_vis = []
        for j_id, _, _ in JOINTS_ORDER:
            m = jmats[j_id]
            sxyz = getattr(self, "scale_xyz", [self.scale, self.scale, self.scale])
            avg_s = (float(sxyz[0]) + float(sxyz[1]) + float(sxyz[2])) / 3.0
            wp = QVector3D(m.column(3).x(), m.column(3).y(), m.column(3).z())
            joints_vis.append((j_id, wp, joint_radii[j_id] * avg_s))

        return jmats, joints_vis
