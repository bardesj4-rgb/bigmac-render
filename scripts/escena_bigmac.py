# Escena del Big Mac push-pop: mesa de madera clara, fondo verde azulado, estera de bambú y todos los ingredientes.
# Se importa desde video.py / fotos.py. Unidades en metros; la mesa está en z = Z.
import bpy, math, bmesh, random, os
from mathutils import Vector, Matrix, Euler, noise
H = os.environ.get("BIGMAC", "/home/user/bigmac") + "/"
A = H + "assets/"; PH = A + "ph/"; TX = A + "tex/"
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; col = sc.collection
FPS = 30; sc.render.fps = FPS
Z = 0.75
rnd = random.Random(11)

# ---------------------------------------------------------------- ayudantes
def nuevo(nombre, me):
    o = bpy.data.objects.new(nombre, me); col.objects.link(o); return o
def suave(o):
    for p in o.data.polygons: p.use_smooth = True
    return o
def mostrar(o, si=True):
    for x in [o] + list(o.children_recursive):
        x.hide_render = not si; x.hide_viewport = not si
def imp(path):
    antes = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path)
    nuevos = [o for o in bpy.data.objects if o not in antes]
    root = bpy.data.objects.new("R_" + os.path.basename(path), None); col.objects.link(root)
    for o in nuevos:
        if o.parent is None: o.parent = root
    return root

def mat_pbr(nombre, carpeta, tam, dif="diff", tinte=None, rough_mul=1.0):
    m = bpy.data.materials.new(nombre); nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / tam, 1 / tam, 1 / tam); nt.links.new(tc.outputs["Object"], mp.inputs[0])
    def img(suf, cs):
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(f"{PH}{carpeta}/{carpeta}_{suf}_2k.jpg")
        n.image.colorspace_settings.name = cs; n.projection = 'BOX'; n.projection_blend = 0.2
        nt.links.new(mp.outputs[0], n.inputs[0]); return n
    d = img(dif, "sRGB")
    if tinte:
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1
        nt.links.new(d.outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (*tinte, 1); nt.links.new(mx.outputs[2], bs.inputs["Base Color"])
    else: nt.links.new(d.outputs[0], bs.inputs["Base Color"])
    r = img("rough", "Non-Color")
    mm = nt.nodes.new("ShaderNodeMath"); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = rough_mul
    nt.links.new(r.outputs[0], mm.inputs[0]); nt.links.new(mm.outputs[0], bs.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(img("nor_gl", "Non-Color").outputs[0], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], bs.inputs["Normal"])
    return m

def mat_liso(nombre, color, rough=0.5, metal=0.0, sss=0.0, radio=(0.01, 0.005, 0.003), trans=0.0, coat=0.0):
    m = bpy.data.materials.new(nombre); bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*color, 1); bs.inputs["Roughness"].default_value = rough; bs.inputs["Metallic"].default_value = metal
    if sss: bs.inputs["Subsurface Weight"].default_value = sss; bs.inputs["Subsurface Radius"].default_value = radio; bs.inputs["Subsurface Scale"].default_value = 0.12
    if trans: bs.inputs["Transmission Weight"].default_value = trans
    if coat: bs.inputs["Coat Weight"].default_value = coat
    return m

def con_ruido(m, escala=40.0, bump=0.3, color2=None, rango=(0.35, 0.65), dist=0.002, detalle=8):
    nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = escala; nz.inputs["Detail"].default_value = detalle
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    if color2:
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = 'RGBA'
        mx.inputs[6].default_value = bs.inputs["Base Color"].default_value[:]; mx.inputs[7].default_value = (*color2, 1)
        cr = nt.nodes.new("ShaderNodeMapRange"); cr.inputs[1].default_value = rango[0]; cr.inputs[2].default_value = rango[1]
        nt.links.new(nz.outputs[0], cr.inputs[0]); nt.links.new(cr.outputs[0], mx.inputs[0])
        nt.links.new(mx.outputs[2], bs.inputs["Base Color"])
    b = nt.nodes.new("ShaderNodeBump"); b.inputs["Strength"].default_value = bump; b.inputs["Distance"].default_value = dist
    nt.links.new(nz.outputs[0], b.inputs["Height"]); nt.links.new(b.outputs[0], bs.inputs["Normal"])
    return m

