"""Copies the colors of the King Fahd Complex color coded font onto the page images. See README.md."""

import json, os, sqlite3, sys
from collections import defaultdict
from multiprocessing import Pool
import cv2, freetype, numpy as np
from fontTools.ttLib import TTFont
from PIL import Image
from scipy.optimize import linear_sum_assignment
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

S = os.environ["TAJWEED_WORK"]
PX = 102  # font size at which the strokes are about as large as on the 1920 pixel wide images


class Font:
    def __init__(s, n):
        p = f"{S}/font/{n}.ttf"
        s.t = TTFont(p, lazy=True)
        s.f = freetype.Face(p)
        s.f.set_pixel_sizes(0, PX)
        s.cm = s.t.getBestCmap()
        s.L = s.t["COLR"].ColorLayers

    def word(s, ch):
        name = s.cm[ord(ch)]
        ls = s.L.get(name)
        ls = [(l.name, l.colorID) for l in ls] if ls else [(name, 0)]
        B = []
        for nm, cid in ls:
            s.f.load_glyph(s.t.getGlyphID(nm), freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING)
            b = s.f.glyph.bitmap
            if b.width == 0:
                continue
            a = np.array(b.buffer, np.uint8).reshape(b.rows, b.pitch)[:, : b.width]
            B.append((s.f.glyph.bitmap_left, -s.f.glyph.bitmap_top, a, cid))
        if not B:
            return None
        x0 = min(b[0] for b in B)
        y0 = min(b[1] for b in B)
        x1 = max(b[0] + b[2].shape[1] for b in B)
        y1 = max(b[1] + b[2].shape[0] for b in B)
        # neighbouring layers share their edge pixels, so add up the coverage or joined letters come apart
        lab = np.full((y1 - y0, x1 - x0), 255, np.uint8)
        cov = np.zeros(lab.shape, int)
        top = np.zeros(lab.shape, np.uint8)
        who = np.zeros(lab.shape, np.uint8)
        for x, y, a, cid in B:
            sl = np.s_[y - y0 : y - y0 + a.shape[0], x - x0 : x - x0 + a.shape[1]]
            cov[sl] += a
            m = a >= top[sl]
            m &= a > 0
            who[sl][m] = cid
            top[sl][m] = a[m]
        lab[cov > 110] = who[cov > 110]
        return lab


def comps(m):
    n, l, st, ce = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
    return n - 1, l, st[1:], ce[1:]


def cpd(X, Y, beta=0.35, lam=2.0, it=45, w=0.05):
    # warp Y onto X (both normalised); returns warped Y
    G = np.exp(-((Y[:, None] - Y[None]) ** 2).sum(-1) / (2 * beta**2))
    W = np.zeros_like(Y)
    T = Y.copy()
    N, M = len(X), len(Y)
    s2 = 0.02
    for i in range(it):
        d = ((X[None] - T[:, None]) ** 2).sum(-1)
        P = np.exp(-d / (2 * s2))
        c = 2 * np.pi * s2 * w / (1 - w) * M / N
        P /= P.sum(0) + c + 1e-12
        P1 = P.sum(1)
        Np = P1.sum()
        W = np.linalg.solve(G * P1[:, None] + lam * s2 * np.eye(M), P @ X - P1[:, None] * Y)
        T = Y + G @ W
        s2 = max((P * ((X[None] - T[:, None]) ** 2).sum(-1)).sum() / (2 * Np), 2e-5)
    return T


PAL = np.array(
    [
        [0, 0, 0],
        [165, 165, 165],
        [163, 165, 165],
        [181, 0, 0],
        [255, 123, 0],
        [206, 158, 0],
        [9, 176, 0],
        [63, 72, 230],
        [47, 173, 255],
        [244, 0, 0],
    ]
    + [[255, 0, 255]] * 6,
    np.uint8,
)


def paint(im, out):
    a = im[..., None] / 255.0
    return (255 * (1 - a) + PAL[out] * a).astype(np.uint8)


NORM = np.arange(256)
NORM[[2, 15]] = 1
NORM[[0, 13, 14]] = 0
NORM[10:13] = 0


def rfeat(m):
    r = cv2.GaussianBlur(
        cv2.resize(m.astype(np.float32), (24, 24), interpolation=cv2.INTER_AREA), (5, 5), 1.1
    )
    return r / (np.linalg.norm(r) + 1e-6)


class C:
    pass


