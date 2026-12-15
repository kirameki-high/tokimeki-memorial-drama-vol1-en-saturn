import numpy as np
def c3(a): return np.stack([(a >> 10) & 31, (a >> 5) & 31, a & 31], -1).astype(float)
def pack(f): f = np.clip(np.rint(f), 0, 31).astype(np.uint16); return (f[..., 0] << 10) | (f[..., 1] << 5) | f[..., 2]
def dil(m, n=1):
    for _ in range(n):
        p = np.pad(m, 1); m = m | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | p[:-2, :-2] | p[2:, 2:] | p[:-2, 2:] | p[2:, :-2]
    return m
def inpaint(img, m, it=400):
    out = img.copy()
    if not m.any(): return out
    ys, xs = np.where(m); y0, y1, x0, x1 = max(ys.min() - 2, 0), ys.max() + 3, max(xs.min() - 2, 0), xs.max() + 3
    sub = out[y0:y1, x0:x1].copy(); sm = m[y0:y1, x0:x1]
    # init with row-wise linear interpolation for a better start
    for r in range(sub.shape[0]):
        row = sm[r]
        if row.any() and (~row).any():
            xx = np.arange(len(row))
            for ch in range(3): sub[r, row, ch] = np.interp(xx[row], xx[~row], sub[r, ~row, ch])
    for _ in range(it):
        p = np.pad(sub, ((1, 1), (1, 1), (0, 0)), mode='edge')
        avg = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4
        sub[sm] = avg[sm]
    out[y0:y1, x0:x1] = sub
    return out

from PIL import Image as _Im
def warp(img, s, tx, ty):
    """scale about the centre by s, then shift by (tx, ty); img HxWx3 float"""
    h, w = img.shape[:2]; cx, cy = w / 2, h / 2
    # output (x, y) samples input at ((x - cx - tx) / s + cx, (y - cy - ty) / s + cy)
    a, b, c = 1 / s, 0, cx - (cx + tx) / s
    d, e, f = 0, 1 / s, cy - (cy + ty) / s
    out = np.empty_like(img)
    for ch in range(3):
        im = _Im.fromarray(img[..., ch].astype(np.float32), 'F')
        out[..., ch] = np.asarray(im.transform((w, h), _Im.AFFINE, (a, b, c, d, e, f), resample=_Im.BILINEAR))
    return out
def _fit(w, cur, m):
    out = np.empty_like(w); e = 0
    for ch in range(3):
        x = w[..., ch][m]; y = cur[..., ch][m]; A = np.vstack([x, np.ones_like(x)]).T
        k = np.linalg.lstsq(A, y, rcond=None)[0]; out[..., ch] = w[..., ch] * k[0] + k[1]; e += ((A @ k - y) ** 2).mean()
    return out, e
def plates(frames, ref_i, first, hole, excl):
    """clean plates for the hole in frames[first..ref_i) by tracking a slow zoom/pan back from the clean frame ref_i.
    frames: dict i -> HxWx3 float (originals). returns dict i -> plate image (gain-matched to that frame)."""
    ref = frames[ref_i]; valid = ~(excl | dil(hole, 3)); valid[:6] = valid[-6:] = False; valid[:, :6] = valid[:, -6:] = False
    S, TX, TY = 1.0, 0.0, 0.0; out = {}; prev = ref_i
    ks = sorted([i for i in frames if first <= i < ref_i], reverse=True)
    for i in ks:
        cur = frames[i]
        def err(s, tx, ty): return _fit(warp(ref, s, tx, ty), cur, valid)[1]
        best = min((err(S * ds, TX, TY), S * ds) for ds in np.arange(0.985, 1.0151, 0.001))
        S = best[1]
        best = min((err(S, TX + dx, TY + dy), dx, dy) for dx in np.arange(-1, 1.01, 0.25) for dy in np.arange(-1, 1.01, 0.25))
        TX += best[1]; TY += best[2]
        out[i] = _fit(warp(ref, S, TX, TY), cur, ring(hole))[0]
    return out
def ring(hole):
    return dil(hole, 4) & ~dil(hole, 1)
