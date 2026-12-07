# Video del Big Mac push-pop: 26 tomas animadas (sin personajes) sincronizadas con la voz (30 fps, 1080x1920).
# env: OUT=dir  S=muestras  RES=1.0  GPU=1  PARTE=i/n  TOMAS=id,id  CUADROS=g,g
import bpy, sys, math, os, random
from mathutils import Vector, Matrix, Quaternion, Euler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import escena_bigmac as E

EN = os.environ
sc = E.sc; col = E.col; Z = E.Z; cam = E.cam; TZ = E.TZ
FPS = 30
OUT = EN.get("OUT", "/home/user/bigmac/cuadros"); os.makedirs(OUT, exist_ok=True)
def F(t): return int(round(t * FPS)) + 1

# ---------------------------------------------------------------- render
k = float(EN.get("RES", 1.0)); sc.render.resolution_x = int(1080 * k); sc.render.resolution_y = int(1920 * k); sc.render.resolution_percentage = 100
sc.cycles.samples = int(EN.get("S", 32)); sc.cycles.use_adaptive_sampling = True
sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'
sc.render.use_persistent_data = True
cy = sc.cycles
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 4; cy.transparent_max_bounces = 8
cy.caustics_reflective = False; cy.caustics_refractive = False; cy.blur_glossy = 1.0; cy.sample_clamp_indirect = 6.0
cy.adaptive_threshold = float(EN.get("UMBRAL", 0.03)); cy.adaptive_min_samples = 12
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.4
sc.render.use_overwrite = False; sc.render.use_placeholder = True
sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 93
if EN.get("GPU"):
    pr = bpy.context.preferences.addons['cycles'].preferences
    for tipo in ('OPTIX', 'CUDA'):
        try:
            pr.compute_device_type = tipo; pr.get_devices()
            if [d for d in pr.devices if d.type == tipo]: break
        except Exception as ex: print("GPU", tipo, ex)
    for d in pr.devices: d.use = d.type != 'CPU'
    sc.cycles.device = 'GPU'; print("GPU", pr.compute_device_type, [d.name for d in pr.devices if d.use], flush=True)

# ---------------------------------------------------------------- utilidades
rnd = random.Random(7)
TMP = []
def tmp(o): TMP.append(o); return o
def ss(a, b, x):
    if b == a: return 1.0 if x >= b else 0.0
    x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)
def cl(x): return min(1.0, max(0.0, x))
def lerp(a, b, u): return Vector(a).lerp(Vector(b), u)
def ruido(t, s, amp):
    return Vector([amp * (math.sin(t * 1.7 + s + c) * 0.6 + math.sin(t * 3.9 + 2 * s + c * 2) * 0.3 + math.sin(t * 7.3 + c * 5) * 0.1) for c in (0, 1.3, 2.6)])
def camara(t, u, p0, p1, o0, o1, lens=(35, 35), foco=None, fst=4.0, amp=0.0015, sem=0.0):
    e = ss(0, 1, u)
    p = lerp(p0, p1, e) + ruido(t, sem, amp); o = lerp(o0, o1, e) + ruido(t + 5, sem, amp * 0.5)
    E.mirar(p, o, lens[0] + (lens[1] - lens[0]) * e, foco=(foco if foco else o), fst=fst)
def orbita(t, u, centro, r, a0, a1, alto0, alto1, lens=(35, 35), fst=4.0, amp=0.0012, mira_dz=0.0):
    e = ss(0, 1, u); a = math.radians(a0 + (a1 - a0) * e); h = alto0 + (alto1 - alto0) * e
    c = Vector(centro); p = c + Vector((r * math.sin(a), -r * math.cos(a), h)) + ruido(t, 2, amp)
    E.mirar(p, c + Vector((0, 0, mira_dz)), lens[0] + (lens[1] - lens[0]) * e, foco=c, fst=fst)

PILA = E.PILA
def pila_base():
    """estado base: todo escondido, estera plana, piezas en su lugar final (pero escondidas)"""
    E.todo_oculto(); E.enrollar(None)
    for kk in PILA:
        for o, p, r in PILA[kk]: o.location = p; o.rotation_euler = r; o.scale = (1, 1, 1)
    for s in (E.SALSA1, E.SALSA2): s.data.bevel_factor_start = 0; s.data.bevel_factor_end = 1
    queso_plano()
