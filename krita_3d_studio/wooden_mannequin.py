import math
from PyQt5.QtGui import QMatrix4x4, QVector3D

JOINTS_ORDER = [
    ("pelvis", "Pelvis / Raíz", None),
    ("spine", "Abdomen / Cintura", "pelvis"),
    ("chest", "Pecho / Tórax", "spine"),
    ("neck", "Cuello / Cabeza", "chest"),
    ("shoulder_l", "Hombro Izq", "chest"),
    ("elbow_l", "Codo Izq", "shoulder_l"),
    ("wrist_l", "Muñeca Izq", "elbow_l"),
    ("shoulder_r", "Hombro Der", "chest"),
    ("elbow_r", "Codo Der", "shoulder_r"),
    ("wrist_r", "Muñeca Der", "elbow_r"),
    ("hip_l", "Cadera Izq", "pelvis"),
    ("knee_l", "Rodilla Izq", "hip_l"),
    ("ankle_l", "Tobillo Izq", "knee_l"),
    ("hip_r", "Cadera Der", "pelvis"),
    ("knee_r", "Rodilla Der", "hip_r"),
    ("ankle_r", "Tobillo Der", "knee_r"),
]


def _emit_tri(out, p0, p1, p2):
    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    l = math.hypot(nx, ny, nz) or 1.0
    nx /= l
    ny /= l
    nz /= l
    for p in (p0, p1, p2):
        out.extend([p[0], p[1], p[2], nx, ny, nz])


def build_lofted_polyhedron(rings, base_angles):
    n_sides = len(base_angles)
    ring_verts = []
    for y, rx, rz_f, rz_b, oz in rings:
        verts = []
        for ang in base_angles:
            ca = math.cos(ang)
            sa = math.sin(ang)
            rz = rz_f if sa >= 0.0 else rz_b
            verts.append((ca * rx, y, sa * rz + oz))
        ring_verts.append(verts)

    out = []
    bot = ring_verts[0]
    cy_b = sum(v[1] for v in bot) / n_sides
    cz_b = sum(v[2] for v in bot) / n_sides
    c_bot = (0.0, cy_b, cz_b)
    for i in range(n_sides):
        j = (i + 1) % n_sides
        _emit_tri(out, c_bot, bot[j], bot[i])

    for r_idx in range(len(ring_verts) - 1):
        r0 = ring_verts[r_idx]
        r1 = ring_verts[r_idx + 1]
        for i in range(n_sides):
            j = (i + 1) % n_sides
            _emit_tri(out, r0[i], r0[j], r1[j])
            _emit_tri(out, r0[i], r1[j], r1[i])

    top = ring_verts[-1]
    cy_t = sum(v[1] for v in top) / n_sides
    cz_t = sum(v[2] for v in top) / n_sides
    c_top = (0.0, cy_t, cz_t)
    for i in range(n_sides):
        j = (i + 1) % n_sides
        _emit_tri(out, c_top, top[i], top[j])

    return out