def mat_img(nombre, png, rough=0.35, coat=0.0, uv=True, proy=None):
    """imagen por UV (uv=True) o proyectada con coordenadas de objeto: proy=(eje_u, eje_v, escala_u, escala_v, off_u, off_v)"""
    m = bpy.data.materials.new(nombre); nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(png)
    if proy:
        tc = nt.nodes.new("ShaderNodeTexCoord"); sp = nt.nodes.new("ShaderNodeSeparateXYZ"); cb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(tc.outputs["Object"], sp.inputs[0])
        for k, (eje, esc, off) in enumerate(((proy[0], proy[2], proy[4]), (proy[1], proy[3], proy[5]))):
            ma = nt.nodes.new("ShaderNodeMath"); ma.operation = 'MULTIPLY_ADD'; ma.inputs[1].default_value = esc; ma.inputs[2].default_value = off
            nt.links.new(sp.outputs["XYZ".index(eje)], ma.inputs[0]); nt.links.new(ma.outputs[0], cb.inputs[k])
        nt.links.new(cb.outputs[0], t.inputs[0]); t.extension = 'CLIP'
    nt.links.new(t.outputs[0], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = rough; bs.inputs["Coat Weight"].default_value = coat
    return m

def caja(nombre, x0, x1, y0, y1, z0, z1, mat, bisel=0.0, seg=3):
    me = bpy.data.meshes.new(nombre); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bm.to_mesh(me); bm.free()
    o = nuevo(nombre, me); o.location = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    me.transform(Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1))); me.materials.append(mat)
    if bisel: b = o.modifiers.new("b", 'BEVEL'); b.width = bisel; b.segments = seg
    return o

def torno(nombre, perfil, seg=48, tapa_abajo=True, tapa_arriba=False, mats=None):
    """sólido de revolución: perfil = [(r, z), ...] de abajo hacia arriba. UV cilíndrica (u = ángulo, v = z normalizada)."""
    bm = bmesh.new(); uv = bm.loops.layers.uv.new(); filas = []
    z0, z1 = perfil[0][1], perfil[-1][1]
    for r, z in perfil:
        filas.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    for j in range(len(perfil) - 1):
        for i in range(seg):
            f = bm.faces.new((filas[j][i], filas[j][(i + 1) % seg], filas[j + 1][(i + 1) % seg], filas[j + 1][i]))
            for lp, (ii, jj) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uv].uv = (ii / seg, (perfil[jj][1] - z0) / (z1 - z0))
    if tapa_abajo: bm.faces.new(list(reversed(filas[0])))
    if tapa_arriba: bm.faces.new(filas[-1])
    me = bpy.data.meshes.new(nombre); bm.to_mesh(me); bm.free()
    o = nuevo(nombre, me); suave(o)
    for m in (mats or []): me.materials.append(m)
    return o

# ---------------------------------------------------------------- mundo: fondo verde azulado para la cámara, estudio para la luz
mundo = bpy.data.worlds.new("mundo"); sc.world = mundo; nt = mundo.node_tree; nt.nodes.clear()
env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(PH + "studio_small_09/studio_small_09_2k.exr")
bg1 = nt.nodes.new("ShaderNodeBackground"); bg1.inputs[1].default_value = 0.55; nt.links.new(env.outputs[0], bg1.inputs[0])
bg2 = nt.nodes.new("ShaderNodeBackground"); bg2.inputs[0].default_value = (0.03, 0.36, 0.46, 1); bg2.inputs[1].default_value = 1.0
lp = nt.nodes.new("ShaderNodeLightPath"); mx = nt.nodes.new("ShaderNodeMixShader"); out = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); nt.links.new(bg1.outputs[0], mx.inputs[1]); nt.links.new(bg2.outputs[0], mx.inputs[2])
nt.links.new(mx.outputs[0], out.inputs[0])

# ---------------------------------------------------------------- mesa y fondo
MAT_MESA = mat_pbr("mesa", "oak_veneer_01", 0.8, tinte=(1.3, 1.22, 1.12), rough_mul=1.0)
MESA = caja("mesa", -1.3, 1.3, -1.1, 0.62, Z - 0.04, Z, MAT_MESA, bisel=0.004)
FONDO_M = mat_liso("fondo", (0.03, 0.40, 0.50), 0.9)
fondo = caja("fondo", -4, 4, 2.6, 2.7, -1, 4, FONDO_M)            # pared lejana verde azulada (se ve desenfocada)

# ---------------------------------------------------------------- luces (día de estudio, suave)
def luz(tipo, nombre, loc, energia, color, size=0.3, rot=None):
    l = bpy.data.lights.new(nombre, tipo); l.energy = energia; l.color = color
    if tipo == 'AREA': l.size = size
    if tipo in ('POINT', 'SPOT'): l.shadow_soft_size = size
    o = nuevo(nombre, l); o.location = loc
    if rot: o.rotation_euler = [math.radians(a) for a in rot]
    return o