def ver(*capas, salsa1=False, salsa2=False, queso=True):
    E.mostrar(E.QUESO, queso)
    for kk in capas:
        for o, p, r in PILA[kk]: E.mostrar(o, True)
    E.mostrar(E.SALSA1, salsa1); E.mostrar(E.SALSA2, salsa2)
def limpiar():
    for o in TMP:
        try:
            for c in list(o.children_recursive): bpy.data.objects.remove(c)
            bpy.data.objects.remove(o)
        except Exception: pass
    TMP.clear(); pila_base()

# queso: también se enrolla (va dentro de la estera)
QREP = [v.co.copy() for v in E.QUESO.data.vertices]
def queso_plano():
    for v, p in zip(E.QUESO.data.vertices, QREP): v.co = p
    E.QUESO.data.update()
def queso_enrollar(c):
    q = E.QUESO; zq = q.location.z - (Z + 0.0002); R0 = E.R_ROLLO
    for v, p in zip(q.data.vertices, QREP):
        if p.y >= c: v.co = p; continue
        a = c - p.y; th = a / R0; h = zq + p.z; rr = R0 - h + E.EST_T
        v.co = (p.x, c - rr * math.sin(th), R0 + E.EST_T - rr * math.cos(th) - zq)
    q.data.update()

def caer(items, t, t0, spread, altura=0.25, rebote=0.004, semilla=1):
    """cada pieza cae con gravedad hasta su lugar final; antes de su turno está fuera de cuadro"""
    r = random.Random(semilla)
    for idx, (o, p, rot) in enumerate(items):
        ts = t0 + spread * r.random(); r0 = Euler((r.uniform(0, 6), r.uniform(0, 6), r.uniform(0, 6)))
        dx, dy = r.uniform(-0.02, 0.02), r.uniform(-0.02, 0.02)
        caida = math.sqrt(2 * altura / 9.8)
        dt = t - ts
        if dt < 0: o.location = p + Vector((0, 0, 3)); continue
        if dt < caida:
            f = dt / caida; z = p.z + altura - 4.9 * dt * dt
            o.location = Vector((p.x + dx * (1 - f), p.y + dy * (1 - f), z))
            q = r0.to_quaternion().slerp(rot.to_quaternion(), f ** 2); o.rotation_euler = q.to_euler()
        else:
            d2 = dt - caida; o.location = p + Vector((0, 0, rebote * abs(math.sin(d2 * 22)) * math.exp(-d2 * 12)))
            o.rotation_euler = rot

# cámara sobre la pila
P0 = Vector((0, 0, Z + 0.02))

# ---------------------------------------------------------------- tomas
ACT = [None]
def handler(scene, *a):
    if ACT[0]:
        f = scene.frame_current_final; ACT[0](f / FPS, f)
bpy.app.handlers.frame_change_pre.append(handler)
FUNCS = {}
def toma(fn): FUNCS[fn.__name__] = fn; return fn
def envolver(fn, g0, g1):
    limpiar(); upd = fn(g0, g1)
    def act(t, f):
        u = cl((f - g0) / max(1, g1 - g0)); upd(t, u)
    return act

@toma
def T01(g0, g1):   # Primero colocas una lámina de queso sobre una estera de bambú
    q = E.QUESO; E.mostrar(q, True); pz = q.location.copy(); t0 = g0 / FPS
    def upd(t, u):
        d = t - t0; e = ss(0.0, 1.4, d)
        q.location = pz + Vector((0.02 * (1 - e) * math.sin(d * 3), 0, 0.22 * (1 - e) ** 1.6))
        q.rotation_euler = (0.25 * (1 - e) * math.sin(d * 4.0), 0.2 * (1 - e) * math.cos(d * 3.1), 0.3 * (1 - e))
        camara(t, u, (0.0, -0.38, Z + 0.36), (0.0, -0.32, Z + 0.3), (0, 0.0, Z + 0.03), (0, 0, Z + 0.0), (34, 36), fst=5)
    return upd
@toma
def T02(g0, g1):   # procurando cubrir bien toda la superficie
    ver()
    def upd(t, u):
        camara(t, u, (-0.2, -0.26, Z + 0.14), (0.18, -0.28, Z + 0.15), (-0.03, 0.0, Z + 0.004), (0.03, 0.0, Z + 0.004), (40, 40), fst=4)
    return upd
