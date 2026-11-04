# EvoLab

A from-scratch Python evolution simulator, built to answer one specific,
falsifiable scientific question per version rather than to accumulate
features.

Currently at **v0.5.0** — see `CHANGELOG.md` for full version history.
(`ROADMAP.md`, for what's deliberately deferred and why, is planned but
not yet written — see `DESIGN.md` §8/§8a/§8c for the deferral reasoning
in the meantime.)

## What EvoLab does right now

A population of organisms, each carrying a single inherited quantitative
**trait**, evolves under deterministic truncation selection (the top 50%
survive each generation) and rare Gaussian mutation applied to the trait
of offspring. Fitness is no longer stored directly — it's *computed* from
an organism's trait via a fixed Gaussian fitness landscape that peaks at
an environmental optimum and falls off symmetrically in both directions.
This introduces **stabilizing selection**: a trait can now be too extreme
in either direction, not just "too low." Ancestry is tracked via lineage
IDs, and the simulator detects and logs scientific events as they happen:
adaptive convergence, trait convergence, fitness convergence, selective
sweeps, and new fitness/adaptation records.

v0.5 is EvoLab's first major evolutionary-model change since v0.1 — see
`DESIGN.md` S12 for the full reasoning, including why "fixation" (a
single fitness-variance-based event in earlier versions) was retired in
favor of three independently-tracked convergence signals.

## Installation

```bash
git clone <your-repo-url>
cd EvoLab
python3 -m venv .venv
source .venv/bin/activate
pip install matplotlib
```

No other dependencies — `main.py` uses only the Python standard library.
`matplotlib` is needed for `analyze.py`'s plots.

## Quick Start

Run with all defaults (population 100, 50 generations, 10 seeds):

```bash
python3 main.py
```

Run using a named config file:

```bash
python3 main.py --config configs/baseline.json
```

Override a specific value from a config file without editing it:

```bash
python3 main.py --config configs/baseline.json --seeds 1 2 3
```

Disable mutation entirely (selection alone, acting on the founders' fixed
initial trait distribution — no new variation ever enters the population):

```bash
python3 main.py --config configs/baseline.json --no-mutation-enabled
```

After a run, generate plots and a summary from the results:

```bash
python3 analyze.py
```

## Configuration

Any run can be fully described by a JSON file in `configs/`:

```json
{
  "version": "0.5.0",
  "pop_size": 100,
  "generations": 50,
  "survival_rate": 0.5,
  "mutation_enabled": true,
  "mutation_rate": 0.01,
  "mutation_sd": 0.05,
  "trait_optimum": 0.75,
  "landscape_width": 0.15,
  "founder_trait_min": 0.0,
  "founder_trait_max": 0.3,
  "seeds": [42, 7, 19, 88, 101, 256, 314, 500, 777, 999]
}
```

`trait_optimum` and `landscape_width` describe the environment's Gaussian
fitness landscape (see `DESIGN.md` S12) — `landscape_width` controls
fitness *magnitude* (how sharply fitness falls off with distance from
the optimum), not selection outcome. **Known limitation:** under
EvoLab's rank-based truncation selection, `landscape_width` has no
effect on which organisms survive or on trait trajectories — any
positive width produces the same fitness ranking. `founder_trait_min`/
`_max` describe the range the founding population's trait is drawn
from. Like `mutation_rate`/`mutation_sd`, none of these are asserted as
"correct" values — they're experimental parameters intended for
pilot-run calibration, not derived biological constants.

CLI flags always override a loaded config file's values. This means a
config file gives a reusable named baseline (e.g. `configs/baseline.json`),
while CLI flags still let you run a quick one-off variant without writing
a new file. See `configs/example_mutation_sweep.json` for a second
example.

## Project Structure

```
EvoLab/
├── main.py                        # simulation + CLI/config entry point
├── analyze.py                     # reads results/, produces plots + summary
├── compare_versions.py            # compares results across versions
├── configs/                       # named, reusable experiment configs
│   ├── baseline.json
│   └── example_mutation_sweep.json
├── experiments/                   # written scientific findings per version
│   └── baseline.md
├── results/                       # per-run CSV output (generation stats, ensemble summary)
├── logs/                          # per-run CSV/JSON output (mutations, events, metadata)
├── README.md                      # this file
├── DESIGN.md                      # scientific + engineering rationale
├── CHANGELOG.md                   # version history
└── LICENSE                        # MIT
```

## Reproducing a Run

Every run writes `logs/experiment_metadata_v<VERSION>.json`, recording the
config file used (if any), git commit hash, all resolved parameters, and
wall-clock runtime. Given that file, the exact experiment can be rerun.

## Documentation

- **`DESIGN.md`** — why the model works the way it does, and its known
  limitations.
- **`CHANGELOG.md`** — what changed in each version and why.
- **`ROADMAP.md`** — planned, not yet written. In the meantime,
  deferred features and their reasoning are documented inline in
  `DESIGN.md` (see §8, §8a, §8c, §12).
- **`experiments/`** — written findings from specific experiments.

## License

MIT — see `LICENSE`.