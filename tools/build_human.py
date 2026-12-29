"""Builds the player model (HUMAN_META / HUMAN_B64 in server.py) from MakeHuman's CC0 base mesh.

    python tools/build_human.py <folder with the MakeHuman files> <output .js file>

Files needed, from github.com/makehumancommunity/makehuman (makehuman/data, assets are CC0):
  3dobjs/base.obj, rigs/default.mhskel, rigs/default_weights.mhw and from targets/macrodetails the caucasian-, african-
  and asian-male-young targets plus universal-male-young-maxmuscle-averageweight.
Needs: pip install numpy fast-simplification
"""
import base64, json, os, sys
import numpy as np
import fast_simplification

SRC, OUT = sys.argv[1], sys.argv[2]
def path(n): return os.path.join(SRC, n)

# ---------------------------------------------------------------- read
V, F, FG, g = [], [], [], None
for line in open(path("base.obj")):
    t = line.split()
    if not t: continue
    if t[0] == "v": V.append([float(x) for x in t[1:4]])
    elif t[0] == "g": g = t[1]
    elif t[0] == "f":
        i = [int(x.split("/")[0]) - 1 for x in t[1:]]
        for k in range(1, len(i) - 1): F.append([i[0], i[k], i[k + 1]]); FG.append(g)
V0, F, FG = np.array(V), np.array(F), np.array(FG)
def target(n):
    d = np.zeros_like(V0)
    for line in open(path(n)):
        t = line.split()
        if len(t) == 4 and t[0] != "#": d[int(t[0])] = [float(x) for x in t[1:]]
    return d
ETH = [target(n + "-male-young.target") for n in ("caucasian", "african", "asian")]
V = V0 + sum(ETH) / 3 + 0.4 * target("universal-male-young-maxmuscle-averageweight.target")

skel = json.load(open(path("default.mhskel")))
def joint(bone, end="head"): return V[skel["joints"][skel["bones"][bone][end]]].mean(0)
NAMES = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head"]
PAR = {"Hips": None, "Spine": "Hips", "Spine1": "Spine", "Spine2": "Spine1", "Neck": "Spine2", "Head": "Neck"}
POS = {"Hips": joint("root"), "Spine": joint("spine04"), "Spine1": joint("spine03"), "Spine2": joint("spine02"), "Neck": joint("neck01"), "Head": joint("head")}
for s, S in (("L", "Left"), ("R", "Right")):
    for n, p, j in (("Shoulder", "Spine2", "clavicle"), ("Arm", "Shoulder", "upperarm01"), ("ForeArm", "Arm", "lowerarm01"), ("Hand", "ForeArm", "wrist"),
                    ("HandMiddle1", "Hand", "finger3-1"), ("UpLeg", "Hips", "upperleg01"), ("Leg", "UpLeg", "lowerleg01"), ("Foot", "Leg", "foot"), ("ToeBase", "Foot", "toe1-1")):
        NAMES.append(S + n); PAR[S + n] = p if p in ("Spine2", "Hips") else S + p; POS[S + n] = joint(j + "." + s)
def ours(b):
    S = "Left" if b.endswith(".L") else "Right"; n = b.split(".")[0]
    if n in ("root", "pelvis", "spine05"): return "Hips"
    if n == "spine04": return "Spine"
    if n == "spine03": return "Spine1"
    if n in ("spine02", "spine01", "breast"): return "Spine2"
    if n.startswith("neck"): return "Neck"
    for a, z in (("clavicle", "Shoulder"), ("shoulder01", "Shoulder"), ("upperarm", "Arm"), ("lowerarm", "ForeArm"), ("wrist", "Hand"), ("metacarpal", "Hand"), ("finger", "Hand"),
                 ("upperleg", "UpLeg"), ("lowerleg", "Leg"), ("foot", "Foot"), ("toe", "ToeBase")):
        if n.startswith(a): return S + z
    return "Head"
W = np.zeros((len(V), len(NAMES))); RAW = json.load(open(path("default_weights.mhw")))["weights"]
for b, l in RAW.items():
    a = np.array(l); np.add.at(W[:, NAMES.index(ours(b))], a[:, 0].astype(int), a[:, 1])
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------------------------------------------------------------- straighten the limbs, so every bone rests without a turn
def unit(v): return v / np.linalg.norm(v)
def axis_angle(k, a):
    k = unit(k); K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K
