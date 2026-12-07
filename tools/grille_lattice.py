"""Diamond grille lattice on the R34's alpha grille sheet (g25): thin bars along x+z and x-z, clipped to each sheet triangle,
both faces, set a few mm behind the sheet. Returns (verts, norms, tris) in Elegy space."""
import math

def _clip(poly, a, b, c):
    """Keep the part of a 2D polygon where a*u + b*v <= c."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        dp = a * p[0] + b * p[1] - c
        dq = a * q[0] + b * q[1] - c
        if dp <= 0: out.append(p)
        if (dp < 0) != (dq < 0) and dp != dq:
            t = dp / (dp - dq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out

def lattice(sheet_tris, pitch=0.022, bar=0.0045, back=0.004):
    """sheet_tris: list of 3-tuples of (x, y, z). Bars of width `bar` every `pitch` along both diagonals of the (x, z) plane."""
    V, N, T = [], [], []
    h = bar / 2.0
    s2 = math.sqrt(2.0)
    for A, B, C in sheet_tris:
        P = [(A[0], A[2]), (B[0], B[2]), (C[0], C[2])]
        det = (P[1][0] - P[0][0]) * (P[2][1] - P[0][1]) - (P[2][0] - P[0][0]) * (P[1][1] - P[0][1])
        if abs(det) < 1e-9:
            continue  # sheet triangle seen edge-on from the front
        # the sheet's normal, pointed forward (+Y, out of the car's nose)
        e1 = [B[k] - A[k] for k in range(3)]; e2 = [C[k] - A[k] for k in range(3)]
        n = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]]
        ln = math.sqrt(sum(x * x for x in n)) or 1.0
        n = [x / ln for x in n]
        if n[1] < 0: n = [-x for x in n]
        def lift(u, v):
            # barycentric in (x, z), then y from the sheet; set `back` behind it
            l1 = ((u - P[0][0]) * (P[2][1] - P[0][1]) - (P[2][0] - P[0][0]) * (v - P[0][1])) / det
            l2 = ((P[1][0] - P[0][0]) * (v - P[0][1]) - (u - P[0][0]) * (P[1][1] - P[0][1])) / det
            l0 = 1.0 - l1 - l2
            y = l0 * A[1] + l1 * B[1] + l2 * C[1]
            return (u - n[0] * back, y - n[1] * back, v - n[2] * back)
        us = [p[0] + p[1] for p in P]; vs = [p[0] - p[1] for p in P]
        for (a, b, lo, hi) in ((1.0, 1.0, min(us), max(us)), (1.0, -1.0, min(vs), max(vs))):
            k0 = math.floor(lo / (pitch * s2)) - 1
            k1 = math.ceil(hi / (pitch * s2)) + 1
            for k in range(k0, k1 + 1):
                c = k * pitch * s2
                poly = _clip(P, a, b, c + h * s2)
                poly = _clip(poly, -a, -b, -(c - h * s2))
                if len(poly) < 3:
                    continue
                base = len(V)
                for (u, v) in poly:
                    V.append(lift(u, v)); N.append(tuple(n))
                for i in range(1, len(poly) - 1):
                    T.append((base, base + i, base + i + 1))
                # back face
                base2 = len(V)
                for (u, v) in poly:
                    V.append(lift(u, v)); N.append((-n[0], -n[1], -n[2]))
                for i in range(1, len(poly) - 1):
                    T.append((base2, base2 + i + 1, base2 + i))
    return V, N, T

if __name__ == "__main__":
    import sys
    sys.path.insert(0, r"D:\Games\CarWork")
    import pack_r34_into_elegy as P
    g25 = [g for g in P.load_r34_geoms(P.R34_HI_SYS, 0) if g["gi"] == 25][0]
    tris = [tuple(g25["verts"][i] for i in t) for t in g25["tris"]]
    for pitch in (0.018, 0.022, 0.028):
        V, N, T = lattice(tris, pitch=pitch)
        print(f"pitch {pitch*1000:.0f} mm: {len(V)} verts, {len(T)} tris")
