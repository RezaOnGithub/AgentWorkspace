"""Run from the skill directory: `bsx dev-link examples/hello_probe && bsx test -- examples/tests`."""
import addon_utils
import bpy
import pytest

MODULE = "bl_ext.user_default.hello_probe"  # after `bsx dev-link examples/hello_probe`


@pytest.fixture(scope="session", autouse=True)
def addon():
    def _raise(e):
        raise e
    mod = addon_utils.enable(MODULE, default_set=True, handle_error=_raise)
    yield mod
    addon_utils.disable(MODULE, default_set=True)


@pytest.fixture
def scene():
    bpy.ops.wm.read_homefile(use_empty=True)  # fresh empty file per test
    return bpy.context.scene
