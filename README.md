# TermTank

A terminal-based fishtank starter using Python `curses`.

Fish occasionally emit tiny bubble clusters from their mouths.
Seaweed patches spawn at startup and sway with unique per-plant shapes.

## Run

```bash
.venv/bin/python tank.py
```

Kelp variant (lots of fish + very tall seaweed):

```bash
.venv/bin/python kelp_tank.py
```

Infinite ocean-window variant:

```bash
.venv/bin/python infinite_tank.py
```

Borderless full-terminal variant:

```bash
.venv/bin/python boundless.py
```

Config-driven stocked tank (requires JSON path arg):

```bash
.venv/bin/python config_tank.py tank_config.example.json
```

Config fields:
- `tank_title`: string
- `seaweed.quantity`: number of seaweed plants
- `seaweed.height`: fixed seaweed height
- `fish`: list of fish objects, each requiring:
	- `species`
	- `nickname` (optional)
	- `weight`
	- `length`
	- `location`
	- `description`

When a fish species is selected in the menu details page, the configured catch
entries are shown with nickname (if set), weight, length, location, and description.

Press `q` to quit.

Controls:
- `m` opens fish menu
- `f` cycles foreground color
- `q` quits

In the boundless variant, `f` still cycles foreground color and `q` quits; no
control hints are shown on screen.

## Creating A New Tank Setup

The simulation now uses a `Tank` object that owns bounds and spawned entities.

```python
from models import Tank, make_seaweed_patch
from fish import make_initial_fish

tank = Tank.create_for_terminal(height=40, width=120, title=" REEF TANK ")
if tank is not None:
	tank.ensure_seeded(rng, make_initial_fish, make_seaweed_patch)
```

Seaweed instances are standard `Seaweed` objects with configurable `height` and
`branch_number` attributes, plus sway/look parameters.

Rendering is isolated in `renderer.py` via `TankRenderer`, so you can create
new visual tank styles by subclassing or replacing the renderer while keeping
simulation state in `Tank`.
