"""
generate_book.py  –  Realistic Encyclopedia-Style Book
=======================================================
Reference features implemented:
  • Dark leather cover (near-black brown) with gold border inset trim
  • Raised spine bands (5 ridges) with decorative geometry
  • Fore-edge page block visible on right side, slightly inset from covers
  • Cover boards slightly larger than page block (overhang all round)
  • Thick hardcover proportions matching encyclopedia reference
  • Page stack with subtle fan/lean per page
  • Empty-pivot architecture for correct dual-side flip animation

Compatible with Blender 4.x AND 5.x.

INTERACTIVE DUAL-SIDE FLIP
---------------------------
  Left-click            → open front cover / flip pages forward  (1→16)
  Middle-click  or  B   → open back  cover / flip pages backward (16→1)
  Esc                   → stop operator
"""

import bpy
import os
from math import pi, radians

# ========================  CONFIGURATION  ========================
PROJECT_ROOT = r"C:\Users\Administrator\oln4peace"
model_dir    = os.path.join(PROJECT_ROOT, "static", "desktop", "models")
blend_path   = os.path.join(model_dir, "book_model.blend")
glb_path     = os.path.join(model_dir, "book.glb")
# =================================================================

os.makedirs(model_dir, exist_ok=True)

# -----------------------------------------------------------------
# SCENE RESET
# -----------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for coll in list(bpy.data.collections):
    bpy.data.collections.remove(coll)

# -----------------------------------------------------------------
# BOOK DIMENSIONS  (encyclopedia proportions – thick, portrait)
# -----------------------------------------------------------------
# Page block
PAGE_W      = 3.2       # page width  X  (extends right from spine)
PAGE_H      = 4.4       # page height Y
TOTAL_PAGES = 28        # more pages = thicker spine
PAGE_T      = 0.014     # thickness per page

# Covers are slightly larger than page block (overhangs)
OVERHANG_X  = 0.06      # cover extends past fore-edge
OVERHANG_Y  = 0.07      # cover extends past top/bottom
COVER_T     = 0.09      # thick hardcover boards
COVER_W     = PAGE_W + OVERHANG_X
COVER_H     = PAGE_H + OVERHANG_Y * 2

# Spine
SPINE_W          = TOTAL_PAGES * PAGE_T + COVER_T * 2
page_stack_half_z = (TOTAL_PAGES * PAGE_T) / 2
book_half_z       = page_stack_half_z + COVER_T  # total half-thickness

# Spine sits to the LEFT of x=0;  page block / covers extend to the RIGHT
SPINE_CX = -(SPINE_W / 2)

# Gold trim inset distance from cover edge
TRIM_INSET  = 0.12
TRIM_T      = 0.004   # border strip depth (raised gold)
TRIM_H      = 0.012   # border strip cross-section height

# -----------------------------------------------------------------
# COLLECTION
# -----------------------------------------------------------------
book_col = bpy.data.collections.new("Book")
bpy.context.scene.collection.children.link(book_col)

def link(obj):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    book_col.objects.link(obj)