PAPAS_TABLA = []
def papas_en_tabla():
    """papas largas tiradas en la tabla (paralelas a y), hechas de 4 trozos cada una para poder picarlas"""
    r = random.Random(4); out = []
    for i in range(11):
        x = E.TABLA_C.x - 0.06 + i * 0.011 + r.uniform(-0.003, 0.003); y = E.TABLA_C.y + r.uniform(-0.01, 0.01); L = r.uniform(0.07, 0.09)
        rz = r.uniform(-0.15, 0.15); trozos = []
        for j in range(4):
            o = tmp(E.papa("pt", L / 4 * 1.02)); o.rotation_euler = (math.pi / 2, 0, rz)
            off = (j - 1.5) * L / 4; base = Vector((x - off * math.sin(rz), y + off * math.cos(rz), TZ + 0.0037))
            o.location = base; trozos.append((o, base.copy(), off))
        out.append(trozos)
    return out
@toma
def T03(g0, g1):   # Después tomas unas papas fritas (la caja se vuelca sobre la tabla)
    c = E.CAJA; E.mostrar(c, True); papas = papas_en_tabla(); t0 = g0 / FPS
    c0 = Vector((E.TABLA_C.x + 0.0, E.TABLA_C.y + 0.075, TZ))
    def upd(t, u):
        d = t - t0; e = ss(0.2, 1.0, d)
        c.location = c0 + Vector((0, 0.01 * e, 0.03 * math.sin(e * math.pi) + 0.035 * e)); c.rotation_euler = (-math.radians(105) * e, 0, 0)
        for i, tr in enumerate(papas):
            ts = 0.55 + i * 0.05; dd = d - ts
            for o, b, off in tr:
                if dd < 0: o.location = b + Vector((0, 0.08, 0.08)); o.rotation_euler.x = math.pi / 2 + 0.6
                else:
                    f = ss(0, 0.35, dd); o.location = b + Vector((0, 0.08 * (1 - f), 0.08 * (1 - f) ** 2 + 0.004 * abs(math.sin(dd * 25)) * math.exp(-dd * 9)))
                    o.rotation_euler.x = math.pi / 2 + 0.6 * (1 - f)
        camara(t, u, (E.TABLA_C.x + 0.2, E.TABLA_C.y - 0.3, Z + 0.25), (E.TABLA_C.x + 0.16, E.TABLA_C.y - 0.26, Z + 0.22),
               E.TABLA_C + Vector((0, 0.03, 0.03)), E.TABLA_C + Vector((0, 0.0, 0.02)), (35, 38), fst=4)
    return upd
@toma
def T04(g0, g1):   # y las trituras hasta convertirlas en pequeños trozos
    papas = papas_en_tabla(); K = E.CUCHILLO; E.mostrar(K, True); t0 = g0 / FPS
    r = random.Random(9)
    cortes = [E.TABLA_C.y - 0.033 + k * 0.0095 for k in range(8)]
    def upd(t, u):
        d = t - t0; n = 0.0; ncortes = min(len(cortes), int(d / 0.3)); fase = (d % 0.3) / 0.3
        y = cortes[min(ncortes, len(cortes) - 1)]
        alto = 0.045 * (math.cos(fase * 2 * math.pi) * 0.5 + 0.5) ** 1.5
        K.location = (E.TABLA_C.x + 0.11, y, TZ + 0.034 + 0.0005 + alto); K.rotation_euler = (0, math.radians(25), math.pi)
        for i, tr in enumerate(papas):
            for j, (o, b, off) in enumerate(tr):
                hecho = sum(1 for c in cortes[:ncortes] if True)
                sep = ss(0, len(cortes), ncortes + (fase if fase > 0.5 else 0))
                rr = random.Random(i * 10 + j)
                o.location = b + Vector((rr.uniform(-0.006, 0.006) * sep, (j - 1.5) * 0.007 * sep, 0))
                o.rotation_euler = (math.pi / 2, 0, o.rotation_euler.z if sep == 0 else rr.uniform(-0.8, 0.8) * sep)
        camara(t, u, (E.TABLA_C.x - 0.05, E.TABLA_C.y - 0.2, TZ + 0.15), (E.TABLA_C.x - 0.03, E.TABLA_C.y - 0.17, TZ + 0.13),
               (E.TABLA_C.x, E.TABLA_C.y, TZ + 0.01), (E.TABLA_C.x, E.TABLA_C.y, TZ + 0.01), (40, 44), fst=3.5)
    return upd
