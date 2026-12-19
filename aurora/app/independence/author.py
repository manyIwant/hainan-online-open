"""Original metric figures and street modules. Execute in a dedicated Blender background session."""

import json
import random
from math import cos, exp, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector

assert bpy.app.background
root = Path(__file__).parent / "library"
entries = {}


def xyz(p):
    return (p[0], -p[2], p[1])


def start():
    global points, faces, colors, weights, mats
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    bpy.context.preferences.filepaths.save_version = 0
    points = []
    faces = []
    colors = []
    weights = []
    mats = {}


def tint(hexcode, rough=0.78, metal=0):
    c = tuple((int(hexcode[j : j + 2], 16) / 255) ** 2.2 for j in (0, 2, 4)) + (1,)
    mat = bpy.data.materials.new(hexcode)
    mat.diffuse_color = c
    mat.use_nodes = True
    bs = mat.node_tree.nodes.get("Principled BSDF")
    for k, v in [("Base Color", c), ("Roughness", rough), ("Metallic", metal)]:
        bs.inputs[k].default_value = v
    mats[hexcode] = mat
    return hexcode


def loft(rows, m, b="", n=32, form=None):
    base = len(points)
    for j, (x, y, z, w, d) in enumerate(rows):
        for i in range(n):
            a = i * 2 * pi / n
            p = [x + w * cos(a), y, z + d * sin(a)]
            if form:
                form(p, a, j)
            points.append(xyz(p))
            weights.append(b(p) if callable(b) else {b: 1})
            if j:
                u = base + n * j + i
                v = base + n * j + (i + 1) % n
                faces.append((u - n, u, v, v - n))
                colors.append(m)
    faces.extend(
        [
            tuple(range(base, base + n)),
            tuple(reversed(range(len(points) - n, len(points)))),
        ]
    )
    colors.extend([m, m])


def egg(x, y, z, w, h, d, m, b="", n=20):
    loft(
        [
            (
                x,
                y - h * cos(pi * i / 14),
                z,
                max(0.0001, w * sin(pi * i / 14)),
                max(0.0001, d * sin(pi * i / 14)),
            )
            for i in range(15)
        ],
        m,
        b,
        n,
    )


def tube(a, b, r, m, j="", end=None, n=12):
    v = Vector(b) - Vector(a)
    u = v.orthogonal().normalized()
    w = u.cross(v.normalized())

    def bend(p, t, i):
        p[:] = (
            Vector(a)
            + v * i
            + (cos(t) * u + sin(t) * w) * (end if end != None and i else r)
        )

    loft([(0, 0, 0, 0, 0)] * 2, m, j, n, bend)


def box(x, y, z, w, h, d, m):
    def corner(p, t, i):
        p[0] = x + (0.5 if cos(t + pi / 4) > 0 else -0.5) * w
        p[2] = z + (0.5 if sin(t + pi / 4) > 0 else -0.5) * d

    loft([(0, y - h / 2, 0, 0, 0), (0, y + h / 2, 0, 0, 0)], m, n=4, form=corner)


def finish(key, bones=None, anchors=None):
    mesh = bpy.data.meshes.new(key)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(key, mesh)
    bpy.context.collection.objects.link(obj)
    for mat in mats.values():
        mesh.materials.append(mat)
    for poly, col in zip(mesh.polygons, colors):
        poly.material_index = list(mats).index(col)
        poly.use_smooth = bool(bones) and len(poly.vertices) <= 4
    cat = "adult" if bones else "street"
    if bones:
        bpy.ops.object.armature_add(enter_editmode=True)
        arm = bpy.context.object
        arm.name = "IslandRig"
        data = arm.data.edit_bones
        data.remove(data[0])
        for name, (a, b, parent) in bones.items():
            bone = data.new(name)
            bone.head = xyz(a)
            bone.tail = xyz(b)
            if parent:
                bone.parent = data[parent]
        bpy.ops.object.mode_set(mode="OBJECT")
        groups = {k: obj.vertex_groups.new(name=k) for k in bones}
        for i, ws in enumerate(weights):
            for k, val in ws.items():
                if val:
                    groups[k].add([i], val, "REPLACE")
        obj.parent = arm
        obj.modifiers.new("IslandSkin", "ARMATURE").object = arm
    path = root / cat / key
    path.mkdir(exist_ok=True, parents=True)

    def save(ext):
        return str(path / (key + ext))

    bpy.ops.wm.save_as_mainfile(filepath=save(".blend"))
    bpy.ops.export_scene.gltf(
        filepath=save(".glb"),
        export_format="GLB",
        export_animations=False,
        export_yup=True,
    )
    axes = [(x, z, -y) for x, y, z in points]
    entries[cat + "_" + key] = dict(
        url=cat + "/" + key + "/" + key + ".glb",
        blend=cat + "/" + key + "/" + key + ".blend",
        category="person" if bones else "prop",
        bounds=[[round(fn(v), 4) for v in zip(*axes)] for fn in (min, max)],
        anchors=anchors or {},
        rig="island-1" if bones else None,
    )