L_CLAVE = luz('AREA', "clave", (-0.9, -0.6, Z + 1.5), 260, (1.0, 0.96, 0.9), 1.4, rot=(30, -30, 0))
L_RELLENO = luz('AREA', "relleno", (0.9, -0.9, Z + 0.8), 70, (0.92, 0.95, 1.0), 1.2, rot=(55, 0, 40))
L_BORDE = luz('AREA', "borde", (0.3, 1.0, Z + 0.9), 110, (1.0, 0.93, 0.85), 1.0, rot=(-50, 0, 10))

# ---------------------------------------------------------------- estera de bambú (se deforma para enrollar)
MAT_BAMBU = con_ruido(mat_liso("bambu", (0.10, 0.30, 0.035), 0.45, coat=0.2), 120, 0.25, (0.16, 0.38, 0.06), dist=0.0006)
MAT_HILO = mat_liso("hilo", (0.82, 0.86, 0.76), 0.7)
EST_X, EST_Y0, EST_Y1, EST_T = 0.15, -0.135, 0.135, 0.0032       # media anchura, de y0 a y1, grosor
N_TABLAS = 38
def crear_estera():
    bm = bmesh.new(); ancho = (EST_Y1 - EST_Y0) / N_TABLAS
    for j in range(N_TABLAS):
        yc = EST_Y0 + (j + 0.5) * ancho; ry, rz = ancho * 0.47, EST_T / 2
        anillos = []
        for k in range(13):                     # a lo largo de x, para que se vea redondeada
            x = -EST_X + 2 * EST_X * k / 12
            anillos.append([bm.verts.new((x, yc + ry * math.cos(a), rz + rz * math.sin(a))) for a in [2 * math.pi * s / 8 for s in range(8)]])
        for k in range(12):
            for s in range(8):
                bm.faces.new((anillos[k][s], anillos[k][(s + 1) % 8], anillos[k + 1][(s + 1) % 8], anillos[k + 1][s]))
        bm.faces.new(list(reversed(anillos[0]))); bm.faces.new(anillos[-1])
    me = bpy.data.meshes.new("estera"); bm.to_mesh(me); bm.free(); o = nuevo("estera", me); suave(o); me.materials.append(MAT_BAMBU)
    # hilos que cosen las tablas (líneas claras como en la referencia)
    bm = bmesh.new(); n = 120
    for x in (-0.12, -0.06, 0.0, 0.06, 0.12):
        filas = []
        for k in range(n + 1):
            y = EST_Y0 + (EST_Y1 - EST_Y0) * k / n
            filas.append([bm.verts.new((x + dx, y, EST_T + dz)) for dx, dz in ((-0.0007, -0.0002), (0.0007, -0.0002), (0.0007, 0.0004), (-0.0007, 0.0004))])
        for k in range(n):
            for s in range(4):
                bm.faces.new((filas[k][s], filas[k][(s + 1) % 4], filas[k + 1][(s + 1) % 4], filas[k + 1][s]))
    me2 = bpy.data.meshes.new("hilos"); bm.to_mesh(me2); bm.free(); h = nuevo("hilos", me2); me2.materials.append(MAT_HILO)
    h.parent = o
    return o, h
ESTERA, HILOS = crear_estera(); ESTERA.location = (0, 0, Z + 0.0002)
REPOSO = {ob.name: [v.co.copy() for v in ob.data.vertices] for ob in (ESTERA, HILOS)}
R_ROLLO = 0.033
def enrollar(c, R0=R_ROLLO, sube=0.0):
    """c: posición (en y local) del frente del rollo. Lo que está antes de c se enrolla alrededor de un cilindro de radio R0."""
    for ob in (ESTERA, HILOS):
        rep = REPOSO[ob.name]; vs = ob.data.vertices
        for v, p in zip(vs, rep):
            if c is None or p.y >= c: v.co = p; continue
            a = c - p.y; R = R0 + 0.004 * a / (2 * math.pi * R0); th = a / R; h = p.z
            rr = R - h + EST_T
            v.co = (p.x, c - rr * math.sin(th), R + EST_T - rr * math.cos(th) + sube)
        ob.data.update()

# ---------------------------------------------------------------- tabla de cortar, cuchillo, cuencos
MAT_TABLA = mat_pbr("tabla", "plywood", 0.35, tinte=(1.35, 1.28, 1.15), rough_mul=0.9)
TABLA_C = Vector((-0.36, 0.06, Z))
TABLA = caja("tabla", TABLA_C.x - 0.17, TABLA_C.x + 0.17, TABLA_C.y - 0.11, TABLA_C.y + 0.11, Z, Z + 0.018, MAT_TABLA, bisel=0.006)
TZ = Z + 0.018
CUCHILLO = imp(A + "cuchillo.glb"); CUCHILLO.scale = (0.75, 0.75, 0.75)

