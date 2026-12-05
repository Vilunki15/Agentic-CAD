"""Organic perforated plates: rounded outline and Voronoi-cell holes (STEP-ready).

The outline is a polygon whose corners are rounded into exact arcs. The holes are Voronoi
cells with a rib left between them. The cell corners are softened with a smooth min, so the
rib joints swell like bone. The hole edges are traced from a distance field with marching
squares and fitted as periodic B-splines: the STEP gets one surface per hole, not a mesh.

    from organic import Outline, perforated_plate, dist_to_segment

The plate lies in the XY plane and its thickness grows to +z, i.e. it is already in print
orientation.
"""
import math

import cadquery as cq
import numpy as np


class Outline:
    """Rounded polygon. vertices = [(x, y, r), ...]; r > 0 rounds the corner (convex or
    concave), r = 0 leaves it sharp."""

    def __init__(self, vertices):
        n = len(vertices)
        corners = [self._corner(vertices[i - 1], vertices[i], vertices[(i + 1) % n]) for i in range(n)]
        for i in range(n):
            end, start = corners[i][-1], corners[(i + 1) % n][0]
            length = math.dist(vertices[i][:2], vertices[(i + 1) % n][:2])
            if math.dist(vertices[i][:2], end) + math.dist(start, vertices[(i + 1) % n][:2]) > length + 1e-9:
                raise ValueError(f"the roundings do not fit between vertices {i} and {(i + 1) % n}")
        self.segments = []
        for i in range(n):
            if len(corners[i]) == 3:
                self.segments.append(("arc", *corners[i]))
            nxt = corners[(i + 1) % n][0]
            if math.dist(corners[i][-1], nxt) > 1e-9:
                self.segments.append(("line", corners[i][-1], nxt))

    @staticmethod
    def _corner(prev, vertex, nxt):
        """Rounding arc of a corner (start, middle, end), or just the vertex if r = 0."""
        x, y, r = vertex
        if r <= 0:
            return [(x, y)]
        V = np.array([x, y], float)
        d1 = np.array(prev[:2], float) - V
        d2 = np.array(nxt[:2], float) - V
        d1, d2 = d1 / np.linalg.norm(d1), d2 / np.linalg.norm(d2)
        half = math.acos(float(np.clip(d1 @ d2, -1, 1))) / 2
        t1 = V + d1 * r / math.tan(half)
        t2 = V + d2 * r / math.tan(half)
        bisector = (d1 + d2) / np.linalg.norm(d1 + d2)
        mid = V + bisector * r / math.sin(half) - bisector * r
        return [tuple(t1), tuple(mid), tuple(t2)]

    def wire(self):
        edges = []
        for seg in self.segments:
            p = [cq.Vector(x, y, 0) for x, y in seg[1:]]
            edges.append(cq.Edge.makeThreePointArc(*p) if seg[0] == "arc" else cq.Edge.makeLine(*p))
        return cq.Wire.assembleEdges(edges)

    def points(self, step=0.5):
        """Dense closed polyline (arcs subdivided), the last point is not repeated."""
        pts = []
        for seg in self.segments:
            if seg[0] == "line":
                pts.append(seg[1])
                continue
            a, m, b = (np.array(p) for p in seg[1:])
            c, r = _circle3(a, m, b)
            k1, km, k2 = (math.atan2(*(p - c)[::-1]) for p in (a, m, b))
            sweep = (k2 - k1) % (2 * math.pi)
            if (km - k1) % (2 * math.pi) > sweep:
                sweep -= 2 * math.pi
            n = max(2, math.ceil(abs(sweep) * r / step))
            pts += [tuple(c + r * np.array([math.cos(k1 + sweep * i / n), math.sin(k1 + sweep * i / n)]))
                    for i in range(n)]
        return np.array(pts)

    def distance(self, P):
        pts = self.points()
        d = np.full(len(P), np.inf)
        for a, b in zip(pts, np.roll(pts, -1, axis=0)):
            d = np.minimum(d, dist_to_segment(P, a, b))
        return d

    def inside(self, P):
        pts = self.points()
        x, y = P[:, 0], P[:, 1]
        inside = np.zeros(len(P), bool)
        for (x1, y1), (x2, y2) in zip(pts, np.roll(pts, -1, axis=0)):
            if y1 == y2:
                continue
            crosses = (y1 > y) != (y2 > y)
            inside ^= crosses & (x < x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        return inside


def _circle3(a, b, c):
    """Centre and radius of the circle through three points."""
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    ux = ((a @ a) * (b[1] - c[1]) + (b @ b) * (c[1] - a[1]) + (c @ c) * (a[1] - b[1])) / d
    uy = ((a @ a) * (c[0] - b[0]) + (b @ b) * (a[0] - c[0]) + (c @ c) * (b[0] - a[0])) / d
    centre = np.array([ux, uy])
    return centre, float(np.linalg.norm(a - centre))


def dist_to_segment(P, a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def dist_to_rect(P, x0, x1, y0, y1):
    dx = np.maximum(np.maximum(x0 - P[:, 0], P[:, 0] - x1), 0)
    dy = np.maximum(np.maximum(y0 - P[:, 1], P[:, 1] - y1), 0)
    return np.hypot(dx, dy)


def smin(a, b, k):
    """Polynomial smooth min: rounds the junction of two fields over a width of about k."""
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k / 4


def lloyd(P, n, density=None, seed=1, rounds=60, fixed=np.empty((0, 2))):
    """Centroidal Voronoi division of the points P into n cells. density(P) > 1 makes cells
    smaller. fixed: centres that stay in place but push the other cells away."""
    weight = np.ones(len(P)) if density is None else density(P)
    free = P[np.random.default_rng(seed).choice(len(P), n, replace=False)].copy()
    for _ in range(rounds):
        nearest = ((P[:, None, :] - np.r_[free, fixed][None]) ** 2).sum(-1).argmin(1)
        for k in range(n):
            m = nearest == k
            if m.any():
                free[k] = (P[m] * weight[m, None]).sum(0) / weight[m].sum()
    return free


def hole_field(P, centers, rib, limit, rounding, solid=None):
    """> 0 inside a hole. rib: rib width (number or value per point). limit: distance to the
    edge of the allowed area (> 0 inside); the holes are rounded against it too.
    solid: boolean per centre, true = the cell stays solid."""
    D = np.linalg.norm(P[:, None, :] - centers[None], axis=2)
    nearest = D.argmin(1)
    rows = np.arange(len(P))
    gaps = np.linalg.norm(centers[:, None] - centers[None], axis=2)
    with np.errstate(divide="ignore", invalid="ignore"):
        to_cell_edge = (D ** 2 - D[rows, nearest][:, None] ** 2) / (2 * gaps[nearest])
    to_cell_edge[rows, nearest] = np.inf
    values = np.sort(np.c_[to_cell_edge - np.reshape(rib, (-1, 1)) / 2, limit], axis=1)[:, :4]
    H = values[:, 0]
    for j in range(1, values.shape[1]):
        H = smin(H, values[:, j], rounding)
    if solid is not None:
        H[solid[nearest]] = -1.0
    return H


# Marching squares: cell corners 1 = bottom left, 2 = bottom right, 4 = top right, 8 = top left.
# Edges: B = bottom, R = right, T = top, L = left. Saddles 5 and 10 are resolved by the mean.
_SEGMENTS = {1: ["LB"], 2: ["BR"], 3: ["LR"], 4: ["RT"], 6: ["BT"], 7: ["LT"], 8: ["TL"], 9: ["BT"],
             11: ["RT"], 12: ["LR"], 13: ["BR"], 14: ["LB"]}
_SADDLES = {(5, True): ["BR", "TL"], (5, False): ["LB", "RT"],
            (10, True): ["LB", "RT"], (10, False): ["BR", "TL"]}


def contours(F, x0, y0, h):
    """Closed curves F = 0 on the grid F[j, i] = F(x0 + i h, y0 + j h). The area F > 0 must
    not touch the grid border."""
    F = np.where(F == 0, 1e-12, F)
    ny, nx = F.shape
    s = F > 0
    case = s[:-1, :-1] * 1 + s[:-1, 1:] * 2 + s[1:, 1:] * 4 + s[1:, :-1] * 8
    centre = (F[:-1, :-1] + F[:-1, 1:] + F[1:, 1:] + F[1:, :-1]) > 0

    def key(j, i, edge):
        return {"B": (j * nx + i) * 2, "T": ((j + 1) * nx + i) * 2,
                "L": (j * nx + i) * 2 + 1, "R": (j * nx + i + 1) * 2 + 1}[edge]

    neighbours = {}
    for j, i in zip(*np.nonzero((case > 0) & (case < 15))):
        t = int(case[j, i])
        for seg in _SADDLES.get((t, bool(centre[j, i])), _SEGMENTS.get(t, [])):
            p, q = key(j, i, seg[0]), key(j, i, seg[1])
            neighbours.setdefault(p, []).append(q)
            neighbours.setdefault(q, []).append(p)

    def point(k):
        node, vertical = divmod(k, 2)
        j, i = divmod(node, nx)
        f1 = F[j, i]
        f2 = F[j + 1, i] if vertical else F[j, i + 1]
        t = f1 / (f1 - f2)
        return (x0 + i * h, y0 + (j + t) * h) if vertical else (x0 + (i + t) * h, y0 + j * h)

    curves, seen = [], set()
    for start in neighbours:
        if start in seen:
            continue
        curve, prev, now = [], None, start
        while now not in seen:
            seen.add(now)
            curve.append(point(now))
            a, b = neighbours[now]
            prev, now = now, (b if a == prev else a)
        curves.append(np.array(curve))
    return curves


def polygon_area(pts):
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def spline_wire(pts, step=0.8):
    """Closed polyline -> periodic B-spline sampled at even spacing."""
    closed = np.r_[pts, pts[:1]]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))]
    n = max(12, round(s[-1] / step))
    t = np.linspace(0, s[-1], n, endpoint=False)
    x, y = np.interp(t, s, closed[:, 0]), np.interp(t, s, closed[:, 1])
    edge = cq.Edge.makeSpline([cq.Vector(a, b, 0) for a, b in zip(x, y)], periodic=True)
    return cq.Wire.assembleEdges([edge])


