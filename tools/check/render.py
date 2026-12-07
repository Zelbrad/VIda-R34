"""Tiny numpy z-buffer rasterizer -> PNG (no PIL). render(tris, cols, cam, path)."""
import struct, zlib, math
import numpy as np

def write_png(path, img):
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[y].astype(np.uint8).tobytes() for y in range(h))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))

def look(eye, target, up=(0, 0, 1)):
    eye, target, up = map(lambda a: np.array(a, float), (eye, target, up))
    f = target - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return eye, r, u, f

def render(P, cols, cam, path, W=900, H=600, fov=30.0, ortho=None, light=(0.4, 0.6, 0.7), bg=(40.0, 40.0, 40.0)):
    """P: (N,3,3) triangle verts; cols: (N,3) 0..255; cam = look(...)."""
    eye, r, u, f = cam
    P = np.asarray(P, float); cols = np.asarray(cols, float)
    rel = P - eye
    X = rel @ r; Y = rel @ u; Z = rel @ f
    if ortho:
        s = min(W, H) / ortho
        sx = W / 2 + X * s; sy = H / 2 - Y * s
    else:
        fl = (H / 2) / math.tan(math.radians(fov) / 2)
        Zc = np.maximum(Z, 1e-3)
        sx = W / 2 + X / Zc * fl; sy = H / 2 - Y / Zc * fl
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); nl = np.linalg.norm(n, axis=1, keepdims=True); n = n / np.maximum(nl, 1e-12)
    L = np.array(light, float); L /= np.linalg.norm(L)
    shade = 0.35 + 0.65 * np.abs(n @ L)
    C = np.clip(cols * shade[:, None], 0, 255)
    zb = np.full((H, W), np.inf); img = np.full((H, W, 3), 0.0); img[:] = bg
    for i in range(len(P)):
        if (Z[i] <= 0.01).any(): continue
        x0, x1 = int(max(0, math.floor(sx[i].min()))), int(min(W - 1, math.ceil(sx[i].max())))
        y0, y1 = int(max(0, math.floor(sy[i].min()))), int(min(H - 1, math.ceil(sy[i].max())))
        if x0 > x1 or y0 > y1: continue
        ax, ay, bx, by, cx, cy = sx[i, 0], sy[i, 0], sx[i, 1], sy[i, 1], sx[i, 2], sy[i, 2]
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-9: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        l1 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / d
        l2 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / d
        l3 = 1 - l1 - l2
        m = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
        if not m.any(): continue
        z = l1 * Z[i, 0] + l2 * Z[i, 1] + l3 * Z[i, 2]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        w = m & (z < sub)
        sub[w] = z[w]
        img[y0:y1 + 1, x0:x1 + 1][w] = C[i]
    write_png(path, img)