MAT_CERAMICA = mat_liso("ceramica", (0.92, 0.92, 0.9), 0.12, coat=0.4)
def cuenco(nombre, r=0.05, alto=0.035):
    pf = [(0.0, 0.0), (r * 0.55, 0.0), (r * 0.62, 0.004), (r * 0.9, alto * 0.45), (r, alto), (r - 0.003, alto + 0.0015), (r - 0.006, alto),
          (r * 0.86, alto * 0.45), (r * 0.5, 0.006), (0.0, 0.006)]
    o = torno(nombre, pf, 48, tapa_abajo=False, mats=[MAT_CERAMICA]); return o

# ---------------------------------------------------------------- comida: materiales
MAT_QUESO = con_ruido(mat_liso("queso", (1.0, 0.40, 0.0), 0.32, sss=0.08, radio=(0.006, 0.003, 0.001), coat=0.15), 60, 0.04, (0.95, 0.38, 0.0), dist=0.0004)
MAT_PAPA = con_ruido(mat_liso("papa", (0.85, 0.42, 0.04), 0.45, sss=0.0, radio=(0.004, 0.002, 0.001)), 90, 0.35, (0.55, 0.24, 0.04), (0.45, 0.85), dist=0.0005)
MAT_CARNE = con_ruido(mat_liso("carne", (0.14, 0.045, 0.018), 0.5, coat=0.1), 160, 0.7, (0.035, 0.014, 0.008), (0.3, 0.7), dist=0.0012)
MAT_CARNE_IN = con_ruido(mat_liso("carne_in", (0.24, 0.11, 0.06), 0.55), 300, 0.8, (0.12, 0.05, 0.03), (0.3, 0.7), dist=0.0008)
MAT_PEPINO = mat_liso("pepino", (0.30, 0.40, 0.08), 0.25, sss=0.3, radio=(0.003, 0.004, 0.001), coat=0.4)
nt = MAT_PEPINO.node_tree; bs = nt.nodes["Principled BSDF"]
g = nt.nodes.new("ShaderNodeTexGradient"); g.gradient_type = 'SPHERICAL'; tc = nt.nodes.new("ShaderNodeTexCoord")
mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (55, 55, 55); nt.links.new(tc.outputs["Object"], mp.inputs[0]); nt.links.new(mp.outputs[0], g.inputs[0])
cr = nt.nodes.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].color = (0.18, 0.28, 0.04, 1); cr.color_ramp.elements[1].color = (0.62, 0.66, 0.22, 1)
cr.color_ramp.elements[0].position = 0.15; cr.color_ramp.elements[1].position = 0.6
nt.links.new(g.outputs[1], cr.inputs[0]); nt.links.new(cr.outputs[0], bs.inputs["Base Color"])
MAT_CEBOLLA = con_ruido(mat_liso("cebolla", (0.48, 0.12, 0.38), 0.25, sss=0.4, radio=(0.004, 0.002, 0.003), coat=0.3), 200, 0.15, (0.86, 0.76, 0.84), (0.3, 0.7))
MAT_LECHUGA = con_ruido(mat_liso("lechuga", (0.16, 0.50, 0.03), 0.4, sss=0.15, radio=(0.003, 0.006, 0.001), coat=0.2), 70, 0.3, (0.45, 0.72, 0.12), (0.45, 0.75), dist=0.0006)
MAT_SESAMO = mat_liso("sesamo", (0.88, 0.78, 0.55), 0.4)
MAT_SALSA = con_ruido(mat_liso("salsa", (0.95, 0.50, 0.16), 0.22, sss=0.3, radio=(0.004, 0.002, 0.001), coat=0.5), 30, 0.08, (0.86, 0.44, 0.2))

# ---------------------------------------------------------------- comida: piezas
def jitter(me, amp, esc=60.0, semilla=0.0):
    for v in me.vertices:
        n = noise.noise(v.co * esc + Vector((semilla, semilla * 2, semilla * 3)))
        v.co += v.co.normalized() * amp * n if v.co.length > 1e-6 else Vector()
def cubo_sub(nombre, sx, sy, sz, cortes=2):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cortes, use_grid_fill=True)
    for v in bm.verts: v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    me = bpy.data.meshes.new(nombre); bm.to_mesh(me); bm.free(); return me