def between(a, b):
    a, b = unit(a), unit(b); c = np.cross(a, b)
    return np.eye(3) if np.linalg.norm(c) < 1e-9 else axis_angle(c, np.arccos(np.clip(a @ b, -1, 1)))
R = {n: np.eye(3) for n in NAMES}; NEW = dict(POS)
for S in ("Left", "Right"):
    a, f, h, m = (POS[S + x] for x in ("Arm", "ForeArm", "Hand", "HandMiddle1")); d = unit(f - a)
    R[S + "ForeArm"] = between(h - f, d); NEW[S + "Hand"] = f + d * np.linalg.norm(h - f)
    R[S + "Hand"] = R[S + "HandMiddle1"] = between(m - h, d); NEW[S + "HandMiddle1"] = NEW[S + "Hand"] + d * np.linalg.norm(m - h)
    u, k, q, t = (POS[S + x] for x in ("UpLeg", "Leg", "Foot", "ToeBase")); D = np.array([0, -1.0, 0])
    R[S + "UpLeg"] = between(k - u, D); NEW[S + "Leg"] = u + D * np.linalg.norm(k - u)
    R[S + "Leg"] = between(q - k, D); NEW[S + "Foot"] = NEW[S + "Leg"] + D * np.linalg.norm(q - k)
    flat = (t - q) * [1, 0, 1]; r = between(flat, np.array([0.12 if S == "Left" else -0.12, 0, 1.0])); R[S + "Foot"] = R[S + "ToeBase"] = r
    NEW[S + "ToeBase"] = NEW[S + "Foot"] + r @ (t - q)
def bake(P): return sum(W[:, [i]] * ((P - POS[n]) @ R[n].T + NEW[n]) for i, n in enumerate(NAMES))
RELAXED0 = bake(V); FACES = [bake(V - sum(ETH) / 3 + e) - RELAXED0 for e in ETH]

def fist(P, bends, thumb):
    """curl the fingers: one more skinning pass over the finger bones"""
    P = P.copy()
    for s, S in (("L", "Left"), ("R", "Right")):
        J = lambda b, e="head": (joint(b + "." + s, e) - POS[S + "Hand"]) @ R[S + "Hand"].T + NEW[S + "Hand"]
        d = unit(J("finger3-1") - NEW[S + "Hand"]); n = np.cross(J("finger5-1") - J("finger2-1"), d); n = unit(n if n[1] < 0 else -n)     # n: out of the palm
        for f in range(1, 6):
            T = np.eye(4)
            for k in range(1, 4):
                b = "finger%d-%d" % (f, k); c = J(b); e = J(b, "tail"); fd = unit(e - c)
                r = axis_angle(np.cross(fd, n), np.radians((thumb if f == 1 else bends)[k - 1]))
                M = np.eye(4); M[:3, :3] = r; M[:3, 3] = c - r @ c; T = T @ M
                l = np.array(RAW[b + "." + s]); i = l[:, 0].astype(int); w = l[:, 1:2]
                src = RELAXED0[i]; P[i] += w * (src @ T[:3, :3].T + T[:3, 3] - src)
    return P
RELAXED, GRIP = fist(RELAXED0, (22, 30, 20), (6, 10, 8)), fist(RELAXED0, (62, 85, 45), (24, 30, 30))

# ---------------------------------------------------------------- parts
def normals(P, T):
    n = np.zeros_like(P); c = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    for k in range(3): np.add.at(n, T[:, k], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
def smooth(P, T, n, k=0.5, keep=None):
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); e = np.unique(np.concatenate([e, e[:, ::-1]]), axis=0); P = P.copy()
    for _ in range(n):
        s = np.zeros_like(P); c = np.zeros(len(P)); np.add.at(s, e[:, 0], P[e[:, 1]]); np.add.at(c, e[:, 0], 1); u = c > 0
        q = P.copy(); q[u] += k * (s[u] / c[u, None] - P[u])
        if keep is not None: q[keep] = P[keep]
        P = q
    return P
def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def pick(group, test, P): T = F[FG == group]; return T[test(P[T].mean(1), T)]
wt = lambda *n: W[:, [NAMES.index(x) for x in n]].sum(1)
ARMS = wt("LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand"); LEGS = wt("LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase")
def along(P, S):                                          # 0 at the shoulder, 1 at the elbow, 2 at the wrist
    a, f = NEW[S + "Arm"], NEW[S + "ForeArm"]; d = f - a; return (P - a) @ d / (d @ d)