@toma
def T05(g0, g1):   # Las esparces encima del queso
    ver("papas"); t0 = g0 / FPS
    def upd(t, u):
        caer(PILA["papas"], t, t0 + 0.1, 1.4, 0.3, semilla=2)
        camara(t, u, (0.0, -0.1, Z + 0.42), (0.0, -0.08, Z + 0.36), P0, P0, (32, 34), fst=6)
    return upd
@toma
def T06(g0, g1):   # para crear una base crujiente
    ver("papas")
    def upd(t, u): orbita(t, u, P0, 0.26, -35, 10, 0.12, 0.15, (38, 38), fst=4)
    return upd
def dibujar_salsa(s, pts, t, t0, dur):
    B = E.BOTELLA; e = cl((t - t0) / dur); s.data.bevel_factor_end = max(0.001, e)
    i = min(len(pts) - 1, int(e * (len(pts) - 1))); p = pts[i]
    sube = 0.03 + 0.04 * (1 - ss(0, 0.15, e)) + 0.05 * ss(0.95, 1, e)
    B.rotation_euler = (math.radians(180 - 15), 0, 0)
    bpy.context.view_layer.update()
    punta = B.matrix_world @ Vector((0, 0, E.BOTELLA_PUNTA)) - B.location
    B.location = p + Vector((0, 0, sube)) - punta
    return p, sube
