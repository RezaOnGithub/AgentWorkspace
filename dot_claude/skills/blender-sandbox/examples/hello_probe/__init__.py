"""Example extension: a 3D-view sidebar tab with a render button.

Small on purpose; it exists to exercise the bsx tooling
(dev-link, reload, GUI driving, pytest).
"""
import json
import os
import time

import bpy

GREETING = "Hello"


def out_dir():
    return os.environ.get("HELLO_PROBE_OUT") or bpy.app.tempdir or "/tmp"


class HELLO_OT_quick_render(bpy.types.Operator):
    """Render the scene to a PNG and write report.json next to it"""
    bl_idname = "hello.quick_render"
    bl_label = "Quick Render"
    bl_options = {'REGISTER'}  # REGISTER: shows up in wm.operators / Info log

    def execute(self, context):
        scene = context.scene
        os.makedirs(out_dir(), exist_ok=True)
        scene.render.filepath = os.path.join(out_dir(), "hello_render.png")
        t = time.time()
        bpy.ops.render.render(write_still=True)
        report = {"engine": scene.render.engine, "seconds": round(time.time() - t, 2),
                  "file": scene.render.filepath}
        with open(os.path.join(out_dir(), "report.json"), "w") as f:
            json.dump(report, f, indent=1)
        self.report({'INFO'}, f"Rendered in {report['seconds']}s")
        return {'FINISHED'}


class HELLO_OT_add_named_cube(bpy.types.Operator):
    """Add a cube named after the greeting"""
    bl_idname = "hello.add_named_cube"
    bl_label = "Add Named Cube"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        bpy.ops.mesh.primitive_cube_add()
        context.object.name = f"{GREETING}Cube"
        return {'FINISHED'}


class HELLO_PT_panel(bpy.types.Panel):
    bl_label = "Hello Probe"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Hello"

    def draw(self, context):
        col = self.layout.column()
        col.label(text=f"{GREETING} from the probe")
        col.prop(context.scene.render, "engine")
        col.operator("hello.add_named_cube", icon='MESH_CUBE')
        col.operator("hello.quick_render", icon='RENDER_STILL')


classes = (HELLO_OT_quick_render, HELLO_OT_add_named_cube, HELLO_PT_panel)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