def perforated_plate(outline, thickness, limit, rib, cells, rounding, density=None, seed=1,
                     solid_cells=(), grid=0.25, min_hole=30.0, stretch=(1.0, 1.0), centers=None):
    """A plate in the shape of `outline` with `cells` organic holes.

    limit(P, d)  -> distance to the edge of the area where holes are allowed (> 0 allowed);
                    d is the point's distance to the outline. Use it for edge bands and
                    solid areas.
    rib          rib width: a number or rib(P).
    rounding     rounding of the rib joints (smooth-min width).
    density(P)   cell density for the Lloyd division (> 1 smaller cells).
    solid_cells  fixed cell centres [(x, y), ...] whose cell stays solid. A limit alone is not
                 enough e.g. around a notch: the neighbouring hole would wrap around the
                 solid area and leave thin slivers against the edge band.
    min_hole     holes smaller than this (mm²) are dropped, they would print as a slit.
    stretch      (sx, sy): the cells are computed in the coordinates (x / sx, y / sy), so the
                 holes stretch sx and sy times and the ribs in that direction widen in the
                 same ratio. In a plate printed upright (y up) sy = 1.5-2 steepens the hole
                 roofs so they print without supports.
    centers      hole centres [(x, y), ...] instead of the Lloyd division (cells and density
                 are then unused). E.g. a diamond lattice (x, y) = (i w, j w sy), i + j even,
                 gives diamond holes whose edges are at atan(sy) (sy = 1 -> 45°): a random
                 division often leaves horizontal ribs that need supports when printed
                 upright.
    """
    pts = outline.points()
    x0, y0 = pts.min(0) - 2
    x1, y1 = pts.max(0) + 2
    xs, ys = np.arange(x0, x1, grid), np.arange(y0, y1, grid)
    X, Y = np.meshgrid(xs, ys)
    P = np.c_[X.ravel(), Y.ravel()]
    inside = outline.inside(P)
    Ps = P[inside]
    allowed = limit(Ps, outline.distance(Ps))
    S = np.asarray(stretch, float)
    fixed = np.reshape(np.asarray(solid_cells, float), (-1, 2)) / S
    weight = None if density is None else (lambda Q: density(Q * S))
    if centers is None:
        centers = lloyd(Ps[allowed > 0][::3] / S, cells, weight, seed, fixed=fixed)
    else:
        centers = np.reshape(np.asarray(centers, float), (-1, 2)) / S
    solid = np.r_[np.zeros(len(centers), bool), np.ones(len(fixed), bool)]
    width = rib(Ps) if callable(rib) else rib
    H = np.full(len(P), -1.0)
    H[inside] = hole_field(Ps / S, np.r_[centers, fixed], width, allowed, rounding, solid)
    holes = [k for k in contours(H.reshape(X.shape), xs[0], ys[0], grid) if polygon_area(k) >= min_hole]
    face = cq.Face.makeFromWires(outline.wire(), [spline_wire(k) for k in holes])
    return cq.Workplane("XY").newObject([cq.Solid.extrudeLinear(face, cq.Vector(0, 0, thickness))])
