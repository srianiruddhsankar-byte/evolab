# EvoLab: An Evolution Simulator Built to Test One Question at a Time

A from-scratch Python simulator of a population evolving under selection and mutation. Each version is built to answer **one specific, falsifiable question** instead of piling on features.

**Status: early stage.** **Current version: v0.5.0** → full docs in [`EvoLab_v0.5/README.md`](EvoLab_v0.5/README.md)

## The model (v0.5)

- Each organism carries one inherited quantitative **trait**.
- Fitness comes from a **Gaussian fitness landscape** that peaks at an environmental optimum, so selection is **stabilizing**: a trait can be too extreme in either direction.
- **Truncation selection** keeps the top 50% each generation; offspring get rare **Gaussian mutations**.
- **Lineage IDs** track ancestry.
- The simulator detects and logs events as they happen: adaptive convergence, trait convergence, fitness convergence, **selective sweeps**, and new fitness records.
- Runs are repeated across **multiple random seeds** and summarised as an ensemble, so results aren't one lucky run.

## Sample results

| Mean fitness by seed | Surviving lineages |
|---|---|
| ![](EvoLab_v0.5/results/figures/mean_fitness_by_seed_v0.5.0.png) | ![](EvoLab_v0.5/results/figures/surviving_lineages_v0.5.0.png) |

| Trait variance by seed | Mutation effect distribution |
|---|---|
| ![](EvoLab_v0.5/results/figures/trait_variance_by_seed_v0.5.0.png) | ![](EvoLab_v0.5/results/figures/mutation_effect_distribution_v0.5.0.png) |

## Quick start

```bash
cd EvoLab_v0.5
python3 -m venv .venv && source .venv/bin/activate
pip install matplotlib
python3 main.py --config configs/baseline.json
python3 analyze.py
```

The simulator itself uses only the Python standard library. Design reasoning lives in [`DESIGN.md`](EvoLab_v0.5/DESIGN.md), assumptions in [`ASSUMPTIONS.md`](EvoLab_v0.5/ASSUMPTIONS.md) and history in [`CHANGELOG.md`](EvoLab_v0.5/CHANGELOG.md).

## Tech

Python (standard library) · matplotlib · CSV/JSON experiment logs
