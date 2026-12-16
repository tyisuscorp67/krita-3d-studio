import math

def load_obj_mesh(filepath, auto_normalize=True):
    verts = []
    norms = []
    faces = []

    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            tag = parts[0]
            if tag == "v" and len(parts) >= 4:
                verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif tag == "vn" and len(parts) >= 4:
                norms.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif tag == "f" and len(parts) >= 4:
                poly = []
                for tok in parts[1:]:
                    idx = tok.split("/")
                    vi = int(idx[0])
                    vi = vi - 1 if vi > 0 else len(verts) + vi
                    ni = None
                    if len(idx) >= 3 and idx[2]:
                        ni = int(idx[2])
                        ni = ni - 1 if ni > 0 else len(norms) + ni
                    poly.append((vi, ni))
                # Triangular polígonos de 4+ vértices (fan triangulation)
                for i in range(1, len(poly) - 1):
                    faces.append((poly[0], poly[i], poly[i + 1]))

    if not verts or not faces:
        return []

    # Centrar y normalizar escala para que quepa en el visor
    cx = cy = cz = 0.0
    scale = 1.0
    if auto_normalize:
        xs = [v[0] for v in verts]
        ys = [v[1] for v in verts]
        zs = [v[2] for v in verts]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        min_z, max_z = min(zs), max(zs)
        cx = (min_x + max_x) * 0.5
        cy = min_y  # Apoyar la base del modelo sobre el suelo Y = -1.35
        cz = (min_z + max_z) * 0.5
        span = max(max_x - min_x, max_y - min_y, max_z - min_z, 0.0001)
        scale = 2.6 / span

    data = []
    for tri in faces:
        p = []
        for vi, _ in tri:
            vx, vy, vz = verts[vi]
            p.append(((vx - cx) * scale, (vy - cy) * scale - 1.35, (vz - cz) * scale))

        # Calcular normal geométrica si el OBJ no la trae
        ux, uy, uz = p[1][0] - p[0][0], p[1][1] - p[0][1], p[1][2] - p[0][2]
        vx, vy, vz = p[2][0] - p[0][0], p[2][1] - p[0][1], p[2][2] - p[0][2]
        fnx = uy * vz - uz * vy
        fny = uz * vx - ux * vz
        fnz = ux * vy - uy * vx
        length = math.hypot(fnx, fny, fnz) or 1.0
        fn = (fnx / length, fny / length, fnz / length)

        for idx_i, (_, ni) in enumerate(tri):
            n = norms[ni] if (ni is not None and 0 <= ni < len(norms)) else fn
            v = p[idx_i]
            data.extend([v[0], v[1], v[2], n[0], n[1], n[2]])

    return data
