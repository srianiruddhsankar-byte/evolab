# ASSUMPTIONS.md

Quick-reference summary of EvoLab's current model assumptions and known
limitations, as of v0.3.1. This is a **derived** document: the reasoning
behind each item lives in `DESIGN.md` and is not repeated here. If an
assumption changes, update `DESIGN.md` first, then regenerate this summary.

---

## Biological Assumptions

| Assumption | Limitation it implies |
|---|---|
| Fixed population size | Cannot study population-size effects on selection/drift |
| Deterministic truncation selection | Cannot yet model drift-dominated dynamics (v0.1.1+ territory) |
| Elitism (top performers survive unchanged) | No senescence or fitness decay across generations for survivors |
| Scalar fitness (single number per organism) | No trait-level tradeoffs; deferred to v0.5 (see `DESIGN.md` §8a) |
| Exact inheritance except mutation | No recombination, no sexual reproduction, no migration |
| Gaussian mutation, offspring-only, applied after inheritance | Mutation cannot act on survivors within a generation |
| Fitness floor at 0.0, no ceiling | Unbounded fitness growth is possible; floor-clipping distorts effect-size distribution near zero (documented, accepted) |
| Stable environment (no environment model yet) | Cannot study environment-fitness interaction until v0.4 |

## Computational / Software Assumptions

| Assumption | Limitation it implies |
|---|---|
| Single-file, class-light architecture | Not designed for interchangeable mechanism modules (see `DESIGN.md` §8b — considered, rejected for now) |
| Mutation rate / effect SD are placeholders | Not yet calibrated via pilot runs (open task) |
| Deterministic remainder rotation (not randomized) in reproduction | Bonus-child allocation is a function of generation number, not an RNG draw |
| `random.Random(seed)` instance per run | Reproducibility is per-seed, not dependent on call order or global state |

## Known Limitations (not yet addressed)

- Multiple traits per organism: deferred to v0.5 (`DESIGN.md` §8a)
- Plugin/interchangeable-module architecture: deferred, revisit only if v0.4 reveals concrete coupling friction (`DESIGN.md` §8b)
- No performance profiling infrastructure: not yet justified at current population/generation scale (`CHANGELOG.md` v0.3.1)
- Mutation rate and effect SD remain uncalibrated placeholders

---

For the *why* behind every item above, see `DESIGN.md`. For what changed
and when, see `CHANGELOG.md`.