# -----------------------------------------------------------------
# MATERIALS
# -----------------------------------------------------------------
def make_mat(name, rgba, metallic=0.0, roughness=0.6, specular=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value   = rgba
    bsdf.inputs["Metallic"].default_value     = metallic
    bsdf.inputs["Roughness"].default_value    = roughness
    # Specular input name differs between Blender versions
    for sname in ("Specular", "Specular IOR Level"):
        if sname in bsdf.inputs:
            bsdf.inputs[sname].default_value = specular
            break
    return m

# Dark leather (very dark brown, slight sheen)
leather_dark = make_mat("Leather_Dark",  (0.06, 0.04, 0.02, 1), metallic=0.0, roughness=0.75)
leather_back = make_mat("Leather_Back",  (0.07, 0.05, 0.02, 1), metallic=0.0, roughness=0.78)
# Spine – slightly different tone
spine_mat    = make_mat("Spine_Leather", (0.05, 0.03, 0.015, 1), metallic=0.0, roughness=0.80)
# Gold trim/bands (metallic gold)
gold_mat     = make_mat("Gold",          (0.83, 0.68, 0.21, 1), metallic=1.0, roughness=0.25, specular=1.0)
# Page block – cream/off-white, slightly yellowish at edges
page_mat     = make_mat("Page",          (0.93, 0.89, 0.78, 1), metallic=0.0, roughness=0.95)
page_edge_mat= make_mat("Page_Edge",     (0.88, 0.83, 0.70, 1), metallic=0.0, roughness=0.90)

# -----------------------------------------------------------------
# LOW-LEVEL HELPERS
# -----------------------------------------------------------------
def deselect_all():
    bpy.ops.object.select_all(action='DESELECT')

def active_obj():
    return bpy.context.active_object

def make_box(name, sx, sy, sz, mat, loc=(0,0,0)):
    """Create a UV-cube, apply scale, assign material, link."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = active_obj()
    obj.name = name
    obj.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    obj.data.materials.append(mat)
    link(obj)
    return obj

def make_pivot(name, loc):
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=loc)
    e = active_obj()
    e.name = f"Pivot_{name}"
    link(e)
    return e

def parent_keep_transform(child, parent_obj):
    child.parent = parent_obj
    child.matrix_parent_inverse = parent_obj.matrix_world.inverted()

def make_mesh_child(name, sx, sy, sz, mat, pivot, cx, cy=0, cz=0):
    """Box child parented to pivot at local offset (cx,cy,cz)."""
    obj = make_box(name, sx, sy, sz, mat)
    obj.location = (cx, cy, cz)
    parent_keep_transform(obj, pivot)
    return obj

# -----------------------------------------------------------------
# SPINE BLOCK  (static, not animated)
# -----------------------------------------------------------------
spine_obj = make_box("Spine",
    SPINE_W,
    PAGE_H,          # Y = page height (not the padded cover height)
    book_half_z * 2,
    spine_mat,
    loc=(SPINE_CX, 0, 0))

# -----------------------------------------------------------------
# RAISED SPINE BANDS  (5 horizontal ridges across the spine face)
# Each band is a thin box glued to the spine's right face (x = 0 side)
# -----------------------------------------------------------------
BAND_COUNT = 5
BAND_H     = 0.07   # height of each band along Z
BAND_D     = 0.025  # depth protruding from spine face
BAND_W     = SPINE_W + 0.002  # slight overlap so no gap

# Distribute bands evenly, skip top and bottom 15% of spine
band_z_min = -book_half_z * 0.75
band_z_max =  book_half_z * 0.75
band_spacing = (band_z_max - band_z_min) / (BAND_COUNT - 1)

spine_bands = []
for bi in range(BAND_COUNT):
    bz = band_z_min + bi * band_spacing
    # Band sits on the right face of the spine block (spine right edge = x=0)
    # so band centre x = -(BAND_D/2)
    band = make_box(f"SpineBand_{bi}",
        BAND_D, PAGE_H, BAND_H,
        gold_mat,
        loc=(-(BAND_D / 2), 0, bz))
    spine_bands.append(band)

# -----------------------------------------------------------------
# GOLD BORDER TRIM ON COVERS
# We build 4 strips per cover face: top, bottom, left, right edges
# These are thin flat boxes sitting proud of the cover surface.
# -----------------------------------------------------------------
def make_cover_trim(prefix, pivot, cover_sx, cover_sy, cover_sz,
                    cx_offset, face_z_local):
    """
    Add 4 gold border strips on a cover face.
    face_z_local: local z of the cover face in pivot space (half-thickness outward).
    """
    inset  = TRIM_INSET
    # Strip dimensions
    h_long  = cover_sy - inset * 2        # horizontal strips span inner width
    v_long  = cover_sx - inset * 2        # vertical strips span inner height
    strip_t = TRIM_T

    strips = []

    # Top strip
    obj = make_box(f"{prefix}_TrimTop", h_long, strip_t, TRIM_H, gold_mat)
    obj.location = (cx_offset, 0,  cover_sy / 2 - inset)
    parent_keep_transform(obj, pivot)
    strips.append(obj)

    # Bottom strip
    obj = make_box(f"{prefix}_TrimBot", h_long, strip_t, TRIM_H, gold_mat)
    obj.location = (cx_offset, 0, -cover_sy / 2 + inset)
    parent_keep_transform(obj, pivot)
    strips.append(obj)

    # Left strip  (spine side)
    obj = make_box(f"{prefix}_TrimL", strip_t, v_long, TRIM_H, gold_mat)
    obj.location = (cx_offset - cover_sx / 2 + inset, 0, 0)
    parent_keep_transform(obj, pivot)
    strips.append(obj)

    # Right strip  (fore-edge side)
    obj = make_box(f"{prefix}_TrimR", strip_t, v_long, TRIM_H, gold_mat)
    obj.location = (cx_offset + cover_sx / 2 - inset, 0, 0)
    parent_keep_transform(obj, pivot)
    strips.append(obj)

    return strips

# -----------------------------------------------------------------
# COVERS  (Empty-pivot architecture)
# Pivot at x=0 (spine edge), mesh child at +COVER_W/2 when closed
# -----------------------------------------------------------------
front_piv  = make_pivot("Front_Cover",
    (0, 0,  page_stack_half_z + COVER_T / 2))
front_mesh = make_mesh_child(
    "Front_Cover_Mesh", COVER_W, COVER_H, COVER_T,
    leather_dark, front_piv, cx=COVER_W / 2)
front_trim = make_cover_trim(
    "FC", front_piv, COVER_W, COVER_H, COVER_T,
    cx_offset=COVER_W / 2, face_z_local=COVER_T / 2)

back_piv   = make_pivot("Back_Cover",
    (0, 0, -(page_stack_half_z + COVER_T / 2)))
back_mesh  = make_mesh_child(
    "Back_Cover_Mesh", COVER_W, COVER_H, COVER_T,
    leather_back, back_piv, cx=COVER_W / 2)
back_trim  = make_cover_trim(
    "BC", back_piv, COVER_W, COVER_H, COVER_T,
    cx_offset=COVER_W / 2, face_z_local=-COVER_T / 2)

# -----------------------------------------------------------------
# PAGE BLOCK FORE-EDGE TRIM
# Visible edge of pages on the right side (x = PAGE_W) –
# a separate thin box covering only the fore-edge face
# This gives the distinct "page edges" look visible in Image 2 & 3
# -----------------------------------------------------------------
FOREEDGE_T = 0.018   # thin strip representing fore-edge visibility
fore_edge = make_box("ForeEdge",
    FOREEDGE_T,
    PAGE_H,
    TOTAL_PAGES * PAGE_T,
    page_edge_mat,
    loc=(PAGE_W + FOREEDGE_T / 2, 0, 0))

# Top edge (pages visible from above)
top_edge = make_box("TopEdge",
    PAGE_W,
    PAGE_H,
    FOREEDGE_T,
    page_edge_mat,
    loc=(PAGE_W / 2, 0, page_stack_half_z + FOREEDGE_T / 2))

# -----------------------------------------------------------------
# PAGES  (Empty-pivot, stacked in Z)
# -----------------------------------------------------------------
page_pivots = []
page_meshes = []

def nat_rot(i):
    """Tiny natural fan lean for page i."""
    return radians((i - TOTAL_PAGES / 2) * 0.12)

for i in range(TOTAL_PAGES):
    z = -page_stack_half_z + (i + 0.5) * PAGE_T
    piv = make_pivot(f"Page_{i:02d}", (0, 0, z))
    piv.rotation_euler.y = nat_rot(i)

    mesh = make_mesh_child(
        f"Page_Mesh_{i:02d}", PAGE_W, PAGE_H, PAGE_T * 0.82,
        page_mat, piv, cx=PAGE_W / 2)

    page_pivots.append(piv)
    page_meshes.append(mesh)

# -----------------------------------------------------------------
# BAKED KEYFRAME ANIMATION  (GLB preview – Phase1 fwd, Phase2 bwd)
# -----------------------------------------------------------------
scene       = bpy.context.scene
FLIP_FRAMES = 40
GAP_FRAMES  = 6

def kf(obj, frame, rot_y, interp='LINEAR'):
    scene.frame_set(frame)
    obj.rotation_euler.y = rot_y
    obj.keyframe_insert(data_path="rotation_euler", index=1)
    if obj.animation_data and obj.animation_data.action:
        action  = obj.animation_data.action
        fcurves = None
        if hasattr(action, 'fcurves'):
            fcurves = action.fcurves
        else:
            try:
                slot = obj.animation_data.action_slot
                for layer in action.layers:
                    for strip in layer.strips:
                        cb = strip.channelbag(slot)
                        if cb:
                            fcurves = cb.fcurves
                            break
                    if fcurves:
                        break
            except Exception: # nosec B110
                pass
        if fcurves:
            for fc in fcurves:
                if fc.data_path == "rotation_euler" and fc.array_index == 1:
                    if fc.keyframe_points:
                        fc.keyframe_points[-1].interpolation = interp

def kf_loc_x(obj, frame, x_val, interp='CONSTANT'):
    scene.frame_set(frame)
    obj.location.x = x_val
    obj.keyframe_insert(data_path="location", index=0)
    if obj.animation_data and obj.animation_data.action:
        action  = obj.animation_data.action
        fcurves = None
        if hasattr(action, 'fcurves'):
            fcurves = action.fcurves
        else:
            try:
                slot = obj.animation_data.action_slot
                for layer in action.layers:
                    for strip in layer.strips:
                        cb = strip.channelbag(slot)
                        if cb:
                            fcurves = cb.fcurves
                            break
                    if fcurves:
                        break
            except Exception: # nosec B110
                pass
        if fcurves:
            for fc in fcurves:
                if fc.data_path == "location" and fc.array_index == 0:
                    if fc.keyframe_points:
                        fc.keyframe_points[-1].interpolation = interp

# Phase 1 – forward
kf(front_piv,  1,  0.0,  'CONSTANT')
kf(front_piv,  2,  0.0,  'LINEAR')
kf(front_piv, 42, -pi,   'CONSTANT')
kf_loc_x(front_mesh,  1,  COVER_W / 2, 'CONSTANT')
kf_loc_x(front_mesh, 22, -COVER_W / 2, 'CONSTANT')

cursor = 50
for i, piv in enumerate(page_pivots):
    n = nat_rot(i)
    kf(piv, cursor - 1, n,        'CONSTANT')
    kf(piv, cursor,     n,        'LINEAR')
    kf(piv, cursor + FLIP_FRAMES, pi + n, 'CONSTANT')
    mid = cursor + FLIP_FRAMES // 2
    kf_loc_x(page_meshes[i], cursor - 1,  PAGE_W / 2, 'CONSTANT')
    kf_loc_x(page_meshes[i], mid,         -PAGE_W / 2, 'CONSTANT')
    cursor += FLIP_FRAMES + GAP_FRAMES

cursor += 20

# Phase 2 – backward
kf(back_piv, cursor,      0.0, 'CONSTANT')
kf(back_piv, cursor +  1, 0.0, 'LINEAR')
kf(back_piv, cursor + 41,  pi, 'CONSTANT')
kf_loc_x(back_mesh, cursor,       COVER_W / 2, 'CONSTANT')
kf_loc_x(back_mesh, cursor + 20, -COVER_W / 2, 'CONSTANT')

cursor += 50
for i in range(TOTAL_PAGES - 1, -1, -1):
    piv  = page_pivots[i]
    mesh = page_meshes[i]
    n    = nat_rot(i)
    kf(piv, cursor - 1, pi + n, 'CONSTANT')
    kf(piv, cursor,     pi + n, 'LINEAR')
    kf(piv, cursor + FLIP_FRAMES, n, 'CONSTANT')
    mid = cursor + FLIP_FRAMES // 2
    kf_loc_x(mesh, cursor - 1,  -PAGE_W / 2, 'CONSTANT')
    kf_loc_x(mesh, mid,          PAGE_W / 2,  'CONSTANT')
    cursor += FLIP_FRAMES + GAP_FRAMES

scene.frame_start = 1
scene.frame_end   = cursor + 10
scene.frame_set(1)
print(f"✅  Baked preview: frames 1 – {scene.frame_end}")

# -----------------------------------------------------------------
# SAVE & EXPORT
# -----------------------------------------------------------------
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB', export_apply=True)
print(f"✅  Saved  : {blend_path}")
print(f"✅  Exported: {glb_path}")


# =================================================================
# INTERACTIVE DUAL-SIDE MODAL OPERATOR
# =================================================================
FLIP_SPEED     = 0.035
TIMER_INTERVAL = 0.016

_state = {
    "front_cover_open" : False,
    "back_cover_open"  : False,
    "pages_flipped"    : 0,
    "flipping"         : False,
    "flip_forward"     : True,
    "flip_target_idx"  : -1,
    "flip_prog"        : 0.0,
    "child_swapped"    : False,
    "cover_animating"  : None,
    "cover_prog"       : 0.0,
}

def _ease(t):
    return t * t * (3.0 - 2.0 * t)

def _reset_for_interactive():
    front_piv.animation_data_clear()
    front_piv.rotation_euler.y = 0.0
    front_mesh.location.x      = COVER_W / 2

    back_piv.animation_data_clear()
    back_piv.rotation_euler.y  = 0.0
    back_mesh.location.x       = COVER_W / 2

    for i, (piv, mesh) in enumerate(zip(page_pivots, page_meshes)):
        piv.animation_data_clear()
        piv.rotation_euler.y = nat_rot(i)
        mesh.location.x      = PAGE_W / 2

    bpy.context.view_layer.update()

_reset_for_interactive()


class BOOK_OT_flip_page(bpy.types.Operator):
    """Realistic book flipper.
    Left-click = forward  |  Middle-click/B = backward  |  Esc = stop"""
    bl_idname = "book.flip_page"
    bl_label  = "Flip Book Page"
    _timer    = None

    def _start_forward(self, s):
        if s["flipping"]:
            return
        if not s["front_cover_open"]:
            s["cover_animating"] = "front"
            s["cover_prog"]      = 0.0
            s["child_swapped"]   = False
            s["flipping"]        = True
        elif s["pages_flipped"] < TOTAL_PAGES:
            s["flip_target_idx"] = s["pages_flipped"]
            s["flip_forward"]    = True
            s["flip_prog"]       = 0.0
            s["child_swapped"]   = False
            s["cover_animating"] = None
            s["flipping"]        = True
        else:
            self.report({'INFO'}, "All pages flipped forward!")

    def _start_backward(self, s):
        if s["flipping"]:
            return
        if not s["back_cover_open"]:
            s["cover_animating"] = "back"
            s["cover_prog"]      = 0.0
            s["child_swapped"]   = False
            s["flipping"]        = True
        elif s["pages_flipped"] > 0:
            s["flip_target_idx"] = s["pages_flipped"] - 1
            s["flip_forward"]    = False
            s["flip_prog"]       = 0.0
            s["child_swapped"]   = False
            s["cover_animating"] = None
            s["flipping"]        = True
        else:
            self.report({'INFO'}, "All pages flipped backward!")

    def modal(self, context, event):
        s = _state

        if event.type == 'ESC':
            context.window_manager.event_timer_remove(self._timer)
            self.report({'INFO'}, "Book flipper stopped.")
            return {'CANCELLED'}

        if not s["flipping"]:
            if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
                self._start_forward(s)
            elif (event.type == 'MIDDLEMOUSE' and event.value == 'PRESS') or \
                 (event.type == 'B' and event.value == 'PRESS'):
                self._start_backward(s)

        if event.type == 'TIMER' and s["flipping"]:
            redraw = False

            if s["cover_animating"] == "front":
                s["cover_prog"] = min(1.0, s["cover_prog"] + FLIP_SPEED)
                t = _ease(s["cover_prog"])
                front_piv.rotation_euler.y = -pi * t
                if not s["child_swapped"] and s["cover_prog"] >= 0.5:
                    front_mesh.location.x = -COVER_W / 2
                    s["child_swapped"] = True
                redraw = True
                if s["cover_prog"] >= 1.0:
                    front_piv.rotation_euler.y = -pi
                    front_mesh.location.x      = -COVER_W / 2
                    s["front_cover_open"] = True
                    s["flipping"]         = False
                    s["cover_animating"]  = None

            elif s["cover_animating"] == "back":
                s["cover_prog"] = min(1.0, s["cover_prog"] + FLIP_SPEED)
                t = _ease(s["cover_prog"])
                back_piv.rotation_euler.y = pi * t
                if not s["child_swapped"] and s["cover_prog"] >= 0.5:
                    back_mesh.location.x = -COVER_W / 2
                    s["child_swapped"] = True
                redraw = True
                if s["cover_prog"] >= 1.0:
                    back_piv.rotation_euler.y = pi
                    back_mesh.location.x      = -COVER_W / 2
                    s["back_cover_open"]  = True
                    s["flipping"]         = False
                    s["cover_animating"]  = None

            elif s["cover_animating"] is None and s["flip_target_idx"] >= 0:
                idx  = s["flip_target_idx"]
                piv  = page_pivots[idx]
                mesh = page_meshes[idx]
                n    = nat_rot(idx)

                s["flip_prog"] = min(1.0, s["flip_prog"] + FLIP_SPEED)
                t = _ease(s["flip_prog"])

                if not s["child_swapped"] and s["flip_prog"] >= 0.5:
                    mesh.location.x = -PAGE_W / 2 if s["flip_forward"] else PAGE_W / 2
                    s["child_swapped"] = True

                piv.rotation_euler.y = (n + pi * t) if s["flip_forward"] else ((pi + n) - pi * t)
                redraw = True

                if s["flip_prog"] >= 1.0:
                    if s["flip_forward"]:
                        piv.rotation_euler.y = pi + n
                        mesh.location.x      = -PAGE_W / 2
                        s["pages_flipped"] += 1
                        self.report({'INFO'},
                            f"→ Page {s['pages_flipped']}/{TOTAL_PAGES}")
                    else:
                        piv.rotation_euler.y = n
                        mesh.location.x      = PAGE_W / 2
                        s["pages_flipped"] -= 1
                        self.report({'INFO'},
                            f"← Page {idx + 1} returned  [{s['pages_flipped']} on back]")

                    s["flipping"]        = False
                    s["flip_target_idx"] = -1

            if redraw:
                for area in context.screen.areas:
                    if area.type == 'VIEW_3D':
                        area.tag_redraw()

        return {'PASS_THROUGH'}

    def invoke(self, context, event):
        if context.area.type != 'VIEW_3D':
            self.report({'WARNING'}, "Run from a 3D Viewport.")
            return {'CANCELLED'}
        self._timer = context.window_manager.event_timer_add(
            TIMER_INTERVAL, window=context.window)
        context.window_manager.modal_handler_add(self)
        self.report({'INFO'},
            "📖  Left-click=forward  |  Middle/B=backward  |  Esc=stop")
        return {'RUNNING_MODAL'}


if hasattr(bpy.types, "BOOK_OT_flip_page"):
    try:
        bpy.utils.unregister_class(bpy.types.BOOK_OT_flip_page)
    except Exception: # nosec B110
        pass
bpy.utils.register_class(BOOK_OT_flip_page)


def _auto_start():
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                for region in area.regions:
                    if region.type == 'WINDOW':
                        with bpy.context.temp_override(
                                window=win, screen=win.screen,
                                area=area, region=region):
                            bpy.ops.book.flip_page('INVOKE_DEFAULT')
                        return
    print("⚠  No 3D Viewport — run:  bpy.ops.book.flip_page('INVOKE_DEFAULT')")


if not bpy.app.background:
    bpy.app.timers.register(_auto_start, first_interval=0.4)
    print()
    print("📖  Realistic Encyclopedia Book – Flipper active")
    print("    Left-click            → forward  (open front / flip pages 1→28)")
    print("    Middle-click  or  B   → backward (open back  / flip pages 28→1)")
    print("    Esc                   → stop")
    print()
else:
    print("📖  Background mode – interactive flipper skipped.")