# Testing a Blender plugin headlessly

## Running

```bash
bsx test -- tests/ -q                 # pytest inside `blender -b` with bsx's profile
bsx test --factory -- tests/ -q       # with --factory-startup (cleaner; tests must enable the add-on)
bsx run -- -b --factory-startup --python-exit-code 1 --python script.py -- --my-arg 1
```

- `bsx test` returns pytest's exit code (verified: a failing test gives exit 1).
- Background Blender starts in about 1 s. The example suite (3 tests, one small Cycles render)
  runs in about 1.3 s.
- Blender brings its own Python (3.11 in 5.0, 3.13 from 5.1 on), so packages in the system's Python
  or a virtual environment are not visible to it. Install pytest and other test dependencies with
  `bsx pip-install X`. They are on `sys.path` in `bsx test`, not in the GUI.
- Script args go after `--` and are read from `sys.argv[sys.argv.index("--") + 1:]`.

## Fixtures (see `examples/tests/conftest.py` in this skill)

```python
@pytest.fixture(scope="session", autouse=True)
def addon():
    def _raise(e): raise e
    addon_utils.enable("bl_ext.user_default.my_addon", default_set=True, handle_error=_raise)
    yield
    addon_utils.disable("bl_ext.user_default.my_addon", default_set=True)

@pytest.fixture
def scene():
    bpy.ops.wm.read_homefile(use_empty=True)   # isolate tests: fresh empty file
    return bpy.context.scene
```

Without `handle_error`, `addon_utils.enable` prints the traceback and returns `None`,
and the suite then fails later with a confusing error.

## What headless can and cannot do

- Can: data API, most operators that do not need a 3D view, file import/export,
  modifiers/geometry nodes evaluation (`obj.evaluated_get(depsgraph)`), Cycles and
  EEVEE renders, `.blend` save/load, registration of panels/menus (as classes).
- Cannot: anything that needs `context.area`/`region` (view3d ops, `Panel.draw()` with
  a real layout), modal operators, user input. Test their logic separately, and cover
  the UI with a GUI smoke test (`bsx up` and the bridge, plus a click or two).

## Renders in tests

- Cycles on the CPU: `scene.cycles.samples = 4`, `160x90`, about 0.1-0.5 s. Prefer it.
- Without a GPU, EEVEE runs on llvmpipe. A 640x360 still at the default 64 samples took 32-44 s, and the
  same again for the next one. With `scene.eevee.taa_render_samples = 1` the first took 15 s (shader
  compilation) and later ones about 1 s. Set it low, and keep EEVEE tests few and tiny.
- Pixel comparisons: compare against stored references with a tolerance
  (Cycles noise, denoiser and driver differences). Better still, assert on cheaper
  signals: file written, size, mean colour of a region, render engine used.

## CI parity

The same commands run in CI on any Linux x64 runner with the official Blender build. Either call
`bsx test` from a copy of this skill, or `blender -b --factory-startup --python-exit-code 1 ...`
directly. The GUI layer needs the packages listed in `setup.md`.