def pieza(nombre, me, mat, bisel=0.0):
    o = nuevo(nombre, me); me.materials.append(mat); suave(o)
    if bisel: b = o.modifiers.new("b", 'BEVEL'); b.width = bisel; b.segments = 2; b.limit_method = 'ANGLE'
    return o

def queso(nombre="queso", lado=0.165, grosor=0.0022):
    me = cubo_sub(nombre, lado, lado, grosor, 10)
    o = pieza(nombre, me, MAT_QUESO, 0.0008); return o
def papa(nombre, largo):
    me = cubo_sub(nombre, 0.0072, 0.0072, largo, 3); jitter(me, 0.0006, 90, rnd.random() * 9)
    for v in me.vertices:
        if abs(v.co.z) > largo * 0.45: v.co.x *= 0.9; v.co.y *= 0.9
    return pieza(nombre, me, MAT_PAPA, 0.0012)
def trozo(nombre, s=0.014, mat=None):
    me = cubo_sub(nombre, s * rnd.uniform(0.8, 1.2), s * rnd.uniform(0.7, 1.1), s * rnd.uniform(0.45, 0.7), 2)
    jitter(me, s * 0.35, 110, rnd.random() * 9)
    return pieza(nombre, me, mat or MAT_CARNE, s * 0.08)
def pepinillo(nombre, r=0.0135, h=0.0032):
    pf = [(0.0, -h / 2)] + [(r, -h / 2), (r * 1.02, 0), (r, h / 2)] + [(0.0, h / 2)]
    o = torno(nombre, pf, 40, tapa_abajo=False, mats=[MAT_PEPINO])
    for v in o.data.vertices:
        a = math.atan2(v.co.y, v.co.x); k = 1 + 0.035 * math.sin(a * 14)
        v.co.x *= k; v.co.y *= k; v.co.z += 0.0006 * math.sin(a * 3 + 1)
    return o
def dado_cebolla(nombre, s=0.0062):
    me = cubo_sub(nombre, s * rnd.uniform(0.8, 1.2), s * rnd.uniform(0.8, 1.2), s * rnd.uniform(0.35, 0.6), 1)
    jitter(me, s * 0.08, 200, rnd.random() * 9)
    return pieza(nombre, me, MAT_CEBOLLA, s * 0.08)
def hoja_lechuga(nombre, l=0.034, w=0.011):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=14, y_segments=6, size=0.5)
    me = bpy.data.meshes.new(nombre); bm.to_mesh(me); bm.free(); s = rnd.random() * 9
    for v in me.vertices:
        x, y = v.co.x * l, v.co.y * w * (1 - 0.3 * abs(v.co.x * 2))
        z = 0.0035 * noise.noise(Vector((x * 120 + s, y * 120, s))) + 0.002 * math.sin(x * 260 + s)
        v.co = (x, y, z)
    o = pieza(nombre, me, MAT_LECHUGA); so = o.modifiers.new("g", 'SOLIDIFY'); so.thickness = 0.0007
    return o
def sesamo(nombre):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=5, radius=0.001)
    for v in bm.verts: v.co = Vector((v.co.x * 1.0, v.co.y * 0.6, v.co.z * 0.35))
    me = bpy.data.meshes.new(nombre); bm.to_mesh(me); bm.free(); return pieza(nombre, me, MAT_SESAMO)

# carne entera hecha de trozos (para picarla): disco cortado en celdas
def hamburguesa(centro, r=0.048, h=0.013, n=3, nombre="hamb"):
    piezas = []; paso = 2 * r / n
    for i in range(n):
        for j in range(n):
            bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=64, radius1=r, radius2=r * 0.97, depth=h)
            bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-6], cuts=3)
            x0, y0 = -r + i * paso, -r + j * paso
            for co, no in (((x0, 0, 0), (-1, 0, 0)), ((x0 + paso, 0, 0), (1, 0, 0)), ((0, y0, 0), (0, -1, 0)), ((0, y0 + paso, 0), (0, 1, 0))):
                if (no[0] < 0 and i == 0) or (no[0] > 0 and i == n - 1) or (no[1] < 0 and j == 0) or (no[1] > 0 and j == n - 1): continue
                geo = bm.verts[:] + bm.edges[:] + bm.faces[:]
                res = bmesh.ops.bisect_plane(bm, geom=geo, plane_co=co, plane_no=no, clear_outer=True)
                bordes = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
                if bordes: bmesh.ops.holes_fill(bm, edges=bordes)
            if not bm.verts: bm.free(); continue
            cen = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
            for v in bm.verts:
                v.co -= Vector((cen.x, cen.y, 0))
                v.co.z += 0.0012 * noise.noise(Vector((v.co.x + cen.x, v.co.y + cen.y, 0)) * 120)
            me = bpy.data.meshes.new(nombre); bm.to_mesh(me); bm.free()
            o = nuevo(f"{nombre}_{i}{j}", me); me.materials.append(MAT_CARNE); suave(o)
            o.location = Vector(centro) + Vector((cen.x, cen.y, h / 2)); piezas.append(o)
    return piezas