def person(key, shirt, pants, hair, complexion, build, elder=False):
    start()
    random.seed(28)
    skin = tint(complexion, 0.62)
    top = tint(shirt)
    leg = tint(pants)
    dark = tint(hair)
    shoe = tint("443831")
    trim = tint("e7dfca")
    eye = tint("302421", 0.32)
    lip = tint("935447")
    shade = tint("643e33")
    iris = tint("efe3ce")
    bones = {
        "Pelvis": ((0, 0.94, 0), (0, 1.03, 0), None),
        "Chest": ((0, 1.03, 0), (0, 1.48, 0), "Pelvis"),
        "Head": ((0, 1.48, 0), (0, 1.73, 0), "Chest"),
    }

    def folds(p, a, j):
        p[2] += 0.0024 * sin(11 * a + 0.7 * j) + 0.0017 * cos(5 * a - j)

    def body(rows, m, b):
        loft([(0, y, z, w * build, d) for y, w, d, z in rows], m, b, 48, folds)

    body(
        [
            (0.887, 0.124, 0.085, 0.018),
            (0.946, 0.17, 0.119, 0.009),
            (1.053, 0.152, 0.103, 0),
        ],
        leg,
        "Pelvis",
    )
    body(
        [
            (1.005, 0.176, 0.124, 0),
            (1.018, 0.178, 0.124, 0),
            (1.027, 0.17, 0.119, 0),
            (1.075, 0.166, 0.118, -0.006),
            (1.099, 0.17, 0.121, -0.007),
            (1.16, 0.156, 0.113, 0),
            (1.25, 0.172, 0.116, 0),
            (1.321, 0.19, 0.127, -0.004),
            (1.374, 0.205, 0.117, 0),
            (1.413, 0.223, 0.096, 0),
            (1.443, 0.183, 0.081, 0),
            (1.472, 0.079, 0.077, 0),
        ],
        top,
        "Chest",
    )
    loft(
        [
            (0, 1.435, 0, 0.066, 0.061),
            (0, 1.514, 0, 0.053, 0.059),
            (0, 1.56, 0, 0.055, 0.056),
        ],
        skin,
        "Chest",
    )
    loft([(0, 1.454, 0, 0.086, 0.085), (0, 1.485, 0, 0.072, 0.07)], trim, "Chest")
    # Placket, contrasting welt, collar and patch pocket follow the chest, not the arms.
    edge = tint({"chen": "87562e", "lin": "225853", "wu": "546a74"}[key])
    if key != "lin":
        for sign in [-1, 1]:
            tube(
                (sign * 0.061, 1.465, -0.058),
                (sign * 0.034, 1.393, -0.105),
                0.024,
                top,
                "Chest",
                0.007,
            )
            tube(
                (sign * 0.063, 1.457, -0.078),
                (sign * 0.036, 1.394, -0.111),
                0.0025,
                edge,
                "Chest",
            )
        tube((0, 1.407, -0.108), (0, 1.316, -0.133), 0.006, edge, "Chest")
        for i in range(3):
            egg(
                0,
                1.397 - 0.039 * i,
                -0.115 - 0.012 * i,
                0.005,
                0.005,
                0.004,
                trim,
                "Chest",
            )
        for i in range(3):
            tube(
                (0.044, 1.34 - 0.006 * i, -0.128),
                (0.125, 1.34 - 0.006 * i, -0.101),
                0.003,
                edge,
                "Chest",
            )
        tube((0.044, 1.33, -0.128), (0.044, 1.254, -0.117), 0.0015, edge, "Chest")
        tube((0.044, 1.254, -0.117), (0.12, 1.254, -0.089), 0.0015, edge, "Chest")
    else:
        for i in range(3):
            loft(
                [(0, y - i * 0.014, 0, 0.16 * build, 0.121) for y in [1.16, 1.165]],
                trim,
                "Chest",
            )
        tube((-0.09, 1.435, -0.073), (0.12, 1.015, -0.11), 0.014, shoe, "Chest")
        egg(0.127, 1.013, -0.105, 0.084, 0.075, 0.044, shoe, "Pelvis")
    for sign in [-1, 1]:
        egg(sign * 0.202 * build, 1.373, 0, 0.077, 0.067, 0.079, top, "Chest")

    def facial(p, a, j):
        x, y, z = p
        if z < -0.025:

            def g(cx, cy, wx, wy):
                return exp(-(((abs(x) - cx) / wx) ** 2) - ((y - cy) / wy) ** 2)

            p[2] += (
                0.007 * g(0.032, 1.616, 0.022, 0.012)
                - 0.007 * g(0.043, 1.592, 0.026, 0.019)
                - 0.005 * g(0.028, 1.635, 0.03, 0.009)
                - 0.004 * g(0, 1.555, 0.03, 0.017)
            )

    rows = [
        (1.504, 0.022, 0.025, -0.054),
        (1.516, 0.042, 0.05, -0.036),
        (1.54, 0.061, 0.069, -0.019),
        (1.565, 0.071, 0.084, -0.005),
        (1.59, 0.076, 0.092, 0.001),
        (1.62, 0.078, 0.094, 0.002),
        (1.66, 0.079, 0.093, 0.004),
        (1.69, 0.071, 0.084, 0.006),
        (1.718, 0.05, 0.061, 0.006),
        (1.731, 0.014, 0.022, 0),
    ]
    loft(
        [
            (0, y, z, w, d)
            for l, r in zip(rows, rows[1:])
            for i in range(6)
            for y, w, d, z in [[a + (b - a) * i / 6 for a, b in zip(l, r)]]
        ],
        skin,
        "Head",
        72,
        facial,
    )
    loft(
        [
            (0, 1.573, -0.095, 0.009, 0.007),
            (0, 1.58, -0.099, 0.015, 0.015),
            (0, 1.59, -0.101, 0.011, 0.014),
            (0, 1.63, -0.089, 0.007, 0.005),
        ],
        skin,
        "Head",
    )
    for y in [1.548, 1.555]:
        egg(0, y, -0.092, 0.022, 0.004, 0.005, lip, "Head")
    tube((-0.021, 1.552, -0.097), (0.021, 1.552, -0.097), 0.00092, shade, "Head")
    egg(0, 1.682, 0.013, 0.084, 0.063, 0.094, dark, "Head", 44)
    egg(0, 1.633, 0.056, 0.077, 0.084, 0.059, dark, "Head", 44)
    for i in range(22):
        x = (i - 11) * 0.006
        egg(
            x,
            1.684 + random.random() * 0.009,
            -0.065 + 6 * x * x,
            0.019,
            0.031,
            0.026,
            dark,
            "Head",
        )
    if key == "lin":
        egg(0, 1.622, 0.119, 0.051, 0.054, 0.051, dark, "Head")
    for sign, s in [(-1, "L"), (1, "R")]:
        x = sign * 0.032
        egg(x, 1.615, -0.081, 0.014, 0.0047, 0.006, iris, "Head")
        for i in range(9):
            u = 0.018 + i * 0.003
            tube(
                (sign * u, 1.614 + 0.006 * sin(i * 0.35), -0.093 + u * u * 4.7),
                (
                    sign * (u + 0.003),
                    1.614 + 0.006 * sin((i + 1) * 0.35),
                    -0.093 + (u + 0.003) ** 2 * 4.7,
                ),
                0.0016,
                shade,
                "Head",
            )
        if elder:
            for i in range(24):

                def rim(a):
                    return (x + 0.022 * cos(a), 1.615 + 0.016 * sin(a), -0.102)

                tube(rim(i * pi / 12), rim((i + 1) * pi / 12), 0.0014, shoe, "Head")
            tube(
                (0, 1.617, -0.104), (0.012 * sign, 1.617, -0.102), 0.0014, shoe, "Head"
            )
            tube(
                (0.054 * sign, 1.615, -0.102),
                (0.08 * sign, 1.614, 0),
                0.0014,
                shoe,
                "Head",
            )
        egg(x, 1.615, -0.087, 0.005, 0.005, 0.003, eye, "Head")
        egg(x + 0.001, 1.617, -0.09, 0.001, 0.001, 0.0006, trim, "Head")
        for i in range(6):
            u = 0.012 + i * 0.007
            tube(
                (sign * u, 1.631 + 0.005 * sin(i * 0.56), -0.094 + 2.9 * u * u),
                (
                    sign * (u + 0.007),
                    1.631 + 0.005 * sin((i + 1) * 0.56),
                    -0.094 + 2.9 * (u + 0.007) ** 2,
                ),
                0.0027,
                dark,
                "Head",
            )
        egg(0.078 * sign, 1.595, 0, 0.013, 0.029, 0.016, skin, "Head")
        egg(0.086 * sign, 1.596, -0.005, 0.006, 0.016, 0.009, lip, "Head")
        egg(0.073 * sign, 1.65, 0.009, 0.011, 0.042, 0.055, dark, "Head")
        if elder:
            for j in range(2):
                tube(
                    (x, 1.599 - j * 0.004, -0.086),
                    (sign * 0.054, 1.602 - j * 0.004, -0.072),
                    0.00065,
                    lip,
                    "Head",
                )
        hip = 0.096 * sign
        arm = 0.221 * sign * build

        def limb(name, x, ys, parent):
            for a, b, t, u in zip(name, name[1:] + [""], ys, ys[1:]):
                bones[a + s] = ((x, t, 0), (x, u, 0), parent)
                parent = a + s

        limb(["Thigh", "Shin", "Foot"], hip, [0.94, 0.505, 0.085, 0.026], "Pelvis")
        limb(["Arm", "Elbow", "Hand"], arm, [1.406, 1.105, 0.846, 0.69], "Chest")

        def joint(a, b, y, h):
            def weights(p):
                f = max(0, min(1, 0.5 + (p[1] - y) / h))
                return {a + s: f, b + s: 1 - f}

            return weights

        def sleeve(x, rows, m, b):
            loft(
                [(x, y, z, w, d) for y, w, d, z in rows],
                m,
                b,
                32,
                folds if m in [leg, top] else None,
            )

        sleeve(
            hip,
            [
                (0.088, 0.052, 0.055, 0),
                (0.119, 0.056, 0.064, 0),
                (0.133, 0.052, 0.06, 0.002),
                (0.185, 0.049, 0.054, 0),
                (0.33, 0.063, 0.077, 0.012),
                (0.425, 0.058, 0.064, 0),
                (0.478, 0.061, 0.072, 0),
                (0.505, 0.064, 0.074, -0.003),
                (0.53, 0.064, 0.072, 0),
                (0.56, 0.066, 0.076, 0),
                (0.69, 0.076, 0.091, 0),
                (0.815, 0.086, 0.1, 0),
                (0.917, 0.088, 0.11, 0.009),
                (0.965, 0.079, 0.097, 0),
            ],
            leg,
            joint("Thigh", "Shin", 0.505, 0.105),
        )
        for y, m in [(0.012, trim), (0.034, shoe)]:
            sleeve(
                hip,
                [
                    (y, 0.054, 0.133, -0.065),
                    (y + 0.021, 0.055, 0.135, -0.065),
                    (y + 0.031, 0.054, 0.128, -0.065),
                ]
                + (
                    [(0.086, 0.051, 0.087, -0.024), (0.109, 0.049, 0.061, 0)]
                    if m == shoe
                    else []
                ),
                m,
                "Foot" + s,
            )
        sleeve(
            arm,
            [
                (0.83, 0.028, 0.029, 0),
                (0.88, 0.029, 0.032, 0),
                (0.983, 0.041, 0.044, 0),
                (1.045, 0.044, 0.047, 0),
                (1.079, 0.037, 0.04, 0),
                (1.105, 0.04, 0.042, 0),
                (1.134, 0.041, 0.045, 0),
                (1.22, 0.049, 0.055, 0),
                (1.32, 0.05, 0.052, 0),
            ],
            skin,
            joint("Arm", "Elbow", 1.105, 0.085),
        )
        sleeve(
            arm,
            [
                (1.195, 0.061, 0.066, 0),
                (1.21, 0.062, 0.066, 0),
                (1.23, 0.059, 0.062, 0),
                (1.32, 0.067, 0.074, 0),
                (1.37, 0.071, 0.078, 0),
                (1.409, 0.063, 0.068, 0),
                (1.438, 0.031, 0.04, 0),
            ],
            top,
            "Arm" + s,
        )
        sleeve(
            arm, [(1.201, 0.063, 0.068, 0), (1.208, 0.064, 0.069, 0)], edge, "Arm" + s
        )
        if elder:
            sleeve(
                arm,
                [
                    (1.013, 0.05, 0.051, 0),
                    (1.105, 0.053, 0.053, 0),
                    (1.19, 0.06, 0.063, 0),
                    (1.25, 0.062, 0.07, 0),
                ],
                top,
                joint("Arm", "Elbow", 1.105, 0.085),
            )
        if sign < 0:
            tube((arm, 0.856, 0), (arm, 0.876, 0), 0.035, shoe, "ElbowL")
            egg(arm - 0.032, 0.865, 0, 0.006, 0.016, 0.016, trim, "ElbowL")
        egg(arm, 0.795, 0, 0.024, 0.063, 0.041, skin, "Hand" + s)
        for i in range(4):
            z = (i - 1.5) * 0.018
            tube(
                (arm, 0.77, z),
                (arm - sign * 0.015, 0.683 + 0.01 * abs(i - 1), z),
                0.009,
                skin,
                "Hand" + s,
                0.006,
            )
        tube(
            (arm, 0.815, -0.026),
            (arm - sign * 0.02, 0.752, -0.056),
            0.013,
            skin,
            "Hand" + s,
            0.009,
        )
    finish(key, bones)