def arm_t(P): return np.where(P[:, 0] > 0, along(P, "Left"), along(P, "Right"))
WAIST = NEW["Spine"][1] + 0.05; NECK = NEW["Neck"]
collar = lambda P: NECK[1] + 0.28 - 0.42 * (P[:, 2] - NECK[2])      # the neck opening: lower at the front
arm_part = ARMS > 0.5

TIGHT = RELAXED.copy(); tt = F[FG == "helper-tights"]; TIGHT = smooth(TIGHT, tt, 4)
N = normals(TIGHT, tt)
# shirt
t = arm_t(TIGHT); out = 0.13 + 0.05 * step(NEW["Spine2"][1], WAIST, TIGHT[:, 1])
shirt = TIGHT + N * out[:, None]
for S, sg in (("Left", 1), ("Right", -1)):
    a = NEW[S + "Arm"]; d = unit(NEW[S + "ForeArm"] - a); m = (TIGHT[:, 0] * sg > 0) & arm_part; ax = a + ((shirt - a) @ d)[:, None] * d
    shirt[m] = (ax + (shirt - ax) * (1 + 0.32 * step(0.1, 0.75, t))[:, None])[m]                         # loose sleeve
shirtT = pick("helper-tights", lambda c, T: (c[:, 1] > WAIST - 0.35) & (c[:, 1] < collar(c)) & ~((arm_t(c) > 0.74) & arm_part[T].any(1)) & (LEGS[T].max(1) < 0.1), RELAXED)
hand_low = lambda c, T: (wt("LeftHand", "RightHand", "LeftForeArm", "RightForeArm")[T].max(1) < 0.75)
shirtT = shirtT[hand_low(None, shirtT)]; shirt = smooth(shirt, shirtT, 2)
sv0 = np.unique(shirtT); body_v = sv0[~arm_part[sv0]]; shirt[body_v, 1] = np.maximum(shirt[body_v, 1], WAIST - 0.12)      # straight hem
for S, sg in (("Left", 1), ("Right", -1)):                                                                            # straight cuffs
    a = NEW[S + "Arm"]; f = NEW[S + "ForeArm"] - a; m = np.zeros(len(shirt), bool); m[sv0] = True; m &= arm_part & (RELAXED[:, 0] * sg > 0)
    shirt[m] -= np.maximum(0, ((shirt - a) @ f / (f @ f))[m] - 0.7)[:, None] * f
def rim_loop(T):
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1); ue, ct = np.unique(e, axis=0, return_counts=True); return np.unique(ue[ct == 1])
# a polo collar round the neck opening: new points that borrow the weights of the shirt's edge
nk = rim_loop(shirtT); nk = nk[(shirt[nk, 1] > NECK[1] - 0.9) & ~arm_part[nk] & (np.abs(shirt[nk, 0]) < 1.1)]; nc = shirt[nk].mean(0)
ang = np.arctan2(shirt[nk, 0], shirt[nk, 2] - nc[2]); bins = np.linspace(-np.pi, np.pi, 25)[:-1]; rows3 = []; bw = []
rad = np.linalg.norm((shirt[nk] - nc)[:, [0, 2]], axis=1)
for b in bins:
    k = np.exp(-((ang - b + np.pi) % (2 * np.pi) - np.pi) ** 2 / 0.05); k /= k.sum(); y = k @ shirt[nk, 1]; r = k @ rad; d = np.array([np.sin(b), 0, np.cos(b)]); c0 = np.array([0, y, nc[2]]); bw.append(k @ W[nk])
    front = np.exp(-(b / 0.35) ** 2)
    rows3.append([c0 + d * (r - 0.1) + [0, 0.05, 0], c0 + d * (r - 0.09) + [0, 0.12, 0], c0 + d * (r + 0.0) + [0, 0.08, 0], c0 + d * (r + 0.13) + [0, -0.12 - 0.1 * front, 0]])
rows3 = np.array(rows3).transpose(1, 0, 2); n1 = len(RELAXED); colP = rows3.reshape(-1, 3); m24 = len(bins); colT = []
for i in range(3):
    for j in range(m24):
        if j == m24 // 2 - 1 and False: continue
        q = n1 + i * m24 + j; u = n1 + i * m24 + (j + 1) % m24; colT += [[q, u, q + m24], [u, u + m24, q + m24]]