# ---------------------------------------------------------------- caja de papas PAPOTAS, botella SALSA MEGA, tubo EMPUJA POP, palo
MAT_CAJA = mat_img("caja_papas", TX + "caja_papas.png", 0.45, proy=('X', 'Z', 1 / 0.10, 1 / 0.115, 0.5, 0.02))
MAT_CAJA_IN = mat_liso("caja_in", (0.85, 0.15, 0.12), 0.6)
def caja_papas():
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        top = v.co.z > 0
        v.co = Vector((v.co.x * (0.10 if top else 0.075), v.co.y * (0.045 if top else 0.03), (v.co.z + 0.5) * 0.11))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z > 0.1], context='FACES')
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=8, use_grid_fill=True)
    for v in bm.verts:   # borde de arriba curvo (como las cajas de papas)
        if v.co.z > 0.06: v.co.z += 0.012 * math.cos(v.co.x / 0.05 * math.pi / 2) * (1 if abs(v.co.y) > 0.01 else 0)
    me = bpy.data.meshes.new("caja_papas"); bm.to_mesh(me); bm.free(); o = nuevo("caja_papas", me)
    me.materials.append(MAT_CAJA); me.materials.append(MAT_CAJA_IN)
    so = o.modifiers.new("g", 'SOLIDIFY'); so.thickness = 0.0012; so.material_offset = 1; so.offset = -1
    return o
CAJA = caja_papas()
PAPAS_CAJA = []
for i in range(22):
    p = papa("papa_caja", rnd.uniform(0.07, 0.095)); p.parent = CAJA
    p.location = (rnd.uniform(-0.04, 0.04), rnd.uniform(-0.016, 0.016), 0.075 + rnd.uniform(-0.01, 0.015))
    p.rotation_euler = (rnd.uniform(-0.25, 0.25), rnd.uniform(-0.3, 0.3), rnd.uniform(0, 3)); PAPAS_CAJA.append(p)

MAT_BOTELLA = mat_img("botella", TX + "salsa.png", 0.22, coat=0.6)
MAT_TAPA = mat_liso("tapa_botella", (0.55, 0.06, 0.05), 0.3, coat=0.3)
def botella():
    pf = [(0.0, 0.0), (0.026, 0.0), (0.029, 0.004), (0.03, 0.02), (0.0295, 0.11), (0.027, 0.125), (0.02, 0.135), (0.012, 0.14)]
    b = torno("botella", pf, 48, mats=[MAT_BOTELLA])
    t = torno("tapa_botella", [(0.0124, 0.138), (0.0128, 0.152), (0.009, 0.158), (0.004, 0.172), (0.0018, 0.18), (0.0, 0.18)], 32, tapa_abajo=False, mats=[MAT_TAPA])
    t.parent = b; return b
BOTELLA = botella(); BOTELLA_PUNTA = 0.18          # la punta queda a 0.18 del origen sobre el eje z

MAT_TUBO = mat_img("tubo", TX + "tubo.png", 0.55)
MAT_CARTON = con_ruido(mat_liso("carton", (0.82, 0.72, 0.58), 0.8), 200, 0.2, (0.7, 0.6, 0.46))
TUBO_R, TUBO_H = 0.0385, 0.19
def tubo():
    o = torno("tubo", [(TUBO_R, 0.0), (TUBO_R, TUBO_H)], 64, tapa_abajo=False, mats=[MAT_TUBO, MAT_CARTON])
    so = o.modifiers.new("g", 'SOLIDIFY'); so.thickness = 0.0016; so.material_offset = 1; so.offset = -1
    return o
TUBO = tubo()
MAT_PALO = con_ruido(mat_liso("palo", (0.78, 0.6, 0.38), 0.6), 30, 0.2, (0.66, 0.48, 0.28))
MAT_EMBOLO = mat_liso("embolo", (0.06, 0.06, 0.06), 0.35)
def palo():
    p = torno("palo", [(0.0055, -0.30), (0.0055, 0.0)], 20, mats=[MAT_PALO], tapa_abajo=True, tapa_arriba=True)
    e = torno("embolo", [(0.0, -0.004), (0.033, -0.004), (0.034, 0.0), (0.033, 0.004), (0.0, 0.004)], 48, tapa_abajo=False, mats=[MAT_EMBOLO])
    e.parent = p; return p