class WoodenMannequin:
    def __init__(self, name="Maniquí", preset="female"):
        self.name = name
        self.pos = [0.0, -1.35, 0.0]
        self.rot = [0.0, 0.0, 0.0]
        self.scale = 1.0

        self.joint_rot = {j[0]: [0.0, 0.0, 0.0] for j in JOINTS_ORDER}

        self.height = 1.0
        self.shoulders = 1.0
        self.hips = 1.0
        self.chest = 0.45
        self.bulk = 1.0
        self.thigh_bulk = 1.0
        self.shin_bulk = 1.0

        self.morph_version = 0
        self.cached_segments = {}
        self.apply_preset(preset)

    def mark_morph_dirty(self):
        self.morph_version += 1
        self._rebuild_segments()

    def apply_preset(self, preset):
        if preset == "female":
            self.height = 0.98
            self.shoulders = 0.85
            self.hips = 1.15
            self.chest = 0.62
            self.bulk = 0.84
            self.thigh_bulk = 1.0
            self.shin_bulk = 1.0
            self.joint_rot["shoulder_l"] = [0.0, 0.0, 14.0]
            self.joint_rot["shoulder_r"] = [0.0, 0.0, -14.0]
            self.joint_rot["elbow_l"] = [-10.0, 0.0, 0.0]
            self.joint_rot["elbow_r"] = [-10.0, 0.0, 0.0]
        else:
            self.height = 1.05
            self.shoulders = 1.22
            self.hips = 0.90
            self.chest = 0.22
            self.bulk = 1.06
            self.thigh_bulk = 1.0
            self.shin_bulk = 1.0
            self.joint_rot["shoulder_l"] = [0.0, 0.0, 16.0]
            self.joint_rot["shoulder_r"] = [0.0, 0.0, -16.0]
            self.joint_rot["elbow_l"] = [-12.0, 0.0, 0.0]
            self.joint_rot["elbow_r"] = [-12.0, 0.0, 0.0]
        self.mark_morph_dirty()

    def reset_pose(self):
        for k in self.joint_rot:
            self.joint_rot[k] = [0.0, 0.0, 0.0]
        self.joint_rot["shoulder_l"] = [0.0, 0.0, 14.0]
        self.joint_rot["shoulder_r"] = [0.0, 0.0, -14.0]

    def to_dict(self):
        return {
            "height": float(self.height),
            "shoulders": float(self.shoulders),
            "hips": float(self.hips),
            "chest": float(self.chest),
            "bulk": float(self.bulk),
            "thigh_bulk": float(self.thigh_bulk),
            "shin_bulk": float(self.shin_bulk),
            "joint_rot": {k: [float(v[0]), float(v[1]), float(v[2])] for k, v in self.joint_rot.items()},
        }

    def from_dict(self, data, apply_morph=True):
        if apply_morph:
            self.height = float(data.get("height", self.height))
            self.shoulders = float(data.get("shoulders", self.shoulders))
            self.hips = float(data.get("hips", self.hips))
            self.chest = float(data.get("chest", self.chest))
            self.bulk = float(data.get("bulk", self.bulk))
            self.thigh_bulk = float(data.get("thigh_bulk", self.thigh_bulk))
            self.shin_bulk = float(data.get("shin_bulk", self.shin_bulk))
            self.mark_morph_dirty()
        jdata = data.get("joint_rot", {})
        for j_id, _, _ in JOINTS_ORDER:
            if j_id in jdata and len(jdata[j_id]) == 3:
                self.joint_rot[j_id] = [float(jdata[j_id][0]), float(jdata[j_id][1]), float(jdata[j_id][2])]

    def _get_lengths(self):
        h = self.height
        return {
            "leg_h": 1.04 * h,
            "waist_h": 0.145 * h,
            "abdomen_h": 0.145 * h,
            "chest_h": 0.260 * h,
            "arm_len": 0.35 * h,
            "forearm_len": 0.31 * h,
            "thigh_len": 0.51 * h,
            "shin_len": 0.49 * h,
        }

    def _rebuild_segments(self):
        h = self.height
        sh = self.shoulders
        hp = self.hips
        ch = self.chest
        bk = self.bulk
        tb = self.thigh_bulk
        sb = self.shin_bulk
        L = self._get_lengths()

        wood_light = (0.91, 0.81, 0.69)
        wood_dark = (0.28, 0.19, 0.14)

        oct_angles = [math.radians(a) for a in (22.5, 67.5, 112.5, 157.5, 202.5, 247.5, 292.5, 337.5)]
        hex_angles = [math.radians(a) for a in (30.0, 90.0, 150.0, 210.0, 270.0, 330.0)]

        pelvis_mesh = build_lofted_polyhedron([
            (-0.04 * h,  0.085 * hp, 0.065 * bk, 0.075 * bk, 0.0),
            (0.045 * h,  0.165 * hp, 0.095 * bk, 0.110 * bk, -0.006),
            (0.105 * h,  0.142 * hp, 0.086 * bk, 0.094 * bk, -0.004),
            (0.132 * h,  0.104 * bk, 0.068 * bk, 0.072 * bk, 0.0),
        ], oct_angles)

        abdomen_mesh = build_lofted_polyhedron([
            (0.013 * h,  0.102 * bk, 0.068 * bk, 0.072 * bk, 0.0),
            (0.072 * h,  0.108 * bk, 0.074 * bk, 0.078 * bk, 0.002),
            (0.131 * h,  0.124 * bk, 0.080 * bk, 0.084 * bk, 0.003),
        ], oct_angles)

        chest_proj = 0.088 * bk + ch * 0.074
        under_bust = 0.084 * bk + ch * 0.022
        chest_mesh = build_lofted_polyhedron([
            (0.014 * h,  0.138 * sh, under_bust, 0.090 * bk, 0.004),
            (0.105 * h,  0.178 * sh, chest_proj, 0.102 * bk, 0.014),
            (0.205 * h,  0.172 * sh, 0.086 * bk, 0.092 * bk, 0.004),
            (0.252 * h,  0.080 * bk, 0.060 * bk, 0.064 * bk, 0.0),
        ], oct_angles)

        neck_mesh = build_lofted_polyhedron([
            (0.0,       0.046 * bk, 0.046 * bk, 0.048 * bk, 0.0),
            (0.11 * h,  0.042 * bk, 0.042 * bk, 0.046 * bk, 0.004),
        ], hex_angles)

        head_mesh = build_lofted_polyhedron([
            (0.10 * h,  0.044, 0.072, 0.052, 0.014),
            (0.15 * h,  0.076, 0.092, 0.078, 0.012),
            (0.24 * h,  0.088, 0.098, 0.096, 0.006),
            (0.32 * h,  0.082, 0.088, 0.094, 0.002),
            (0.355 * h, 0.056, 0.062, 0.068, 0.0),
        ], oct_angles)

        al = L["arm_len"]
        upper_arm = build_lofted_polyhedron([
            (-al * 0.94, 0.036 * bk, 0.036 * bk, 0.036 * bk, 0.0),
            (-al * 0.45, 0.048 * bk, 0.050 * bk, 0.048 * bk, 0.0),
            (-al * 0.06, 0.046 * bk, 0.048 * bk, 0.046 * bk, 0.0),
        ], hex_angles)

        fl = L["forearm_len"]
        forearm = build_lofted_polyhedron([
            (-fl * 0.94, 0.028 * bk, 0.032 * bk, 0.032 * bk, 0.0),
            (-fl * 0.35, 0.042 * bk, 0.044 * bk, 0.042 * bk, 0.0),
            (-fl * 0.06, 0.035 * bk, 0.036 * bk, 0.036 * bk, 0.0),
        ], hex_angles)

        hand = build_lofted_polyhedron([
            (-0.15 * h,  0.016 * bk, 0.034 * bk, 0.034 * bk, 0.0),
            (-0.07 * h,  0.022 * bk, 0.044 * bk, 0.044 * bk, 0.0),
            (-0.015 * h, 0.018 * bk, 0.032 * bk, 0.032 * bk, 0.0),
        ], hex_angles)

        tl = L["thigh_len"]
        thigh_w = 0.068 * bk * (0.92 + 0.08 * hp) * tb
        thigh = build_lofted_polyhedron([
            (-tl * 0.94, 0.045 * bk * (0.65 + 0.35 * tb), 0.048 * bk * (0.65 + 0.35 * tb), 0.046 * bk * (0.65 + 0.35 * tb), 0.0),
            (-tl * 0.45, thigh_w, 0.072 * bk * tb, 0.068 * bk * tb, 0.004 * tb),
            (-tl * 0.06, thigh_w * 1.04, 0.074 * bk * tb, 0.072 * bk * tb, 0.0),
        ], hex_angles)

        sl = L["shin_len"]
        shin = build_lofted_polyhedron([
            (-sl * 0.94, 0.034 * bk * (0.70 + 0.30 * sb), 0.038 * bk * (0.70 + 0.30 * sb), 0.036 * bk * (0.70 + 0.30 * sb), 0.0),
            (-sl * 0.35, 0.052 * bk * sb, 0.054 * bk * sb, 0.058 * bk * sb, -0.005 * sb),
            (-sl * 0.06, 0.044 * bk * (0.65 + 0.35 * sb), 0.048 * bk * (0.65 + 0.35 * sb), 0.046 * bk * (0.65 + 0.35 * sb), 0.0),
        ], hex_angles)

        foot = build_lofted_polyhedron([
            (-0.055, 0.044 * bk, 0.145 * h, 0.055 * h, 0.045),
            (-0.015, 0.034 * bk, 0.115 * h, 0.048 * h, 0.032),
        ], hex_angles)

        self.cached_segments = {
            "pelvis_body": ("pelvis", pelvis_mesh, wood_light),
            "abdomen_body": ("spine", abdomen_mesh, wood_light),
            "chest_body": ("chest", chest_mesh, wood_light),
            "neck_col": ("neck", neck_mesh, wood_dark),
            "head_body": ("neck", head_mesh, wood_light),
            "arm_l": ("shoulder_l", upper_arm, wood_light),
            "forearm_l": ("elbow_l", forearm, wood_light),
            "hand_l": ("wrist_l", hand, wood_light),
            "arm_r": ("shoulder_r", upper_arm, wood_light),
            "forearm_r": ("elbow_r", forearm, wood_light),
            "hand_r": ("wrist_r", hand, wood_light),
            "thigh_l": ("hip_l", thigh, wood_light),
            "shin_l": ("knee_l", shin, wood_light),
            "foot_l": ("ankle_l", foot, wood_light),
            "thigh_r": ("hip_r", thigh, wood_light),
            "shin_r": ("knee_r", shin, wood_light),
            "foot_r": ("ankle_r", foot, wood_light),
        }

    def get_root_matrix(self):
        m = QMatrix4x4()
        m.translate(self.pos[0], self.pos[1], self.pos[2])
        m.rotate(self.rot[0], 1.0, 0.0, 0.0)
        m.rotate(self.rot[1], 0.0, 1.0, 0.0)
        m.rotate(self.rot[2], 0.0, 0.0, 1.0)
        m.scale(self.scale)
        return m

    def evaluate_skeleton(self):
        h = self.height
        sh = self.shoulders
        hp = self.hips
        bk = self.bulk
        sc = max(0.05, float(self.scale))
        L = self._get_lengths()

        offsets = {
            "pelvis": (0.0, L["leg_h"] + 0.03, 0.0),
            "spine": (0.0, L["waist_h"], 0.0),
            "chest": (0.0, L["abdomen_h"], 0.0),
            "neck": (0.0, L["chest_h"], 0.0),
            "shoulder_l": (0.195 * sh, L["chest_h"] - 0.055 * h, 0.0),
            "elbow_l": (0.0, -L["arm_len"], 0.0),
            "wrist_l": (0.0, -L["forearm_len"], 0.0),
            "shoulder_r": (-0.195 * sh, L["chest_h"] - 0.055 * h, 0.0),
            "elbow_r": (0.0, -L["arm_len"], 0.0),
            "wrist_r": (0.0, -L["forearm_len"], 0.0),
            "hip_l": (0.095 * hp, -0.035 * h, 0.0),
            "knee_l": (0.0, -L["thigh_len"], 0.0),
            "ankle_l": (0.0, -L["shin_len"], 0.0),
            "hip_r": (-0.095 * hp, -0.035 * h, 0.0),
            "knee_r": (0.0, -L["thigh_len"], 0.0),
            "ankle_r": (0.0, -L["shin_len"], 0.0),
        }

        root = self.get_root_matrix()
        jmats = {}
        for j_id, _, parent_id in JOINTS_ORDER:
            base = root if parent_id is None else jmats[parent_id]
            m = QMatrix4x4(base)
            ox, oy, oz = offsets[j_id]
            m.translate(ox, oy, oz)
            rx, ry, rz = self.joint_rot[j_id]
            if rx:
                m.rotate(rx, 1.0, 0.0, 0.0)
            if ry:
                m.rotate(ry, 0.0, 1.0, 0.0)
            if rz:
                m.rotate(rz, 0.0, 0.0, 1.0)
            jmats[j_id] = m

        sphere_radii = {
            "pelvis": 0.070 * bk,
            "spine": 0.064 * bk,
            "chest": 0.068 * bk,
            "neck": 0.048 * bk,
            "shoulder_l": 0.056 * bk,
            "elbow_l": 0.042 * bk,
            "wrist_l": 0.032 * bk,
            "shoulder_r": 0.056 * bk,
            "elbow_r": 0.042 * bk,
            "wrist_r": 0.032 * bk,
            "hip_l": 0.066 * bk,
            "knee_l": 0.048 * bk,
            "ankle_l": 0.036 * bk,
            "hip_r": 0.066 * bk,
            "knee_r": 0.048 * bk,
            "ankle_r": 0.036 * bk,
        }

        joints_visual = []
        for j_id, _, _ in JOINTS_ORDER:
            wp = jmats[j_id].map(QVector3D(0.0, 0.0, 0.0))
            joints_visual.append((j_id, wp, sphere_radii[j_id] * sc))

        return jmats, joints_visual
