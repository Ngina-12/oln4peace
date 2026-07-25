"""
full_generate_book.py  –  Realistic Encyclopedia-Style Book
Integrated with: Programmatic Image Texturing, Planar Geometry, and Ordered Animation
"""

import bpy
import os
from math import pi, radians

# ========================  CONFIGURATION  ========================
PROJECT_ROOT = r"C:\Users\Administrator\oln4peace"
model_dir    = os.path.join(PROJECT_ROOT, "static", "desktop", "models")
img_dir      = os.path.join(PROJECT_ROOT, "static", "desktop", "images")

blend_path   = os.path.join(model_dir, "book_model.blend")
glb_path     = os.path.join(model_dir, "book.glb")

# Source Image Texture Resolvers
cover_tex_path = os.path.join(img_dir, "Coverpage.webp")
page_tex_path  = os.path.join(img_dir, "rightpage.png")

os.makedirs(model_dir, exist_ok=True)

# 1. SCENE RESET
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for coll in list(bpy.data.collections):
    bpy.data.collections.remove(coll)

# 2. DIMENSIONS
PAGE_W      = 3.2
PAGE_H      = 4.4
TOTAL_PAGES = 14
PAGE_T      = 0.014
COVER_T     = 0.09
SPINE_W     = TOTAL_PAGES * PAGE_T + COVER_T * 2
SPINE_CX    = -(SPINE_W / 2)

# 3. TEXTURED MATERIAL GENERATOR (Blender Node Engine)
def make_textured_mat(name, img_path, fallback_rgba, metallic=0.0, roughness=0.6):
    """Creates a material and links an image texture to the Base Color shader input."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    
    # If image asset is discovered, wire up the node network pipeline
    if os.path.exists(img_path):
        tex_node = nodes.new(type='ShaderNodeTexImage')
        try:
            tex_node.image = bpy.data.images.load(img_path)
            links.new(tex_node.outputs['Color'], bsdf.inputs['Base Color'])
            print(f"🎨 Successfully mapped texture asset: {img_path}")
        except Exception as e:
            print(f"⚠️ Error loading image texture, using fallback color: {e}")
            bsdf.inputs["Base Color"].default_value = fallback_rgba
    else:
        print(f"⚠️ Texture path missing: {img_path}. Applying fallback colors.")
        bsdf.inputs["Base Color"].default_value = fallback_rgba
    return m

# Assemble the new textured materials
leather_dark = make_textured_mat("LeatherCover", cover_tex_path, (0.06, 0.04, 0.02, 1), roughness=0.8)
page_mat     = make_textured_mat("BookPage", page_tex_path, (0.93, 0.89, 0.78, 1), roughness=0.65)

# 4. REALISTIC HELPERS (Planes + Solidify)
def make_plane_obj(name, sx, sy, thickness, mat, loc=(0,0,0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (sx, sy, 1)
    
    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = thickness
    solid.offset = 0 
    
    obj.data.materials.append(mat)
    return obj

def make_pivot(name, loc):
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=loc)
    e = bpy.context.active_object
    e.name = f"Pivot_{name}"
    return e

def nat_rot(i):
    """Fan lean to prevent clipping."""  
    return radians((i - TOTAL_PAGES / 2) * 0.45) 

# 5. CONSTRUCTION
# Spine
spine_obj = make_plane_obj("Spine", SPINE_W, PAGE_H, SPINE_W, leather_dark, loc=(SPINE_CX, 0, 0))

# Covers (Maps Coverpage.webp directly onto the outer shell)
front_piv = make_pivot("Front_Cover", (0, 0, 0))
front_mesh = make_plane_obj("Front_Cover_Mesh", PAGE_W+0.06, PAGE_H+0.14, COVER_T, leather_dark)
front_mesh.location = ((PAGE_W+0.06)/2, 0, 0)
front_mesh.parent = front_piv

# Pages (Maps rightpage.png directly across all internal pages)
page_pivots = []
page_meshes = []
for i in range(TOTAL_PAGES):
    z = (i - TOTAL_PAGES/2) * PAGE_T
    piv = make_pivot(f"Page_{i:02d}", (0, 0, z))
    piv.rotation_euler.y = nat_rot(i)
    
    mesh = make_plane_obj(f"Page_Mesh_{i:02d}", PAGE_W, PAGE_H, PAGE_T, page_mat)
    mesh.location = (PAGE_W/2, 0, 0)
    mesh.parent = piv
    page_pivots.append(piv)
    page_meshes.append(mesh)

# 6. ANIMATION LOGIC (Ordered)
scene = bpy.context.scene
FLIP_FRAMES = 40
GAP_FRAMES = 6

def kf(obj, frame, rot_y):
    scene.frame_set(frame)
    obj.rotation_euler.y = rot_y
    obj.keyframe_insert(data_path="rotation_euler", index=1)

# Forward: Iterate Reverse (Top-Down)
cursor = 50
for i in range(TOTAL_PAGES - 1, -1, -1):
    piv = page_pivots[i]
    n = nat_rot(i)
    kf(piv, cursor, n)
    kf(piv, cursor + FLIP_FRAMES, pi + n)
    cursor += FLIP_FRAMES + GAP_FRAMES

# Backward: Iterate Forward (Bottom-Up)
cursor += 50
for i in range(TOTAL_PAGES):
    piv = page_pivots[i]
    n = nat_rot(i)
    kf(piv, cursor, pi + n)
    kf(piv, cursor + FLIP_FRAMES, n)
    cursor += FLIP_FRAMES + GAP_FRAMES

# 7. EXPORT
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB', export_apply=True)
print("✅ Beautiful, Textured 3D Book Compiled Successfully.")