PALO = palo()

# ---------------------------------------------------------------- el rollo final (queso por fuera, tapas con la espiral)
MAT_TAPA_ROLLO = mat_img("tapa_rollo", TX + "tapa_rollo.png", 0.45, proy=('X', 'Y', 1 / (2 * R_ROLLO), 1 / (2 * R_ROLLO), 0.5, 0.5))
ROLLO_L = 0.165
def rollo():
    pf = [(0.0, -ROLLO_L / 2), (R_ROLLO * 0.97, -ROLLO_L / 2), (R_ROLLO, -ROLLO_L / 2 + 0.004)] + \
         [(R_ROLLO * (1 + 0.012 * math.sin(k * 2.3) + 0.008 * math.sin(k * 5.1)), -ROLLO_L / 2 + 0.004 + (ROLLO_L - 0.008) * k / 24) for k in range(1, 24)] + \
         [(R_ROLLO, ROLLO_L / 2 - 0.004), (R_ROLLO * 0.97, ROLLO_L / 2), (0.0, ROLLO_L / 2)]
    o = torno("rollo", pf, 64, tapa_abajo=False, mats=[MAT_QUESO, MAT_TAPA_ROLLO])
    for p in o.data.polygons:
        if abs(p.normal.z) > 0.8: p.material_index = 1
    # algo que asoma por la punta de arriba: lechuga, papa, carne
    for k in range(7):
        a = k * 0.9; rr = rnd.uniform(0.004, 0.022)
        if k % 3 == 0: q = hoja_lechuga("asoma_lechuga", 0.022, 0.009); q.rotation_euler = (rnd.uniform(1.2, 1.9), 0, a)
        elif k % 3 == 1: q = papa("asoma_papa", 0.02); q.rotation_euler = (rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), a)
        else: q = trozo("asoma_carne", 0.011); q.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), a)
        q.parent = o; q.location = (rr * math.cos(a), rr * math.sin(a), ROLLO_L / 2 + 0.002)
    return o
ROLLO = rollo()

# ---------------------------------------------------------------- cuencos de ingredientes al fondo (como la referencia)
def llenar_cuenco(c, base, n, z0, z1, rad):
    out = []
    for i in range(n):
        o = base(); a = rnd.uniform(0, 6.3); r = rad * math.sqrt(rnd.random())
        o.location = Vector(c) + Vector((r * math.cos(a), r * math.sin(a), rnd.uniform(z0, z1))); o.rotation_euler = (rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5), rnd.uniform(0, 6.3))
        out.append(o)
    return out
CUENCOS = {}
for nombre, pos, base, n in (("cebolla", (-0.13, 0.27), lambda: dado_cebolla("c_ceb"), 70), ("pepino", (0.03, 0.31), lambda: pepinillo("c_pep"), 14),
                             ("lechuga", (0.19, 0.27), lambda: hoja_lechuga("c_lech"), 22), ("sesamo", (0.31, 0.17), lambda: sesamo("c_ses"), 160)):
    r = 0.034 if nombre == "sesamo" else 0.05
    b = cuenco("cuenco_" + nombre, r, 0.025 if nombre == "sesamo" else 0.035); b.location = (pos[0], pos[1], Z)
    cont = llenar_cuenco((pos[0], pos[1], Z + 0.012), base, n, 0.0, 0.016 if nombre != "sesamo" else 0.004, r * 0.65)
    for o in cont: o.parent = b; o.location -= b.location
    CUENCOS[nombre] = b