colT = np.array(colT)
grow = lambda A, B: np.concatenate([A, B]); ARMX = np.zeros(len(colP), bool)
W = grow(W, np.tile(np.array(bw), (4, 1))); shirt = grow(shirt, colP); RELAXED = grow(RELAXED, colP); GRIP = grow(GRIP, colP); FACES = [grow(x, colP * 0) for x in FACES]; TIGHT = grow(TIGHT, colP); N = grow(N, colP * 0)
arm_part = grow(arm_part, ARMX); ARMS = grow(ARMS, np.zeros(len(colP))); LEGS = grow(LEGS, np.zeros(len(colP)))
cn = normals(shirt, colT); 
if ((cn[n1 + 3 * m24:] * (colP[3 * m24:] - nc))[:, [0, 2]].sum()) < 0: colT = colT[:, ::-1]
# trousers
tro = TIGHT + N * 0.12
for S, sg in (("Left", 1), ("Right", -1)):
    h = NEW[S + "UpLeg"]; q = NEW[S + "Foot"]; m = TIGHT[:, 0] * sg > 0.0; low = step(NEW[S + "Leg"][1] + 1.5, q[1], TIGHT[:, 1]); dx = tro - [q[0], 0, q[2]]; r = np.linalg.norm(dx[:, [0, 2]], axis=1)
    want = np.maximum(r, 0.86 - 0.04 * low); k = 1 + (want / np.maximum(r, 1e-6) - 1) * low; kk = m & (low > 0)
    tro[kk, 0] = (q[0] + dx[:, 0] * k)[kk]; tro[kk, 2] = (q[2] - 0.05 + dx[:, 2] * k)[kk]
ANK = NEW["LeftFoot"][1]
troT = pick("helper-tights", lambda c, T: (c[:, 1] < WAIST + 0.12) & (c[:, 1] > ANK - 0.12) & ~arm_part[T].any(1), RELAXED); tro = smooth(tro, troT, 2); tv = np.unique(troT); tro[tv, 1] = np.maximum(tro[tv, 1], ANK - 0.02)
# shoes
shoeT = pick("helper-tights", lambda c, T: (c[:, 1] < ANK + 0.35) & ~arm_part[T].any(1), RELAXED)
sv = np.unique(shoeT); shoe = smooth(RELAXED, shoeT, 16); shoe += normals(shoe, shoeT) * 0.2
base = shoe[sv, 1].min(); low = shoe[:, 1] < base + 0.3; shoe[low, 1] = base - 0.06
# skin: head and neck, bare arms and hands
mouth = lambda c: (abs(c[:, 0]) < 0.42) & (c[:, 1] > 6.2) & (c[:, 1] < 6.95) & (c[:, 2] < 1.18) & (c[:, 2] > 0.1) & (c[:, 1] > NEW["Head"][1] - 0.6)
headT = pick("body", lambda c, T: (c[:, 1] > collar(c) - 0.35) & ~arm_part[T].any(1), RELAXED)
armT = pick("body", lambda c, T: arm_part[T].all(1) & (arm_t(c) > 0.55), RELAXED)
eyeT = F[(FG == "helper-l-eye") | (FG == "helper-r-eye")]

# hair, beard and cap: thin shells grown from the head, they ride on the head bone
HV = np.unique(headT); hn = normals(RELAXED, headT); eyeY = RELAXED[np.unique(eyeT)][:, 1].mean(); eyeZ = RELAXED[np.unique(eyeT)][:, 2].max(); top = RELAXED[HV, 1].max(); H = top - eyeY
cen = np.array([0, eyeY + 0.25, NEW["Head"][2] + 0.0]); hz = RELAXED[HV][RELAXED[HV, 1] > eyeY + 0.3]; cen[2] = (hz[:, 2].max() + hz[:, 2].min()) / 2
def az(P): return np.degrees(np.arctan2(np.abs(P[:, 0]), P[:, 2] - cen[2]))                                # 0 = front, 180 = back
def lerp(x, xs, ys): return np.interp(x, xs, ys)
def shell(line, thick, below=None, n=2):
    c = RELAXED[headT].mean(1); a = az(c); keep = c[:, 1] > line(a)
    if below is not None: keep = (c[:, 1] < line(a)) & below(c, a)
    T = headT[keep]; P = smooth(RELAXED, headT, n); rad = P - cen; rad[:, 1] *= 0.8; d = rad / np.linalg.norm(rad, axis=1, keepdims=True)
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1); ue, ct = np.unique(e, axis=0, return_counts=True); rim = np.zeros(len(P), bool); rim[np.unique(ue[ct == 1])] = True
    P = P + (d * 0.4 + hn * 0.6) * np.where(rim, 0.02, thick(P))[:, None]
    return P, T
