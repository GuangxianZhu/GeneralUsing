# 带孔方块：40×40×20，中间 Φ10 通孔（以前的 Blender 版本写的）
import bpy

bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 10))
block = bpy.context.active_object
block.name = "Block"
block.scale = (40, 40, 20)

bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=5, depth=20, location=(0, 0, 10))
cutter = bpy.context.active_object

mod = block.modifiers.new("hole", "BOOLEAN")
mod.operation = "DIFFERENCE"
mod.object = cutter
bpy.context.view_layer.objects.active = block
bpy.ops.object.modifier_apply(apply_as="DATA", modifier="hole")
bpy.data.objects.remove(cutter)

block.data.use_auto_smooth = True
