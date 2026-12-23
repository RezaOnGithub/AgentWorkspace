import json
import os

import bpy


def test_operators_registered():
    assert hasattr(bpy.types, "HELLO_PT_panel")
    assert bpy.ops.hello.quick_render.idname() == "HELLO_OT_quick_render"


def test_add_named_cube(scene):
    assert bpy.ops.hello.add_named_cube() == {'FINISHED'}
    assert "HelloCube" in bpy.data.objects


def test_quick_render_writes_png_and_report(scene, tmp_path, monkeypatch):
    monkeypatch.setenv("HELLO_PROBE_OUT", str(tmp_path))
    bpy.ops.hello.add_named_cube()
    bpy.ops.object.camera_add(location=(0, -6, 2), rotation=(1.35, 0, 0))
    scene.camera = bpy.context.object
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 4
    scene.render.resolution_x, scene.render.resolution_y = 160, 90
    assert bpy.ops.hello.quick_render() == {'FINISHED'}
    report = json.loads((tmp_path / "report.json").read_text())
    assert report["engine"] == "CYCLES"
    assert os.path.getsize(report["file"]) > 0