hairline = lambda a: eyeY + lerp(a, [0, 35, 58, 75, 100, 125, 180], [0.68, 0.62, 0.2, 0.18, 0.22, -0.62, -0.85])
hair, hairT = shell(hairline, lambda P: 0.1 + 0.13 * step(eyeY + 0.2, top, P[:, 1]))
bline = lambda a: eyeY + lerp(a, [0, 14, 22, 40, 62, 80], [-0.93, -0.95, -0.72, -0.66, -0.35, 0.05])
beard, beardT = shell(bline, lambda P: 0.055 + 0.0 * P[:, 1], lambda c, a: (a < 82) & (c[:, 1] > eyeY - 1.38) & (c[:, 2] > cen[2] - 0.1), 1)
capline = lambda a: eyeY + lerp(a, [0, 60, 110, 180], [0.56, 0.5, 0.24, 0.0])
uT = hairT[hair[hairT].mean(1)[:, 1] < capline(az(hair[hairT].mean(1))) + 0.22]                  # what shows under a cap
def dome(P): return 0.2
c = RELAXED[headT].mean(1); capT = headT[(c[:, 1] > capline(az(c))) ]; cap = smooth(RELAXED, headT, 12); cap = cap + normals(cap, headT) * 0.36
cv = np.unique(capT); edge0 = capline(az(cap[cv])); lowv = cap[cv, 1] < edge0 + 0.06; cap[cv[lowv], 1] = edge0[lowv]          # an even edge, close to the head
q = cen + (cap[cv[lowv]] - cen) * [0.955, 1, 0.965]; cap[cv[lowv]] = q
# the peak of the cap
rimv = np.unique(capT); rz = cap[rimv][:, 2].max(); rows, cols = 5, 13; pk = []
ra = np.degrees(np.arctan2(cap[rimv][:, 0], cap[rimv][:, 2] - cen[2])); edge = cap[rimv]
hw = np.abs(cap[rimv][:, 0]).max(); py = eyeY + 0.5
for i in range(rows):
    for j in range(cols):
        g0 = (j / (cols - 1) - 0.5) * 116; a = np.radians(g0); s = i / (rows - 1)
        k = np.exp(-((ra - g0) / 7) ** 2 - ((edge[:, 1] - capline(abs(g0)) - 0.12) / 0.09) ** 2) + 1e-12; r0 = (k / k.sum()) @ edge              # starts on the cap itself
        reach = 0.7 * s * max(0.0, np.cos(a * 1.5)) ** 0.7
        pk.append([r0[0] * (1 - 0.02 * s), r0[1] - 0.2 * s * np.cos(a) - 0.1 * s * abs(np.sin(a)), r0[2] - 0.04 + reach])
pk = np.array(pk); pkT = []
for i in range(rows - 1):
    for j in range(cols - 1): q = i * cols + j; pkT += [[q, q + 1, q + cols], [q + 1, q + cols + 1, q + cols]]
pkT = np.array(pkT)
if np.cross(pk[pkT[0, 1]] - pk[pkT[0, 0]], pk[pkT[0, 2]] - pk[pkT[0, 0]])[1] < 0: pkT = pkT[:, ::-1]

# ---------------------------------------------------------------- picture coordinates: one 512 x 256 sheet per player
#   shirt front 0-128, shirt back 128-256 (y 0-128) | sleeve 0-64 (y 128-192) | trousers 64-128 (y 128-256) | skin 0-32, shoe 32-64 (y 192-224), collar 0-32 (y 224-256)
#   eye 128-192 (y 128-192) | glove 192-224 (y 128-160) | face 256-512 (y 0-256)
def px(x, y): return np.stack([x / 512.0, 1 - y / 256.0], 1)
def fit(v, a, b): return np.clip((v - a) / (b - a), 0, 1)
FACE_LO, FACE_HI = eyeY - 2.3, top + 0.1
def uv_head(P):
    a = np.degrees(np.arctan2(P[:, 0], P[:, 2] - cen[2])); return px(384 + np.clip(a / 120, -1, 1) * 126, 255 - fit(P[:, 1], FACE_LO, FACE_HI) * 254)
