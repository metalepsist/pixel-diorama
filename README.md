# pixel-diorama

A personal skill for making pixel and voxel scenes to look at, such as dioramas and landscapes. Each one is a single `index.html` that makes no external requests.
It includes scene guidelines, a voxel template and steps for checking that things move and can be recognized. The two examples are a Christmas pixel diorama and a Japanese garden pixel diorama.

## Contents

| Path | What's in it |
|---|---|
| `SKILL.md` | The steps: list the subjects (original request wording, shape and color requirements) → copy the base template → build the scene and register the subjects → run the checks (subjects are judged by measurements) → check a close-up of each subject with vision → fix failures, up to 3 times → deliver |
| `references/복셀-픽셀-장면.md` | Buffers, z-buffer and integer scaling; motion that survives quantization; recognizable sizes and outlines; how much of the scene each part takes up; halos, day and night; performance budget; shimmer and baselines; ambient life |
| `assets/기반-복셀.html` | Voxel engine using a z-buffer on a 2D canvas (not WebGL), with a sample scene showing its features |
| `scripts/diorama_check.py` | Playwright checks: errors and external requests, difference between two points in time, interaction with time frozen, enlarged view, phone view, contact sheet of several times, fps, and size, occlusion and overlap of each subject registered with D.subject, plus a close-up and vision questions for each one; shimmer map, `--bench` frame time, and baseline save/compare |
| `tests/` | Regression tests for the base template and the check tool |
| `examples/` | Results of two requests made with these steps, with screenshots from the checks |

## Install

```bash
git clone https://github.com/metalepsist/pixel-diorama.git
ln -s "$PWD/pixel-diorama" ~/.claude/skills/pixel-diorama
```

Run the check tool with `uv run scripts/diorama_check.py …`. To catch regressions, save the numbers once with `--save-baseline shots/baseline.json` and compare later runs with `--baseline shots/baseline.json` (slower frames, fewer recognizable subjects, less motion, more shimmer; `--bench` adds a frame-time measurement without the 60 fps cap).  uv installs the dependencies listed at the top of the file (`playwright` and `pillow`). The tool tries your installed Google Chrome first (`channel="chrome"`), then Playwright's default Chromium.

## Tests

```bash
uv run --with pytest --with playwright --with pillow pytest -q tests
```

The browser tests take tens of seconds per screen, about 4 minutes in total. They are skipped if a browser can't be started.

## Rebuild the examples

```bash
python3 examples/_build.py                     # base template engine + examples/<name>/scene.js → index.html
python3 examples/christmas/_draw_sleigh.py      # sleigh and Rudolph pixel map → santa-sleigh.png (then run _build.py)
```

Models made for one scene (the tree, gingerbread house, sleigh, house, stone lantern, carp and so on) belong only in `examples/*/scene.js`. Don't add them to the skill itself (SKILL.md, references, assets).