def chorro():
    cu = bpy.data.curves.new("chorro", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.0022; cu.bevel_resolution = 3
    sp = cu.splines.new('POLY'); sp.points.add(1); o = tmp(bpy.data.objects.new("chorro", cu)); col.objects.link(o); cu.materials.append(E.MAT_SALSA)
    return o
def poner_chorro(ch, p, sube):
    ch.data.splines[0].points[0].co = (*(p + Vector((0, 0, sube))), 1); ch.data.splines[0].points[1].co = (*(p + Vector((0, 0, 0.001))), 1)
@toma
def T07(g0, g1):   # Ahora agregas una buena cantidad de salsa Big Mac
    ver("papas", salsa1=True); E.mostrar(E.BOTELLA, True); ch = chorro(); t0 = g0 / FPS
    def upd(t, u):
        p, sube = dibujar_salsa(E.SALSA1, E.PTS1, t, t0 + 0.2, 2.4); poner_chorro(ch, p, sube if t > t0 + 0.2 and t < t0 + 2.6 else 0.0)
        camara(t, u, (0.12, -0.3, Z + 0.3), (0.06, -0.3, Z + 0.28), P0 + Vector((0, 0, 0.03)), P0 + Vector((0, 0, 0.02)), (35, 36), fst=4.5)
    return upd
@toma
def T08(g0, g1):   # y comienzas a picar algunas hamburguesas en pedazos pequeños
    c = E.TABLA_C; piezas = [tmp(o) for o in E.hamburguesa((c.x, c.y, TZ))]
    base = [(o, o.location.copy()) for o in piezas]
    K = E.CUCHILLO; E.mostrar(K, True); t0 = g0 / FPS
    cortes = [c.y - 0.016, c.y + 0.016, c.y - 0.016, c.y + 0.016, c.y]
    def upd(t, u):
        d = t - t0; nc = min(len(cortes) - 1, int(d / 0.48)); fase = (d % 0.48) / 0.48
        alto = 0.06 * (math.cos(fase * 2 * math.pi) * 0.5 + 0.5) ** 1.5
        y = cortes[nc]; rot = 0 if nc < 2 else math.pi / 2
        K.rotation_euler = (0, math.radians(25), math.pi + rot)
        K.location = (c.x + (0.11 if rot == 0 else (c.x * 0 - 0.0) + 0.016 * (nc - 3)), y if rot == 0 else c.y + 0.11, TZ + 0.013 + 0.034 + alto)
        if rot: K.location = (c.x + (-0.016 if nc == 2 else 0.016 if nc == 3 else 0.0), c.y + 0.11, TZ + 0.013 + 0.034 + alto)
        sep = ss(0, len(cortes), nc + (1 if fase > 0.5 else 0))
        for o, b in base:
            dv = Vector((b.x - c.x, b.y - c.y, 0)); o.location = b + dv * 0.35 * sep
        camara(t, u, (c.x + 0.05, c.y - 0.2, TZ + 0.17), (c.x + 0.03, c.y - 0.18, TZ + 0.15), (c.x, c.y, TZ + 0.01), (c.x, c.y, TZ + 0.01), (38, 40), fst=3.5)
    return upd
@toma
def T09(g0, g1):   # Luego distribuyes la carne sobre la base
    ver("papas", "carne", salsa1=True); t0 = g0 / FPS
    def upd(t, u):
        caer(PILA["carne"], t, t0 + 0.1, 1.6, 0.28, semilla=3)
        camara(t, u, (-0.05, -0.32, Z + 0.3), (-0.02, -0.28, Z + 0.26), P0, P0 + Vector((0, 0, 0.01)), (34, 36), fst=5)
    return upd
@toma
def T10(g0, g1):   # dándole al plato una buena cantidad de proteína
    ver("papas", "carne", salsa1=True)
    def upd(t, u): orbita(t, u, P0 + Vector((0, 0, 0.01)), 0.27, 20, -30, 0.09, 0.14, (38, 40), fst=3.5)
    return upd
@toma
def T11(g0, g1):   # Pero todavía faltan los ingredientes que le dan ese sabor tan característico
    ver("papas", "carne", salsa1=True)
    def upd(t, u):
        camara(t, u, (-0.24, 0.05, Z + 0.11), (0.3, 0.02, Z + 0.12), (-0.13, 0.27, Z + 0.02), (0.25, 0.24, Z + 0.02), (42, 42),
               foco=lerp((-0.13, 0.27, Z + 0.02), (0.22, 0.25, Z + 0.02), ss(0, 1, u)), fst=3.0)
    return upd
@toma
def T12(g0, g1):   # colocas una capa de pepinillos cortados en rodajas
    ver("papas", "carne", "pepino", salsa1=True); t0 = g0 / FPS
    def upd(t, u):
        caer(PILA["pepino"], t, t0 + 0.2, 2.0, 0.25, semilla=4)
        camara(t, u, (0.08, -0.24, Z + 0.22), (0.05, -0.21, Z + 0.19), P0 + Vector((0, 0, 0.02)), P0 + Vector((0, 0, 0.02)), (36, 38), fst=4)
    return upd
@toma
def T13(g0, g1):   # un poco de cebolla picada
    ver("papas", "carne", "pepino", "cebolla", salsa1=True); t0 = g0 / FPS
    def upd(t, u):
        caer(PILA["cebolla"], t, t0, 0.8, 0.22, semilla=5)
        camara(t, u, (-0.1, -0.16, Z + 0.16), (-0.08, -0.15, Z + 0.15), P0 + Vector((0, 0, 0.02)), P0 + Vector((0, 0, 0.025)), (40, 42), fst=3.5)
    return upd
@toma
def T14(g0, g1):   # y varias hojas de lechuga
    ver("papas", "carne", "pepino", "cebolla", "lechuga", salsa1=True); t0 = g0 / FPS
    def upd(t, u):
        caer(PILA["lechuga"], t, t0, 1.0, 0.2, rebote=0.002, semilla=6)
        camara(t, u, (0.0, -0.06, Z + 0.34), (0.0, -0.05, Z + 0.3), P0, P0, (34, 36), fst=6)
    return upd
@toma
def T15(g0, g1):   # otra pequeña cantidad de salsa para que todo quede bien jugoso
    ver("papas", "carne", "pepino", "cebolla", "lechuga", salsa1=True, salsa2=True); E.mostrar(E.BOTELLA, True); ch = chorro(); t0 = g0 / FPS
    def upd(t, u):
        p, sube = dibujar_salsa(E.SALSA2, E.PTS2, t, t0 + 0.2, 3.2); poner_chorro(ch, p, sube if t > t0 + 0.2 and t < t0 + 3.4 else 0.0)
        camara(t, u, (-0.14, -0.26, Z + 0.24), (-0.1, -0.25, Z + 0.22), P0 + Vector((0, 0, 0.04)), P0 + Vector((0, 0, 0.035)), (36, 38), fst=4.5)
    return upd
@toma
def T16(g0, g1):   # espolvoreas unas semillas de sésamo por encima (caen del cuenco que se inclina)
    ver("papas", "carne", "pepino", "cebolla", "lechuga", "sesamo", salsa1=True, salsa2=True); t0 = g0 / FPS
    cu = E.CUENCOS["sesamo"]; c0 = cu.location.copy(); r0 = cu.rotation_euler.copy()
    def upd(t, u):
        d = t - t0; e = ss(0, 0.6, d)
        cu.location = lerp(c0, (0.02, -0.01, Z + 0.17), e); cu.rotation_euler = (0, -math.radians(70) * ss(0.4, 0.9, d), 0)
        caer(PILA["sesamo"], t, t0 + 0.8, 1.9, 0.13, rebote=0.002, semilla=7)
        camara(t, u, (0.1, -0.3, Z + 0.2), (0.08, -0.27, Z + 0.2), P0 + Vector((0, 0, 0.06)), P0 + Vector((0, 0, 0.05)), (32, 34), foco=P0 + Vector((0, 0, 0.04)), fst=4.5)
    def fin(): cu.location = c0; cu.rotation_euler = r0
    FIN.append(fin)
    return upd
FIN = []
TODO = ("papas", "carne", "pepino", "cebolla", "lechuga", "sesamo")
@toma
def T17(g0, g1):   # como si estuvieras preparando un auténtico Big Mac gigante
    ver(*TODO, salsa1=True, salsa2=True)
    def upd(t, u): orbita(t, u, P0 + Vector((0, 0, 0.02)), 0.3, -50, 15, 0.22, 0.16, (34, 36), fst=4.5, mira_dz=-0.005)
    return upd
@toma
def T18(g0, g1):   # Ahora llega la parte más importante
    ver(*TODO, salsa1=True, salsa2=True)
    def upd(t, u):
        camara(t, u, (0.0, -0.36, Z + 0.025), (0.0, -0.22, Z + 0.03), (0, -0.12, Z + 0.006), (0, 0, Z + 0.02), (30, 34), foco=(0, -0.12, Z + 0.004), fst=3.2)
    return upd
def estado_rollo(c):
    """c: frente del rollo en y. Estera y queso se enrollan; lo que queda dentro se esconde; el rollo-núcleo aparece."""
    E.enrollar(c); queso_enrollar(c)
    for kk in TODO:
        for o, p, r in PILA[kk]: E.mostrar(o, p.y > c + 0.004)
    L = 0.13
    for s, l in ((E.SALSA1, 0.13), (E.SALSA2, 0.11)): s.data.bevel_factor_start = cl((c + 0.004 + l / 2) / l)
    R = E.ROLLO; vis = c > -0.07; E.mostrar(R, vis)
    for ch in R.children: E.mostrar(ch, False)
    if vis:
        k = 0.45 + 0.38 * ss(-0.07, 0.0, c)
        R.rotation_euler = (0, math.pi / 2, 0); R.scale = (k, k, 0.98)
        R.location = (0, c, Z + 0.0002 + E.EST_T + E.R_ROLLO)
@toma
def T19(g0, g1):   # Utilizas la estera para enrollar todos los ingredientes
    ver(*TODO, salsa1=True, salsa2=True)
    def upd(t, u):
        estado_rollo(-0.135 + 0.1 * ss(0, 1, u) + 0.0001)
        camara(t, u, (0.34, -0.2, Z + 0.15), (0.32, -0.16, Z + 0.14), (0, -0.07, Z + 0.03), (0, -0.04, Z + 0.035), (36, 38), fst=4)
    return upd
@toma
def T20(g0, g1):   # apretando con fuerza para que el queso mantenga todo unido
    ver(*TODO, salsa1=True, salsa2=True)
    def upd(t, u):
        estado_rollo(-0.035 + 0.13 * ss(0, 0.8, u) + 0.0001)
        camara(t, u, (-0.3, -0.06, Z + 0.24), (-0.28, 0.0, Z + 0.22), (0, 0.0, Z + 0.03), (0, 0.05, Z + 0.03), (34, 36), fst=4.5)
    return upd
def rollo_tumbado(y=0.095):
    R = E.ROLLO; E.mostrar(R, True); R.scale = (1, 1, 1); R.rotation_euler = (0, math.pi / 2, 0)
    R.location = (0, y, Z + E.EST_T + E.R_ROLLO)
    for ch in R.children: E.mostrar(ch, True)
@toma
def T21(g0, g1):   # Una vez formado el rollo (la estera se desenrolla y queda el rollo)
    E.mostrar(E.QUESO, False)
    def upd(t, u):
        c = 0.095 - 0.23 * ss(0.05, 0.85, u)
        rollo_tumbado(0.095 - E.R_ROLLO * 0.15)
        E.enrollar(c if c > -0.134 else None)
        camara(t, u, (0.2, -0.22, Z + 0.15), (0.18, -0.2, Z + 0.13), (0, 0.06, Z + 0.03), (0, 0.06, Z + 0.03), (38, 40), fst=4)
    return upd
TB = Vector((0.06, 0.12, Z))     # donde está parado el tubo
@toma
def T22(g0, g1):   # lo introduces en un tubo de cartón
    T = E.TUBO; E.mostrar(T, True); T.location = TB; R = E.ROLLO; t0 = g0 / FPS
    def upd(t, u):
        d = t - t0; e1 = ss(0.0, 0.7, d); e2 = ss(0.6, 1.6, d)
        rollo_tumbado(0.08)
        p0 = Vector((0, 0.08, Z + E.EST_T + E.R_ROLLO)); p1 = TB + Vector((0, 0, E.TUBO_H + E.ROLLO_L / 2 + 0.02)); p2 = TB + Vector((0, 0, E.ROLLO_L / 2 + 0.012))
        R.location = lerp(p0, p1, e1) if e2 == 0 else lerp(p1, p2, e2)
        q = Euler((0, math.pi / 2, 0)).to_quaternion().slerp(Euler((0, 0, 0)).to_quaternion(), e1); R.rotation_euler = q.to_euler()
        camara(t, u, (TB.x + 0.05, TB.y - 0.42, Z + 0.2), (TB.x + 0.04, TB.y - 0.38, Z + 0.21), (TB.x - 0.02, TB.y - 0.02, Z + 0.12), (TB.x, TB.y, Z + 0.12), (32, 34), fst=5)
    return upd
def en_tubo(elev, emp, palo_sube):
    """el tubo flota a 'elev' sobre la mesa; el rollo sube 'emp' metros; el palo entra por abajo"""
    T = E.TUBO; R = E.ROLLO; P = E.PALO
    E.mostrar(T, True); E.mostrar(R, True); E.mostrar(P, True)
    T.location = TB + Vector((0, 0, elev)); R.rotation_euler = (0, 0, 0); R.scale = (1, 1, 1)
    for ch in R.children: E.mostrar(ch, True)
    R.location = T.location + Vector((0, 0, E.ROLLO_L / 2 + 0.012 + emp))
    P.location = T.location + Vector((0, 0, -0.06 + palo_sube)); P.rotation_euler = (0, 0, 0)
@toma
def T23(g0, g1):   # y comienzas a empujarlo desde la parte inferior con un palo
    t0 = g0 / FPS
    def upd(t, u):
        d = t - t0; el = 0.11 * ss(0, 0.9, d); ps = 0.072 * ss(0.8, 2.4, d)
        en_tubo(el, max(0, ps - 0.068), ps)
        camara(t, u, (TB.x + 0.12, TB.y - 0.3, Z + 0.05), (TB.x + 0.1, TB.y - 0.27, Z + 0.06), (TB.x, TB.y, Z + 0.13), (TB.x, TB.y, Z + 0.12), (32, 34), fst=4.5)
    return upd
@toma
def T24(g0, g1):   # Poco a poco, el enorme Big Mac empieza a salir por arriba
    t0 = g0 / FPS
    def upd(t, u):
        e = ss(0, 1, u); emp = 0.065 * e; en_tubo(0.11, emp, 0.068 + emp)
        top = TB.z + 0.11 + E.TUBO_H
        camara(t, u, (TB.x + 0.1, TB.y - 0.2, top + 0.05), (TB.x + 0.08, TB.y - 0.18, top + 0.07), (TB.x, TB.y, top + 0.0), (TB.x, TB.y, top + 0.04), (40, 42), fst=4)
    return upd
@toma
def T25(g0, g1):   # listo para darle un buen mordisco
    def upd(t, u):
        emp = 0.065 + 0.012 * ss(0, 1, u); en_tubo(0.11, emp, 0.068 + emp); top = TB.z + 0.11 + E.TUBO_H
        camara(t, u, (TB.x - 0.08, TB.y - 0.24, top + 0.1), (TB.x - 0.05, TB.y - 0.17, top + 0.09), (TB.x, TB.y, top + 0.05), (TB.x, TB.y, top + 0.06), (38, 44), fst=3.5)
    return upd
@toma
def T26(g0, g1):   # Empuja, explota y disfruta de esta locura de hamburguesa
    t0 = g0 / FPS; top = TB.z + 0.11 + E.TUBO_H
    migas = []
    r = random.Random(12)
    for i in range(26):
        o = tmp(E.sesamo("miga") if i % 3 else E.dado_cebolla("miga")) if i % 5 else tmp(E.papa("miga", 0.012))
        v = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(1.5, 2.6))).normalized() * r.uniform(0.6, 1.1)
        migas.append((o, v, Euler((r.uniform(0, 6), r.uniform(0, 6), r.uniform(0, 6)))))
    def upd(t, u):
        d = t - t0
        emp = 0.077 + 0.04 * ss(0.2, 0.5, d) - 0.008 * ss(0.5, 0.75, d) + 0.004 * math.sin(max(0, d - 0.5) * 14) * math.exp(-max(0, d - 0.5) * 4)
        en_tubo(0.11, emp, 0.068 + min(emp, 0.11))
        for o, v, rot in migas:
            dt = d - 0.4; p0 = Vector((TB.x, TB.y, top + 0.06 + emp + 0.04))
            if dt < 0: o.location = p0 + Vector((0, 0, 5)); continue
            pp = p0 + v * dt + Vector((0, 0, -4.9 * dt * dt))
            if pp.z < Z + 0.002: pp.z = Z + 0.002
            o.location = pp; o.rotation_euler = Euler((rot.x + dt * 8, rot.y + dt * 5, rot.z))
        e = ss(0, 1, u)
        p = lerp((TB.x - 0.04, TB.y - 0.22, top + 0.08), (TB.x + 0.1, TB.y - 0.5, top + 0.05), e)
        E.mirar(p + ruido(t, 4, 0.0015), (TB.x, TB.y, top + 0.02 - 0.06 * e), 38 - 6 * e, fst=4.5)
    return upd