SH = NEW["LeftArm"][1] + 0.3; CX = 2.3
def uv_torso(P, back): u = fit(P[:, 0], -CX, CX); u = 1 - u if back else u; return px(2 + u * 124 + (128 if back else 0), 126 - fit(P[:, 1], WAIST - 0.2, SH + 0.55) * 124)

# ---------------------------------------------------------------- simplify and pack
from collections import OrderedDict
def compact(P, T): u, inv = np.unique(T, return_inverse=True); return P[u], inv.reshape(-1, 3), u
def reduce(P, T, n):
    p, f, u = compact(P, T)
    if n and len(f) > n:
        q, f2 = fast_simplification.simplify(p.astype(np.float32), f.astype(np.int32), target_count=int(n), agg=4)[:2]
        near = np.empty(len(q), int)
        for i in range(0, len(q), 256): near[i:i + 256] = ((q[i:i + 256, None] - p[None]) ** 2).sum(2).argmin(1)      # snap to real vertices, they carry the weights
        f = near[f2]; f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    return u[f]
GROUND = shoe[sv, 1].min(); S = 0.1
def build(counts):
    A = {k: [] for k in ("pos", "nor", "uv", "si", "wt", "grip", "face", "idx")}; n0 = 0; rng = {}
    def add(name, P, T, uv, grip=None, faces=False, nrmT=None):
        nonlocal n0
        nn = normals(P, T if nrmT is None else nrmT); u, inv = np.unique(T, return_inverse=True)
        w = W[u].copy(); o = np.argsort(-w, 1)[:, :4]; ww = np.take_along_axis(w, o, 1); ww /= ww.sum(1, keepdims=True); q = np.round(ww * 255).astype(int); q[:, 0] += 255 - q.sum(1); o[q == 0] = 0
        A["pos"].append(P[u]); A["nor"].append(nn[u]); A["uv"].append(uv(P[u])); A["si"].append(o); A["wt"].append(q); A["grip"].append((grip if grip is not None else P)[u])
        A["face"].append(np.stack([f[u] if faces else f[u] * 0 for f in FACES], 1)); A["idx"].append(inv.reshape(-1, 3) + n0); r = rng.setdefault(name, [n0, 0]); n0 += len(u); r[1] = n0
    T = reduce(shirt, shirtT, counts[0]); c = shirt[T].mean(1); sl = arm_part[T].sum(1) >= 2; fn = np.cross(shirt[T[:, 1]] - shirt[T[:, 0]], shirt[T[:, 2]] - shirt[T[:, 0]])[:, 2]; mid = NEW["Spine2"][2] + 0.25
    back = c[:, 2] < mid
    add("shirt", shirt, T[~sl & ~back], lambda P: uv_torso(P, False), nrmT=shirtT); add("shirt", shirt, T[~sl & back], lambda P: uv_torso(P, True), nrmT=shirtT)
    add("shirt", shirt, T[sl], lambda P: px(np.full(len(P), 32.0), 130 + fit(arm_t(P), 0, 0.72) * 60), nrmT=shirtT)
    add("shirt", shirt, colT, lambda P: px(np.full(len(P), 16.0), np.full(len(P), 240.0)))
    T = reduce(tro, troT, counts[1])
    def uv_tro(P): q = np.where(P[:, 0] > 0, NEW["LeftUpLeg"][0], NEW["RightUpLeg"][0]); side = np.degrees(np.arctan2((P[:, 0] - q) * np.sign(P[:, 0]), np.abs(P[:, 2] - NEW["LeftUpLeg"][2]))); return px(66 + fit(side, -90, 90) * 60, 254 - fit(P[:, 1], ANK, WAIST) * 124)
    add("trousers", tro, T, uv_tro, nrmT=troT)
    add("shoes", shoe, reduce(shoe, shoeT, counts[2]), lambda P: px(np.full(len(P), 48.0), 222 - fit(P[:, 1], GROUND, GROUND + 0.9) * 28))
    add("head", RELAXED, reduce(RELAXED, headT, counts[3]), uv_head, faces=True, nrmT=headT)
    def uv_eye(P): c = np.array([[np.sign(x) * E[0], E[1]] for x in P[:, 0]]); return px(160 + np.clip((P[:, 0] - c[:, 0]) / ER, -1, 1) * 30, 160 - np.clip((P[:, 1] - c[:, 1]) / ER, -1, 1) * 30)
    el = RELAXED[np.unique(F[FG == "helper-l-eye"])]; E = (el.max(0) + el.min(0)) / 2; ER = (el[:, 1].max() - el[:, 1].min()) / 2
    T = eyeT[RELAXED[eyeT].mean(1)[:, 2] > E[2]]; add("eyes", RELAXED, T, uv_eye, faces=True, nrmT=eyeT)
    T = reduce(RELAXED, armT, counts[4]); gl = GRIP + normals(GRIP, armT) * (0.1 * step(1.8, 2.02, arm_t(RELAXED)))[:, None]
    hand = arm_t(RELAXED[T].mean(1)) > 1.86; skin = lambda P: px(np.full(len(P), 16.0), np.full(len(P), 208.0))
    add("arms", RELAXED, T[~hand], skin, gl, nrmT=armT); add("hands", RELAXED, T[hand], skin, gl, nrmT=armT)
    A = {k: np.concatenate(v) for k, v in A.items()}; A["rng"] = rng; return A