def parts(lab_or_mask, src):
    m = (lab_or_mask != 255) if src else lab_or_mask
    n, l, st, ce = comps(m)
    out = []
    for c in range(n):
        x, y, w, h, a = map(int, st[c])
        if a < 12:
            continue
        o = C()
        o.x, o.y, o.w, o.h, o.a = x, y, w, h, a
        o.m = l[y : y + h, x : x + w] == c + 1
        o.f = rfeat(o.m)
        if src:
            o.lab = np.where(o.m, lab_or_mask[y : y + h, x : x + w], 255)
            u, k = np.unique(o.lab[o.m], return_counts=True)
            z = o.lab == 0
            if (
                len(u) > 1
                and u[0] == 0
                and max(w, h) < 75
                and z.any(0).all()
                and z.any(1).all()
                and z.sum() < 0.35 * w * h
            ):
                # the font frames some marks before a pause; the frame is not part of the mark
                o.m &= ~z
                ys, xs = np.nonzero(o.m)
                b = np.s_[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
                o.m = o.m[b]
                o.lab = o.lab[b]
                o.y += int(ys.min())
                o.x += int(xs.min())
                o.h, o.w = o.m.shape
                a = o.a = int(o.m.sum())
                o.f = rfeat(o.m)
                u, k = np.unique(o.lab[o.m], return_counts=True)
            for q, z in zip(u, k):  # antialias crumbs
                if z < max(12, 0.02 * a) and len(u) > 1:
                    o.lab[o.lab == q] = u[k.argmax()]
            u, k = np.unique(o.lab[o.m], return_counts=True)
            o.cols = dict(zip(u.tolist(), (k / a).tolist()))
        out.append(o)
    # the single dot and the pair of a theh or sheen are apart in one font and joined in the other
    full = lambda o: o.a > 0.5 * o.w * o.h
    for o in [o for o in out if o.w <= 16 and o.h <= 16 and full(o)]:
        for q in out:
            if (
                q is not o
                and 18 <= q.w <= 31
                and q.h <= 19
                and full(q)
                and abs(o.x + o.w / 2 - q.x - q.w / 2) < 9
                and -4 < q.y - o.y - o.h < 7
                and (not src or max(o.cols, key=o.cols.get) == max(q.cols, key=q.cols.get))
            ):
                out = [z for z in out if z is not o and z is not q] + [union([o, q])]
                break
    return out


def slash(o):
    # a fatha or kasra, which can be stretched over the whole word: straight, rising to the right
    if not hasattr(o, "sl"):
        ys, xs = np.nonzero(o.m)
        o.sl = (
            o.w > 1.2 * o.h
            and o.h > 8
            and o.a < 1300
            and o.a < 0.45 * o.w * o.h
            and np.corrcoef(xs, ys)[0, 1] < -0.93
        )
    return o.sl


def shape(a, b):
    if slash(a) and slash(b):
        return 0.1
    return (
        1.6 * (1 - float((a.f * b.f).sum()))
        + 0.5 * abs(np.log(a.h / b.h))
        + 0.3 * abs(np.log(a.w / b.w))
        + 0.2 * abs(np.log(1.27 * a.a / b.a))
    )


def union(ps):
    if len(ps) == 1:
        return ps[0]
    o = C()
    o.x = min(p.x for p in ps)
    o.y = min(p.y for p in ps)
    o.w = max(p.x + p.w for p in ps) - o.x
    o.h = max(p.y + p.h for p in ps) - o.y
    o.m = np.zeros((o.h, o.w), bool)
    src = hasattr(ps[0], "lab")
    if src:
        o.lab = np.full((o.h, o.w), 255, np.uint8)
    for p in ps:
        sl = np.s_[p.y - o.y : p.y - o.y + p.h, p.x - o.x : p.x - o.x + p.w]
        o.m[sl] |= p.m
        if src:
            o.lab[sl][p.m] = p.lab[p.m]
    o.a = int(o.m.sum())
    o.f = rfeat(o.m)
    if src:
        u, k = np.unique(o.lab[o.m], return_counts=True)
        o.cols = dict(zip(u.tolist(), (k / o.a).tolist()))
    return o


LEFT = []
# what counts as a letter (source ink, target ink), weight of the height on the line, cost of skipping a small letter
CONFIGS = [
    (300, 430, 2.5, 0.45),
    (300, 600, 2.5, 1.0),
    (420, 600, 1.0, 0.45),
    (230, 350, 2.5, 0.3),
    (300, 430, 6.0, 0.45),
    (150, 230, 4.0, 0.6),
    (430, 1000, 0.0, 1.0),
]
CFG = list(CONFIGS[0])


def match(sp, tp, sx, tx, ty):
    """indices (s,t) pairs. sx: source ink per target ink"""
    bs = sorted(
        [i for i, o in enumerate(sp) if (o.a > CFG[0] or o.h > 55) and not slash(o)],
        key=lambda i: -(sp[i].x + sp[i].w),
    )
    bt = sorted(
        [i for i, o in enumerate(tp) if (o.a > CFG[1] or o.h > 62) and not slash(o)],
        key=lambda i: -(tp[i].x + tp[i].w),
    )
    n, m = len(bs), len(bt)
    SK = 1.0
    MG = 0.12
    D = np.full((n + 1, m + 1), 1e9)
    D[0, 0] = 0
    B = {}
    memo = {}
    # small letters like a lone hamza are no larger than a bold damma or tanween: those may be either
    either = lambda o: o.h <= 48 and o.a < 1050 and o.w < 70

    def level(P):
        a = min(o.y for o in P)
        b = max(o.y + o.h for o in P)
        return lambda o: (o.y + o.h / 2 - a) / (b - a)

    ls, lt = level(sp), level(tp)

    def cost(i, j, p):
        q = (i, j, p)
        if q not in memo:
            u = union([sp[z] for z in bs[i - p[0] : i]])
            v = union([tp[z] for z in bt[j - p[1] : j]])
            memo[q] = shape(u, v) + max(0, abs(ls(u) - lt(v)) - 0.12) * CFG[2]
            if p[1] > 1 and any(either(tp[z]) for z in bt[j - p[1] : j]):
                memo[q] += 1
        return memo[q]

    for i in range(n + 1):
        for j in range(m + 1):
            for p in ((1, 1), (1, 0), (0, 1), (2, 1), (1, 2), (3, 1)):
                if i < p[0] or j < p[1] or D[i - p[0], j - p[1]] > 1e8:
                    continue
                c = D[i - p[0], j - p[1]] + (
                    (CFG[3] if p == (0, 1) and either(tp[bt[j - 1]]) else SK)
                    if 0 in p
                    else cost(i, j, p) * sum(p) / 2 + (sum(p) - 2) * MG
                )
                if c < D[i, j]:
                    D[i, j] = c
                    B[i, j] = p
    i, j = n, m
    pr = []
    while i or j:
        p = B[i, j]
        if 0 not in p:
            pr.append((tuple(bs[i - p[0] : i]), tuple(bt[j - p[1] : j])))
        i -= p[0]
        j -= p[1]
    nb = len(pr)
    # x map from the matched blocks, y offset too
    U = [(union([sp[z] for z in a]), union([tp[z] for z in b])) for a, b in pr]
    if pr:
        kx = sorted(
            {(float(a.x + e * a.w)): (float(b.x + e * b.w)) for a, b in U for e in (0, 0.5, 1)}.items()
        )
        xs = np.array([k[0] for k in kx])
        xt = np.maximum.accumulate(np.array([k[1] for k in kx]))
        dy = np.median([b.y + b.h / 2 - a.y - a.h / 2 for a, b in U])

        def fx(x):
            return (
                x - xs[0] + xt[0]
                if x < xs[0]
                else x - xs[-1] + xt[-1] if x > xs[-1] else np.interp(x, xs, xt)
            )

    else:
        a0 = min(o.x for o in sp)
        a1 = max(o.x + o.w for o in sp)
        b0 = min(o.x for o in tp)
        b1 = max(o.x + o.w for o in tp)
        fx = lambda x: b0 + (x - a0) * (b1 - b0) / (a1 - a0)
        dy = min(o.y for o in tp) - min(o.y for o in sp)
    us = [i for i in range(len(sp)) if i not in {z for p in pr for z in p[0]}]
    ut = [i for i in range(len(tp)) if i not in {z for p in pr for z in p[1]}]
    if us and ut:
        K = np.array(
            [
                [
                    shape(sp[a], tp[b])
                    + np.hypot(
                        (fx(sp[a].x + sp[a].w / 2) - tp[b].x - tp[b].w / 2) / 55,
                        (sp[a].y + sp[a].h / 2 + dy - tp[b].y - tp[b].h / 2) / 40,
                    )
                    for b in ut
                ]
                for a in us
            ]
        )
        r, c = linear_sum_assignment(np.minimum(K, 3.2))
        pr += [((us[a],), (ut[b],)) for a, b in zip(r, c) if K[a, b] < 3.2]

    # strokes that are joined on one side only: fold the leftovers into the pair that sits there
    def dist(o, q, ox, oy):
        return np.hypot(
            max(0, q.x - ox - o.w / 2, ox - o.w / 2 - q.x - q.w),
            max(0, q.y - oy - o.h / 2, oy - o.h / 2 - q.y - q.h),
        ) + 0.02 * np.hypot(ox - q.x - q.w / 2, oy - q.y - q.h / 2)

    ms = {z for p in pr for z in p[0]}
    mt = {z for p in pr for z in p[1]}
    left = []
    for i, o in enumerate(sp):
        if i in ms:
            continue
        ox = fx(o.x + o.w / 2)
        oy = o.y + o.h / 2 + dy
        mark = o.a <= 300 and o.h <= 55
        main = {z for p in pr[:nb] for z in p[1]}
        c = [
            (dist(o, tp[z], ox, oy) + 8 * (mark and z in main), k, z in main and len(p[1]) == 1)
            for k, p in enumerate(pr)
            for z in p[1]
        ]
        if c and min(c)[0] < 14 + 8 * mark:
            _, k, letter = min(c)
            # a mark that touches a letter would only distort it, and mostly has its color anyway
            # but the small waw and yeh after a heh may be written in one stroke with it
            if not (mark and letter) or (set(o.cols) == {5} and o.w > 18):
                pr[k] = (pr[k][0] + (i,), pr[k][1])
        else:
            left.append(("s", i))
    for j, t in enumerate(tp):
        if j in mt:
            continue
        c = [
            (
                np.hypot(
                    fx(sp[z].x + sp[z].w / 2) - t.x - t.w / 2, sp[z].y + sp[z].h / 2 + dy - t.y - t.h / 2
                ),
                k,
            )
            for k, p in enumerate(pr)
            for z in p[0]
        ]
        if c and min(c)[0] < 45:
            k = min(c)[1]
            pr[k] = (pr[k][0], pr[k][1] + (j,))
        else:
            left.append(("t", j))
    LEFT[:] = left
    return pr, fx, dy


def prof(m, n=64):
    r = cv2.resize(m.astype(np.float32), (n, 48), interpolation=cv2.INTER_AREA)
    y = np.arange(48)[:, None] / 48
    s = r.sum(0) + 1e-3
    i = r > 0.3
    return np.stack(
        [
            np.where(i.any(0), i.argmax(0), 24) / 48,
            np.where(i.any(0), 47 - i[::-1].argmax(0), 24) / 48,
            (r * y).sum(0) / s,
            np.minimum(s / 24, 1),
        ],
        1,
    )


def dtw(a, b):
    A, B = prof(a), prof(b)
    n = len(A)
    c = ((A[:, None] - B[None]) ** 2).sum(-1) + 0.0015 * (
        np.arange(n)[:, None] - np.arange(n)[None]
    ) ** 2 / 16
    D = np.full((n + 1, n + 1), 1e9)
    D[0, 0] = 0
    for i in range(n):
        for j in range(n):
            D[i + 1, j + 1] = c[i, j] + min(D[i, j], D[i, j + 1] + 0.01, D[i + 1, j] + 0.01)
    i = j = n
    p = []
    while i and j:
        p.append((i - 1, j - 1))
        k = np.argmin([D[i - 1, j - 1], D[i - 1, j], D[i, j - 1]])
        i -= k != 2
        j -= k != 1
    p = np.array(p[::-1], float)
    u = np.arange(n)
    v = np.array([p[p[:, 0] == q, 1].mean() for q in u])
    v = cv2.GaussianBlur(v.reshape(1, -1).astype(np.float32), (7, 1), 0).ravel()
    return (u + 0.5) / n, (v + 0.5) / n


def along(m):
    """share of the ink that comes before each pixel when walking the stroke from its right end"""
    h, w = m.shape
    f = max(1, int(np.ceil(max(h, w) / 170)))
    ys, xs = np.nonzero(m)
    q = np.zeros((h // f + 1, w // f + 1), bool)
    q[ys // f, xs // f] = True
    yy, xx = np.nonzero(q)
    idx = -np.ones(q.shape, int)
    idx[yy, xx] = np.arange(len(yy))
    I = []
    J = []
    V = []
    for dy, dx, c in ((0, 1, 1), (1, 0, 1), (1, 1, 1.414), (1, -1, 1.414)):
        y2 = yy + dy
        x2 = xx + dx
        ok = (y2 < q.shape[0]) & (x2 < q.shape[1]) & (x2 >= 0)
        i = np.flatnonzero(ok)
        j = idx[y2[ok], x2[ok]]
        k = j >= 0
        I.append(i[k])
        J.append(j[k])
        V.append(np.full(k.sum(), c))
    # joins between pieces of a merged part: chain them right to left through their closest pixels
    I = np.concatenate(I)
    J = np.concatenate(J)
    V = np.concatenate(V)
    n = len(yy)
    P = np.stack([xx, yy], 1)
    k, c = connected_components(coo_matrix((V, (I, J)), (n, n)), directed=False)
    if k > 1:
        o = sorted(range(k), key=lambda z: -P[c == z, 0].max())
        for a, b in zip(o, o[1:]):
            ia = np.flatnonzero(np.isin(c, o[: o.index(b)]))
            ib = np.flatnonzero(c == b)
            d, i = cKDTree(P[ia]).query(P[ib])
            z = d.argmin()
            I = np.append(I, ia[i[z]])
            J = np.append(J, ib[z])
            V = np.append(V, d[z])
    d = dijkstra(coo_matrix((V, (I, J)), (n, n)), directed=False, indices=int(np.lexsort((-yy, xx))[-1]))
    r = np.empty(n)
    r[np.argsort(d)] = (np.arange(n) + 0.5) / n
    return r[idx[ys // f, xs // f]]


def part(s, t):
    """label image for target part t from multi coloured source part s"""
    asp = t.w / t.h
    u, v = dtw(s.m, t.m)
    k = int(min(260, 110 + 60 * asp))
    ys, xs = np.nonzero(s.m)
    lab = s.lab[ys, xs]
    yy, xx = np.nonzero(t.m)
    P = np.stack([np.interp(xs / s.w, u, v) * asp, ys / s.h], 1)
    Q = np.stack([xx, yy], 1) / t.h
    cols = list(s.cols)
    best = None
    gs = None

    def pieces(m):
        n, _, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
        return sum(st[1:, 4] > max(25, 0.006 * s.a))

    keep = {c: max(1, pieces((s.lab == c) & s.m)) for c in cols}
    solid = pieces(s.m) == 1 and pieces(t.m) == 1
    for wg, be, la in (
        (0, 0.3, 2.5),
        (1.0, 0.3, 2.5),
        (2.0, 0.3, 2.5),
        (0, 0.2, 0.6),
        (1.0, 0.2, 0.6),
        (2.0, 0.2, 0.6),
        (4.0, 0.3, 1.0),
    ):  # weight of the position along the stroke
        if wg and not solid:
            continue
        A, B = P, Q
        if wg:
            if gs is None:
                gs, gt = along(s.m), along(t.m)
            A = np.column_stack([P, gs * asp * wg])
            B = np.column_stack([Q, gt * asp * wg])
        rng = np.random.default_rng(0)
        X = B[rng.choice(len(B), min(k, len(B)), False)]
        Y = A[rng.choice(len(A), min(k, len(A)), False)]
        T = cpd(X, Y, beta=be * (1 + wg / 2), lam=la, it=30)
        d, i = cKDTree(Y).query(A, k=4)
        wt = 1 / (d + 1e-3)
        wt /= wt.sum(1, keepdims=True)
        A2 = A + ((T - Y)[i] * wt[..., None]).sum(1)
        d, i = cKDTree(A2).query(B, k=9)
        lb = np.array(cols)[np.stack([(lab[i] == c).sum(1) for c in cols]).argmax(0)]
        out = np.zeros(t.m.shape, np.uint8)
        out[yy, xx] = lb
        # drop islands: each colour keeps as many pieces as it has in the source
        for c in cols:
            n, l, st, _ = cv2.connectedComponentsWithStats(
                ((out == c) & t.m).astype(np.uint8), connectivity=8
            )
            for z in sorted(range(1, n), key=lambda z: -st[z, 4])[keep[c] :]:
                if st[z, 4] >= 0.25 * max(st[1:, 4]):
                    continue
                q_ = l == z
                ring = cv2.dilate(q_.astype(np.uint8), np.ones((3, 3))) > 0
                nb = out[ring & ~q_ & t.m]
                if len(nb):
                    out[q_] = np.bincount(nb).argmax()
        res = float(np.percentile(d[:, 0], 97))
        dif = float(max(abs((out[t.m] == c).mean() - f) for c, f in s.cols.items()))
        if best is None or dif < best[2] - 0.015:
            best = (out, res, dif, wg + be)
        if best[2] < (0.07 if not wg and be == 0.3 else 0.035):
            break
    if not solid and best[2] > 0.07 and pieces(t.m) == 1:
        # a mark that touches its letter in the image only: try without it
        big = max(parts(np.where(s.m, s.lab, 255).astype(np.uint8), True), key=lambda o: o.a)
        if 0.7 * s.a < big.a < s.a and len(big.cols) > 1:
            alt = part(big, t)
            if alt[2] < best[2] - 0.03:
                best = (*alt, 9)
    return best[:3]


def words(n):
    """the words of a page: (sura, ayah), the word from the API, its glyph boxes"""
    c = sqlite3.connect(f"file:{S}/ayahinfo_1920.db?mode=ro", uri=True)
    R = defaultdict(list)
    for r in c.execute(
        "select sura_number,ayah_number,min_x,max_x,min_y,max_y,line_number from glyphs where page_number=? order by sura_number,ayah_number,position",
        (n,),
    ):
        R[r[:2]].append(r[2:])
    out = []
    for v in json.load(open(f"{S}/api/{n}.json"))["verses"]:
        k = tuple(map(int, v["verse_key"].split(":")))
        b = R[k]
        i = 0
        for x in v["words"]:
            c1 = len(x["code_v1"].replace(" ", ""))
            out.append((k, x, b[i : i + c1]))
            i += c1
        assert i == len(b), (n, k)
    return out


def page(n):
    """ink of the page image, its labels, and how badly each word matched"""
    im = np.array(Image.open(f"{S}/img/{n:03d}.png").convert("RGBA"))[..., 3]
    W = words(n)
    if n > 2:
        return page_(im, W)
    # the first two pages are set in smaller type
    f = 1.25
    big = cv2.resize(im, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    _, out, *r = page_(
        big, [(k, w, [tuple(round(v * f) for v in z[:4]) + tuple(z[4:]) for z in b]) for k, w, b in W]
    )
    return (im, cv2.resize(out, im.shape[::-1], interpolation=cv2.INTER_NEAREST), *r)


PAUSE = "\u06d6\u06d7\u06d8\u06da\u06db"


def page_(im, W):
    ink = im > 110
    fonts = {}
    out = np.zeros(ink.shape, np.uint8)
    flag = []
    N, lab, st, ce = comps(ink)
    # the line above the words of a sajdah is not part of them
    bars = [i + 1 for i in range(N) if st[i][2] > 90 and st[i][3] <= 14]
    if bars:
        N, lab, st, ce = comps(ink & ~np.isin(lab, bars))
    G = []
    # some pause signs have an empty box in ayahinfo: rebuild it from the ink at its height
    for q, (key, w, b) in enumerate(W):
        for i, z in enumerate(b):
            if z[1] - z[0] >= 6 or not len(st):
                continue
            d = (
                np.abs(st[:, 1] - z[2])
                + np.abs(st[:, 1] + st[:, 3] - z[3])
                + np.abs(st[:, 0] + st[:, 2] / 2 - (z[0] + z[1]) / 2) * 0.3
            )
            j = int(d.argmin())
            if d[j] < 30:
                x, y, ww, h = map(int, st[j][:4])
                b[i] = (x - 1, x + ww, y - 1, y + h) + tuple(z[4:])
    for k, (key, w, b) in enumerate(W):
        p = w["v2_page"]
        fonts.setdefault(p, None)
        if fonts[p] is None:
            fonts[p] = Font(p)
        gl = (
            []
            if w["char_type_name"] == "end"
            else [
                None if g is None else NORM[g].astype(np.uint8)
                for g in (fonts[p].word(ch) for ch in w["code_v2"].replace(" ", ""))
            ]
        )
        ink_ = [0 if g is None else int((g != 255).sum()) for g in gl]
        m = int(np.argmax(ink_)) if gl else 0
        # pause signs have a glyph and a box of their own and no colour; keep them out of the word
        if (
            len(gl) == len(b)
            and len(gl) > 1
            and not any(g is not None and ((g != 255) & (g != 0)).any() for i, g in enumerate(gl) if i != m)
        ):
            G.append(([gl[m]], m))
        # or they are part of the word's glyph, last in the text: then only their box is told apart
        elif (
            len(gl) == 1
            and len(b) == 2
            and b[1][3] - b[1][2] < 75
            and b[1][1] - b[1][0] < 130
            and gl[0] is not None
            and w["text_uthmani"][-1] in PAUSE
        ):
            G.append(([gl[0]], 0))
        else:
            G.append(([g for g in gl if g is not None], None))
    bx = [(k if G[k][1] in (None, i) else -1 - k, b) for k, w in enumerate(W) for i, b in enumerate(w[2])]
    boxes = np.array([b[1][:4] for b in bx], float)
    bw = np.array([b[0] for b in bx])
    # letters of neighbouring words that touch on the scan: cut the ink where the word boxes part
    for c in range(N):
        x, y, w, h, a = st[c]
        ix = np.minimum(boxes[:, 1] + 1, x + w) - np.maximum(boxes[:, 0], x)
        iy = np.minimum(boxes[:, 3] + 1, y + h) - np.maximum(boxes[:, 2], y)
        ov = np.clip(ix, 0, None) * np.clip(iy, 0, None) / (w * h)
        if ov.max() >= 0.97 or ov.max() <= 0.05 or a < 800:
            continue
        sub = lab[y : y + h, x : x + w] == c + 1
        yy, xx = np.nonzero(sub)
        cnt = {}
        ins = {}
        for q in np.flatnonzero(ov > 0.05):
            b = boxes[q]
            i = (xx + x >= b[0] - 1) & (xx + x <= b[1] + 1) & (yy + y >= b[2] - 1) & (yy + y <= b[3] + 1)
            ins[bw[q]] = ins.get(bw[q], False) | i
        ks = list(ins)
        I = np.stack([ins[k] for k in ks], 1)
        if len(ks) < 2 or I.sum(1).max() == 0:
            continue
        ex = [(I[:, z] & (I.sum(1) == 1)) for z in range(len(ks))]
        keep = [z for z in range(len(ks)) if ex[z].sum() > 120]
        if len(keep) < 2:
            continue
        P = np.stack([xx, yy], 1)
        D = np.stack([cKDTree(P[ex[z]]).query(P)[0] for z in keep], 1)
        D[~I[:, keep]] += 1000
        who = D.argmin(1)
        for z in range(1, len(keep)):
            m = who == z
            N += 1
            lab[yy[m] + y, xx[m] + x] = N
            st = np.vstack(
                [st, [xx[m].min() + x, yy[m].min() + y, np.ptp(xx[m]) + 1, np.ptp(yy[m]) + 1, m.sum()]]
            )
        m = who == 0
        st[c] = [xx[m].min() + x, yy[m].min() + y, np.ptp(xx[m]) + 1, np.ptp(yy[m]) + 1, m.sum()]
    own = defaultdict(list)
    amb = []
    for c in range(N):
        x, y, w, h, a = st[c]
        ix = np.minimum(boxes[:, 1] + 1, x + w) - np.maximum(boxes[:, 0], x)
        iy = np.minimum(boxes[:, 3] + 1, y + h) - np.maximum(boxes[:, 2], y)
        ov = np.clip(ix, 0, None) * np.clip(iy, 0, None) / (w * h)
        if ov.max() <= 0.3:
            continue
        cand = sorted(set(bw[ov > ov.max() - 0.03]))
        own[cand[0]].append(c + 1) if len(cand) == 1 else amb.append((c + 1, cand))
    base = {k: list(v) for k, v in own.items()}
    WB = {}
    for k_, b in bx:
        q = WB.get(k_, (9e9, 0, 9e9, 0))
        WB[k_] = (min(q[0], b[0]), max(q[1], b[1]), min(q[2], b[2]), max(q[3], b[3]))

    def edges(c, k):
        x, y, w, h, _ = st[c - 1]
        B = WB[k]
        e = (abs(x - B[0]), abs(x + w - B[1]), abs(y - B[2]), abs(y + h - B[3]))
        q = [st[z - 1] for z in base.get(k, [])]
        g = (
            min([abs(z[0] - B[0]) for z in q] or [99]),
            min([abs(z[0] + z[2] - B[1]) for z in q] or [99]),
            min([abs(z[1] - B[2]) for z in q] or [99]),
            min([abs(z[1] + z[3] - B[3]) for z in q] or [99]),
        )
        return sum(u <= 3 and v > 3 for u, v in zip(e, g))

    def gap(c, k):
        x, y, w, h, _ = st[c - 1]
        g = [
            np.hypot(max(0, X - x - w, x - X - WW), max(0, Y - y - h, y - Y - H))
            for X, Y, WW, H, _ in (st[q - 1] for q in base.get(k, []))
        ]
        return min(g) if g else 0

    # ink inside two overlapping word boxes: boxes are tight, so ink that alone reaches an edge of one belongs there
    rest = []
    for c, cand in sorted(amb, key=lambda q: -st[q[0] - 1][4]):
        e = [edges(c, k) for k in cand]
        o = sorted(e, reverse=True)
        if o[0] > o[1]:
            k = cand[e.index(o[0])]
            own[k].append(c)
            base.setdefault(k, []).append(c)
        else:
            rest.append((c, cand))
    for c, cand in rest:
        own[min(cand, key=lambda k: gap(c, k))].append(c)
    # the cap of an alif wasl reaches into the box of the word before: it goes with its stem
    who = {c: k for k, v in own.items() for c in v}
    for k, (key, w, b) in enumerate(W):
        if "ٱ" not in w["text_uthmani"][:4] or not own.get(k):
            continue
        z = [st[c - 1] for c in own[k] if st[c - 1][2] < 48 and 46 < st[c - 1][3] < 130]
        if not z:
            continue
        x, y, w_, h, _ = max(z, key=lambda z: z[0])
        above = [
            c
            for c in who
            if 200 < st[c - 1][4] < 1100
            and 25 < st[c - 1][2] < 75
            and st[c - 1][3] < 55
            and -12 < y - (st[c - 1][1] + st[c - 1][3]) < 14
            and abs(st[c - 1][0] + st[c - 1][2] / 2 - x - w_ * 0.4) < 26
        ]
        if len(above) == 1 and who[above[0]] != k:
            own[who[above[0]]].remove(above[0])
            own[k].append(above[0])

    def line(gs, gapx=12):
        if len(gs) == 1:
            return gs[0]
        h = max(g.shape[0] for g in gs)
        big = np.full((h, sum(g.shape[1] + gapx for g in gs)), 255, np.uint8)
        x = big.shape[1]
        for g in gs:
            x -= g.shape[1] + gapx
            big[: g.shape[0], x : x + g.shape[1]] = g
        return big

    def alif_missing(k):
        if (
            not W[k][1]["text_uthmani"].startswith("ٱ")
            or k == 0
            or not W[k][2]
            or not W[k - 1][2]
            or W[k][2][0][4] != W[k - 1][2][0][4]
            or W[k - 1][1]["char_type_name"] == "end"
        ):
            return False
        q = [st[c - 1] for c in own.get(k, []) if st[c - 1][3] > 46 or st[c - 1][4] > 600]
        if not q:
            return True
        z = max(q, key=lambda z: z[0] + z[2])
        return not (z[2] < 48 and z[3] > 46)

    done = {}
    units = []
    for k in range(len(W)):
        if alif_missing(k):
            units[-1].append(k)
        else:
            units.append([k])
    for U_ in units:
        k = U_[-1]
        w = W[k][1]
        b = W[k][2]
        if w["char_type_name"] == "end" or not b:
            continue
        txt = " ".join(W[q][1]["text_uthmani"] for q in U_)
        gl = [g for q in U_ for g in G[q][0]]
        if not any(((g != 255) & (g != 0)).any() for g in gl):
            continue
        sel = [c for q in U_ for c in own.get(q, [])]
        if not sel:
            flag.append((9.0, k, txt, "noink"))
            continue
        big = line(gl)
        x0 = min(st[c - 1][0] for c in sel)
        y0 = min(st[c - 1][1] for c in sel)
        x1 = max(st[c - 1][0] + st[c - 1][2] for c in sel)
        y1 = max(st[c - 1][1] + st[c - 1][3] for c in sel)
        tgt = np.isin(lab[y0:y1, x0:x1], sel)
        sp = parts(big, True)
        tp = parts(tgt, False)
        if len(U_) == 1 and len(b) == 2 and G[k][1] == 0 and len(w["code_v2"].replace(" ", "")) == 1:
            pc = [c for c in own.get(-1 - k, [])]
            if pc:
                # leave the pause sign out of the source as well
                X0 = min(st[c - 1][0] for c in pc)
                Y0 = min(st[c - 1][1] for c in pc)
                X1 = max(st[c - 1][0] + st[c - 1][2] for c in pc)
                Y1 = max(st[c - 1][1] + st[c - 1][3] for c in pc)
                pz = parts(np.isin(lab[Y0:Y1, X0:X1], pc), False)
                pz = max(pz, key=lambda o: o.a) if pz else None
                cz = [
                    (shape(o, pz) + 0.004 * o.y, i)
                    for i, o in enumerate(sp)
                    if set(o.cols) == {0} and pz and o.a < max(z.a for z in sp)
                ]
                if cz and min(cz)[0] < 1.6:
                    sp.pop(min(cz)[1])
        want = np.zeros(16)
        for z in sp:
            for c, f in z.cols.items():
                want[c] += f * z.a
        want /= want.sum()
        tries = []
        for cfg in CONFIGS:
            CFG[:] = cfg
            pr, fx, dy = match(sp, tp, 1.25, None, None)
            o = np.zeros(tgt.shape, np.uint8)
            worst = 0
            why = ""
            for a, b_ in pr:
                s, t = union([sp[z] for z in a]), union([tp[z] for z in b_])
                r = o[t.y : t.y + t.h, t.x : t.x + t.w]
                big = t.a > 600
                q = 0
                if not any(s.cols):
                    continue
                top = max(s.cols, key=s.cols.get)
                if len(s.cols) == 1 or (len(a) == 1 and s.a < 500 and s.h < 55 and s.cols[top] > 0.55):
                    r[t.m] = top
                else:
                    L, res, dif = part(s, t)
                    r[t.m] = L[t.m]
                    q = max(res, dif * 2 if dif > 0.07 else 0)
                q = max(q, (shape(s, t) - 0.35) * (0.5 if big else 0.25))
                if q > worst:
                    worst = q
                    why = f"{a}->{b_}"
            for sd, i in LEFT:
                if sd == "s" and any(sp[i].cols):
                    worst = max(worst, 1.0)
                    why += " S?"
                if sd == "t" and any(c for s in sp for c in s.cols):
                    worst = max(worst, 0.5)
                    why += " T?"
            got = np.bincount(o[tgt], minlength=16)[:16] / tgt.sum()
            lost = ((want > 0.02) & (got < 0.25 * want))[1:].any() | ((got > 0.02) & (want < 0.25 * got))[
                1:
            ].any()
            tries.append((np.abs(want - got).sum() / 2 + 0.5 * bool(lost), len(tries), o, worst, why))
            if len(tries) == 1 and tries[0][0] < 0.12:
                break  # the usual case
        CFG[:] = CONFIGS[0]
        b0 = min(tries, key=lambda z: z[:2])
        b0 = tries[0] if b0[0] > tries[0][0] - 0.03 else b0
        o, worst, why = b0[2:]
        worst = max(worst, b0[0])
        out[y0:y1, x0:x1][tgt] = o[tgt]
        flag.append((round(float(worst), 3), k, txt, why))
    return im, out, flag, W, fonts


def label(n):
    im, out, flag, W, _ = page(n)
    cv2.imwrite(f"{S}/labels/{n}.png", out)
    return n, flag


if __name__ == "__main__":
    if len(sys.argv) > 1:
        n = int(sys.argv[1])
        im, out, flag, *_ = page(n)
        Image.fromarray(paint(im, out)).save(f"preview{n}.png")
        print(*sorted(flag, reverse=True)[:10], sep="\n")
    else:
        with Pool() as p:
            R = dict(p.imap_unordered(label, range(1, 605)))
        with open(f"{S}/flags.json", "w") as f:
            json.dump(R, f, ensure_ascii=False)