person("lin", "307774", "3c4653", "271f1d", "c78964", 0.91)
person("chen", "c18142", "3b4740", "241e1a", "b67854", 1.04)
person("wu", "95abb4", "484543", "86817a", "b18161", 0.98, True)
for key in ["areca", "booth", "shophouse", "bollards", "market"]:
    start()
    random.seed(11)
    wood = tint("975736")
    light = tint("ca925b")
    green = tint("326853")
    sage = tint("799643")
    enamel = tint("e6dfc7")
    red = tint("ae4232")
    metal = tint("667372", 0.43, 0.55)
    black = tint("283331")
    anchors = {}
    if key == "areca":
        for stem in range(7):
            a = stem * 2.4
            h = random.uniform(1.24, 2.68)
            x, z = 0.3 * cos(a), 0.3 * sin(a)
            tube((x * 0.48, 0, z * 0.48), (x, h, z), 0.032, sage, end=0.021)
            for i in range(9):
                f = (i + 1) / 10
                tube(
                    (x * (0.48 + 0.52 * f), h * f, z * (0.48 + 0.52 * f)),
                    (x * (0.48 + 0.52 * f), h * f + 0.012, z * (0.48 + 0.52 * f)),
                    0.035,
                    green,
                )
            for j in range(6):
                theta = a + j * 1.047
                dx, dz = cos(theta), sin(theta)

                def frond(t, w=0):
                    return (
                        x + 0.82 * t * dx - w * dz,
                        h + 0.94 * t - (0.6 + 0.08 * j) * t * t - abs(w) * 0.46,
                        z + 0.82 * t * dz + w * dx,
                    )

                for l in range(12):
                    f = l / 12
                    tube(frond(f), frond(f + 1 / 12), 0.008, sage, n=5)
                    for s in [-1, 1]:
                        width = 0.23 * sin(pi * (f + 0.04)) ** 0.6
                        tube(
                            frond(f),
                            frond(f + 0.27, s * width),
                            0.032,
                            green if (l + j) % 4 else sage,
                            end=0.001,
                            n=4,
                        )
    if key == "booth":
        box(0, 0.44, 0.58, 1.95, 0.11, 0.46, wood)
        for x in [-0.86, 0.86]:
            for z in [0.42, 0.74]:
                box(x, 0.22, z, 0.07, 0.44, 0.07, wood)
        for i in range(5):
            box(0, 0.52 + i * 0.099, 0.78, 1.95, 0.088, 0.068, light)
        box(0, 0.737, 0, 1.68, 0.062, 0.68, enamel)
        for x in [-0.65, 0.65]:
            for z in [-0.22, 0.22]:
                box(x, 0.36, z, 0.06, 0.72, 0.06, metal)
        for i, x in enumerate([-0.55, 0, 0.55]):
            box(x, 0.414, -0.59, 0.36, 0.052, 0.32, light)
            for dx in [-0.124, 0.124]:
                for dz in [-0.11, 0.11]:
                    box(x + dx, 0.2, -0.59 + dz, 0.042, 0.4, 0.042, wood)
            anchors["Seat" + str(i)] = [x, 0.49, 0.57]
            for z in [-0.17, 0.18]:
                loft(
                    [
                        (x, 0.77, z, 0.034, 0.034),
                        (x, 0.837, z, 0.046, 0.046),
                        (x, 0.837, z, 0.042, 0.042),
                        (x, 0.788, z, 0.03, 0.03),
                    ],
                    green,
                )
        egg(0.27, 0.848, 0.04, 0.095, 0.088, 0.095, enamel)
        tube((0.32, 0.84, 0.04), (0.42, 0.916, 0.04), 0.042, enamel, end=0.02)
        egg(0.27, 0.934, 0.04, 0.043, 0.013, 0.043, green)
    if key == "shophouse":
        box(0, 1.64, 0.56, 4, 3.28, 0.18, enamel)
        box(0, 1.28, 0.45, 3.55, 2.56, 0.09, black)
        for i in range(18):
            box(-1.69 + 0.2 * i, 1.25, 0.37, 0.066, 2.5, 0.09, wood)
        for i in range(26):
            x = -1.925 + i * 0.154
            mat = red if i % 2 else enamel
            for j in range(8):
                box(x, 2.95 - j * 0.04, 0.37 - 0.13 * j, 0.155, 0.058, 0.14, mat)
            box(x, 2.59, -0.61, 0.155, 0.17, 0.04, mat)
            egg(x, 2.51, -0.61, 0.078, 0.062, 0.022, mat)
        box(0, 0.49, 0.16, 3.53, 0.98, 0.45, green)
        for i in range(22):
            box(-1.68 + i * 0.16, 0.49, -0.075, 0.026, 0.96, 0.035, metal)
        box(0, 1, -0.02, 3.65, 0.07, 0.64, light)
        for x in [-1.91, 1.91]:
            box(x, 1.52, 0.21, 0.19, 3.04, 0.62, enamel)
    if key == "bollards":
        for x in [-1, 0, 1]:
            loft(
                [
                    (x, y, 0, r, r)
                    for y, r in [
                        (0, 0.1),
                        (0.06, 0.1),
                        (0.08, 0.063),
                        (0.72, 0.063),
                        (0.75, 0.05),
                    ]
                ],
                metal,
            )
            for y in [0.53, 0.64]:
                tube((x, y, 0), (x, y + 0.055, 0), 0.065, red, n=32)
        for x in [-1, 0]:

            def sag(t):
                return (x + t, 0.61 - 0.73 * t * (1 - t), 0)

            for j in range(16):
                tube(sag(j / 16), sag((j + 1) / 16), 0.012, black)
    if key == "market":
        for j, x in enumerate([-0.42, 0, 0.42]):
            mat = [red, green, light][j]
            box(x, 0.031, 0, 0.39, 0.06, 0.55, mat)
            for i in range(4):
                for s in [-1, 1]:
                    box(x + s * 0.19, 0.077 + 0.05 * i, 0, 0.018, 0.035, 0.55, mat)
                    box(x, 0.077 + 0.05 * i, s * 0.27, 0.39, 0.035, 0.018, mat)
                    box(
                        x + s * 0.18,
                        0.121,
                        (1 if i % 2 else -1) * 0.26,
                        0.023,
                        0.24,
                        0.022,
                        mat,
                    )
            for i in range(20):
                egg(
                    x + random.uniform(-0.111, 0.111),
                    0.16 + i * 0.006,
                    random.uniform(-0.18, 0.18),
                    0.065,
                    0.079,
                    0.058,
                    sage if i % 3 else light,
                    n=12,
                )
    finish(key, anchors=anchors)
(root / "additions.json").write_text(json.dumps(entries, indent=2) + "\n")
result = {"total": len(entries)}