blob = bytearray(); META = {"ps": 2.0 / 32767, "fs": 0.02 / 127, "bones": [], "lod": [], "part": {}}
def put(a): blob.extend(a.tobytes());  blob.extend(b"\0" * (-len(blob) % 4))
def pos16(P): return np.round((P - [0, GROUND, 0]) * S / META["ps"]).astype("<i2")
def nor8(n): return np.round(n * 127).astype("i1")
for n in NAMES:
    p = PAR[n]; d = (NEW[n] - (NEW[p] if p else np.array([0, GROUND, 0]))) * S; META["bones"].append({"n": n, "p": NAMES.index(p) if p else -1, "t": [round(float(x), 5) for x in d], "q": [0, 0, 0, 1], "s": [1, 1, 1]})
for counts in ((1500, 1100, 500, 2600, 2400), (520, 420, 200, 1150, 900)):
    A = build(counts); h, a0 = A["rng"]["head"], A["rng"]["arms"][0]; h1 = A["rng"]["eyes"][1]; nv = len(A["pos"])
    META["lod"].append({"nv": nv, "ni": A["idx"].size, "head": [h[0], h1], "arms": a0, "hands": A["rng"]["hands"][0]})
    put(pos16(A["pos"])); put(nor8(A["nor"])); put(np.round(np.clip(A["uv"], 0, 1) * 65535).astype("<u2")); put(A["si"].astype("u1")); put(A["wt"].astype("u1"))
    put(pos16(A["grip"][a0:])); put(np.clip(np.round(A["face"][h[0]:h1] * S / META["fs"]), -127, 127).astype("i1")); put(A["idx"].astype("<u2"))
    print("lod", nv, "vertices", len(A["idx"]), "triangles", {k: v[1] - v[0] for k, v in A["rng"].items()})
hb = NEW["Head"]
for name, P, T, n in (("hair", hair, hairT, 420), ("under", hair, uT, 260), ("beard", beard, beardT, 260), ("cap", cap, capT, 300), ("peak", pk, pkT, 0)):
    nn = normals(P, T); T = reduce(P, T, n); u, inv = np.unique(T, return_inverse=True); META["part"][name] = {"nv": len(u), "ni": T.size}
    put(np.round((P[u] - hb) * S / META["ps"]).astype("<i2")); put(nor8(nn[u])); put(inv.astype("<u2"))
META["ymax"] = round(float((top - GROUND) * S), 5); META["ymin"] = 0
E = RELAXED[np.unique(F[FG == "helper-l-eye"])]; lip = joint("oris05"); m = lambda y: round(float(255 - (y - FACE_LO) / (FACE_HI - FACE_LO) * 254), 1); ang = lambda p: round(float(np.degrees(np.arctan2(p[0], p[2] - cen[2])) / 120 * 126), 1)
ec = (E.max(0) + E.min(0)) / 2
META["mark"] = {"eye": [ang(ec), m(ec[1])], "top": m(top), "hl": m(eyeY + 0.68), "crown": [round(float(x * S), 4) for x in (cen - hb)]}
META["mouthZ"] = [round(float(x), 2) for x in lip]
open(OUT, "w").write("var HUMAN_META = %s;\nvar HUMAN_B64 = \"%s\";\n" % (json.dumps(META, separators=(",", ":")), base64.b64encode(bytes(blob)).decode()))
print("bytes", len(blob), "height", META["ymax"], "marks", META["mark"], "lips", lip, "eyes", ec, "face", FACE_LO, FACE_HI)