TOMAS = [
    (1, 0.00, 2.50, T01), (2, 2.50, 5.30, T02), (3, 5.30, 7.40, T03), (4, 7.40, 9.90, T04),
    (5, 9.90, 12.00, T05), (6, 12.00, 15.40, T06), (7, 15.40, 18.20, T07), (8, 18.20, 20.80, T08),
    (9, 20.80, 23.80, T09), (10, 23.80, 27.80, T10), (11, 27.80, 31.90, T11), (12, 31.90, 35.10, T12),
    (13, 35.10, 36.50, T13), (14, 36.50, 38.30, T14), (15, 38.30, 42.20, T15), (16, 42.20, 45.60, T16),
    (17, 45.60, 49.00, T17), (18, 49.00, 51.00, T18), (19, 51.00, 54.20, T19), (20, 54.20, 57.00, T20),
    (21, 57.00, 58.70, T21), (22, 58.70, 60.40, T22), (23, 60.40, 63.20, T23), (24, 63.20, 66.00, T24),
    (25, 66.00, 68.70, T25), (26, 68.70, 73.50, T26),
]
def elegir():
    sel = [t for t in TOMAS if not EN.get("TOMAS") or str(t[0]) in EN["TOMAS"].split(",")]
    if EN.get("PARTE"):
        i, n = map(int, EN["PARTE"].split("/")); carga = [0] * n; mio = []
        for t in sorted(sel, key=lambda t: -(t[2] - t[1])):
            j = carga.index(min(carga)); carga[j] += F(t[2]) - F(t[1])
            if j == i: mio.append(t)
        sel = sorted(mio)
    return sorted(sel, reverse=EN.get("ORDEN") == "rev")
CUADROS = [int(x) for x in EN.get("CUADROS", "").split(",") if x]
if __name__ == "__main__":
    for tid, t0, t1, fn in elegir():
        g0, g1 = F(t0), F(t1) - 1
        if CUADROS and not any(g0 <= c <= g1 for c in CUADROS): continue
        print("TOMA", tid, g0, g1, flush=True)
        ACT[0] = envolver(fn, g0, g1)
        if CUADROS:
            for c in [c for c in CUADROS if g0 <= c <= g1]:
                sc.frame_set(c); sc.render.filepath = f"{OUT}/{c:04d}.jpg"; bpy.ops.render.render(write_still=True)
        else:
            sc.frame_start, sc.frame_end = g0, g1; sc.render.filepath = OUT + "/"
            bpy.ops.render.render(animation=True)
        ACT[0] = None
        for f in FIN: f()
        FIN.clear()
        print("CUADRO toma", tid, "lista", flush=True)