# ---------------------------------------------------------------- render / cámara
sc.render.engine = 'CYCLES'; sc.cycles.samples = 32
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Punchy'; sc.view_settings.exposure = -0.9
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
cam = nuevo("cam", bpy.data.cameras.new("cam")); sc.camera = cam
cam.data.dof.use_dof = True; cam.data.sensor_width = 36; cam.data.clip_start = 0.005
def mirar(pos, obj, lens=35, foco=None, fst=2.8):
    cam.location = Vector(pos); cam.rotation_euler = (Vector(obj) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens; cam.data.dof.focus_distance = ((Vector(foco) if foco else Vector(obj)) - Vector(pos)).length
    cam.data.dof.aperture_fstop = fst

# ---------------------------------------------------------------- la pila de ingredientes sobre el queso (posiciones finales por capas)
def rayo(x, y):
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, nor, idx, ob, mt = sc.ray_cast(dg, Vector((x, y, Z + 0.4)), Vector((0, 0, -1)))
    return loc.z if hit else Z
def capa(nombre, n, base, area, alto_extra, rot_fn, dentro=None):
    """crea n piezas apoyadas (por rayos) sobre lo que ya hay; devuelve [(obj, pos, rot)]"""
    bpy.context.view_layer.update(); out = []
    for i in range(n):
        while True:
            x, y = rnd.uniform(-area[0], area[0]), rnd.uniform(-area[1], area[1])
            if not dentro or dentro(x, y): break
        z = rayo(x, y) + alto_extra
        o = base(); o.location = (x, y, z); o.rotation_euler = rot_fn(); out.append([o, Vector((x, y, z)), o.rotation_euler.copy()])
    return out
QUESO = queso(); QUESO.location = (0, 0, Z + EST_T + 0.0013 + 0.0002)
def montaña(x, y): return (x / 0.075) ** 2 + (y / 0.075) ** 2 < 1.0
PILA = {}
PILA["papas"] = capa("papas", 150, lambda: papa("p_papa", rnd.uniform(0.012, 0.026)), (0.074, 0.074), 0.0028,
                     lambda: Euler((math.pi / 2 + rnd.uniform(-0.2, 0.2), rnd.uniform(-0.2, 0.2), rnd.uniform(0, 6.3))))
CY_SALSA1 = None
PILA["carne"] = capa("carne", 95, lambda: trozo("p_carne", rnd.uniform(0.011, 0.016)), (0.07, 0.07), 0.004,
                     lambda: Euler((rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), rnd.uniform(0, 6.3))), montaña)
PILA["pepino"] = capa("pepino", 14, lambda: pepinillo("p_pep", 0.016), (0.055, 0.055), 0.0025,
                      lambda: Euler((rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25), rnd.uniform(0, 6.3))), montaña)
PILA["cebolla"] = capa("cebolla", 55, lambda: dado_cebolla("p_ceb"), (0.062, 0.062), 0.002,
                       lambda: Euler((rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), rnd.uniform(0, 6.3))), montaña)
PILA["lechuga"] = capa("lechuga", 32, lambda: hoja_lechuga("p_lech"), (0.06, 0.06), 0.003,
                       lambda: Euler((rnd.uniform(-0.35, 0.35), rnd.uniform(-0.35, 0.35), rnd.uniform(0, 6.3))), montaña)
PILA["sesamo"] = capa("sesamo", 220, lambda: sesamo("p_ses"), (0.065, 0.065), 0.0008,
                      lambda: Euler((rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), rnd.uniform(0, 6.3))), montaña)

# ---------------------------------------------------------------- salsas en zigzag apoyadas sobre la pila
def zigzag(nombre, ancho, largo, vueltas, radio, ignorar=()):
    bpy.context.view_layer.update()
    for o in ignorar: o.hide_viewport = True
    bpy.context.view_layer.update()
    cu = bpy.data.curves.new(nombre, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = radio; cu.bevel_resolution = 4
    cu.bevel_factor_mapping_end = 'SPLINE'; cu.use_fill_caps = True
    sp = cu.splines.new('POLY'); N = 300; sp.points.add(N - 1); pts = []
    for k in range(N):
        u = k / (N - 1); y = -largo / 2 + largo * u; x = (ancho / 2) * math.sin(u * vueltas * 2 * math.pi)
        z = max(rayo(x + dx, y + dy) for dx, dy in ((0, 0), (0.003, 0), (-0.003, 0), (0, 0.003), (0, -0.003))) + radio * 0.55
        p = (x, y, z); sp.points[k].co = (*p, 1); pts.append(Vector(p))
    for o in ignorar: o.hide_viewport = False
    o = nuevo(nombre, cu); cu.materials.append(MAT_SALSA)
    return o, pts
todo_pila = lambda *ks: [x[0] for k in ks for x in PILA[k]]
SALSA1, PTS1 = zigzag("salsa1", 0.11, 0.13, 6.5, 0.0027, ignorar=todo_pila("carne", "pepino", "cebolla", "lechuga", "sesamo"))
SALSA2, PTS2 = zigzag("salsa2", 0.09, 0.11, 5.5, 0.0026, ignorar=todo_pila("sesamo"))

ESCONDIBLES = [CUCHILLO, CAJA, BOTELLA, TUBO, PALO, ROLLO, SALSA1, SALSA2, QUESO] + [x[0] for k in PILA for x in PILA[k]]
def todo_oculto():
    for o in ESCONDIBLES: mostrar(o, False)
