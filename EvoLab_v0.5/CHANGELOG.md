# CHANGELOG

This file did not exist before v0.5.0 (see project notes — it was
outstanding documentation debt since v0.1). Entries for v0.1.0 through
v0.4.0 below are reconstructed from `DESIGN.md`, which has documented
every version's reasoning from the start; they describe what changed and
why, consistent with what `DESIGN.md` already records, but were not
written contemporaneously with those releases.

---

## v0.5.0

**Type:** Biology (evolutionary model change — see `DESIGN.md` §12)

**Scientific question:** Can a population evolve toward a stable
environmental optimum when fitness is an emergent property of an
inherited quantitative trait, rather than something inherited directly?

- Organisms now carry an inherited `trait` value. `fitness` is no longer
  stored ground truth — it's computed via `evaluate_fitness(trait,
  trait_optimum, landscape_width)`, a fixed Gaussian fitness landscape,
  and cached. This is checked as an invariant every generation.
- Introduces **stabilizing selection**: fitness is now a non-monotonic
  function of trait, peaking at `trait_optimum` and falling off
  symmetrically in both directions. Every prior version implicitly
  modeled "higher is always better."
- Mutation now perturbs `trait` (clamped to [0, 1]), not fitness.
  Mutation logging splits trait direction and fitness consequence into
  separate fields, since a trait increase can now be a fitness decrease
  (overshooting the optimum) — collapsing these into one "Effect Type"
  column, as prior versions did, would hide this behavior.
- New config fields: `trait_optimum`, `landscape_width`,
  `founder_trait_min`, `founder_trait_max`. Treated as pilot-calibrated
  experimental parameters, not derived constants — same precedent as
  v0.2's `mutation_rate`/`mutation_effect_sd`.
- **"Fixation" is retired** as a single fitness-variance-based event.
  Under a symmetric Gaussian landscape, two organisms equidistant from
  the optimum on opposite sides have identical fitness but different
  traits, so fitness variance alone can misleadingly read as "converged."
  Replaced by three independently-tracked statistics/events: adaptive
  convergence (mean distance to optimum), trait convergence (trait
  variance), and fitness convergence (fitness variance) — not guaranteed
  to co-occur. First pilot run confirmed this isn't hypothetical: one run
  hit trait convergence at generation 13 while still 0.40 away from the
  optimum.
- Bug found and fixed during implementation: `reproduce_population()`
  was copying `fitness` into every survivor/offspring dict but not the
  new `trait` field, causing an immediate `KeyError` on first mutation.
- Bug found and fixed during release-readiness testing: `analyze.py`'s
  overshoot-detection statistic conflated genuine peak-crossing with
  ordinary descent from the far side of the optimum (both produce
  `Trait Direction=Decrease, Fitness Consequence=Beneficial`). Fixed to
  test whether `trait_before`/`trait_after` are on opposite sides of
  `trait_optimum` — the actual definition of "crossed the peak."
  Corrected count (rate=0.05, 100 gens test): 787 genuine crossings,
  down from 821 under the old, overcounting logic.
- Reproducibility verified: identical `generation_stats` and
  `mutation_log` CSVs across two independent runs of the same seed/config.
- **Baseline finalized:** `mutation_rate` set to 0.05 (from initial
  default 0.01) in `configs/baseline.json`, based on pilot calibration —
  see `experiments/v0.5_findings.md`. 9/10 benchmark seeds reach
  adaptive convergence within the existing 50-generation budget under
  this setting (release criterion: at least 8/10). `generations`,
  `landscape_width`, founder range, and `trait_optimum` unchanged.
- **Known limitation found during pilot calibration:** `landscape_width`
  has no effect on realized selection dynamics under EvoLab's rank-based
  truncation selection — any positive width produces the identical
  fitness ranking by distance-to-optimum, so the same organisms survive
  regardless of width. Confirmed empirically (bit-identical ensemble
  results at `width=0.15` vs. `width=0.30`, at two different mutation
  rates). Documented in `DESIGN.md` §12; CLI help text and docstrings
  corrected accordingly. Would require fitness-proportionate selection
  to become a real dynamical lever — out of scope for v0.5.
- Multi-trait evolution deferred a second time, past v0.5 — see
  `DESIGN.md` §8a's second correction.
- `DESIGN.md` §12 added; corrections appended to §5 (scalar-fitness
  assumption superseded) and §8a (multi-trait re-deferred).
- `analyze.py`: new headline plot (mean distance to optimum by seed,
  replacing mean fitness, which saturates near 1.0 once adapted);
  variance plot now shows trait variance instead of fitness variance;
  mutation-effect histogram now reads trait change instead of fitness
  change; "fixation" terminology removed from summary output.

---

## v0.4.0

**Type:** Engineering (reproducibility — see `DESIGN.md` §10)

**Question:** Can an experiment be fully specified, run, and reproduced
without editing code?

- JSON config files (`configs/*.json`) can now fully describe an
  experiment; CLI flags override config file values.
- Every overridable CLI flag defaults to `None` internally, distinguishing
  "not typed" from "explicitly chosen," so a config file's values are
  never silently clobbered by unset CLI defaults.
- `mutation_enabled` became config-file-settable via a real tri-state
  (`--mutation-enabled` / `--no-mutation-enabled`), replacing the old
  `--no-mutation` flag, which could only ever mean "off."
- Run metadata now records which config file (if any) was used.
- No new biology; the evolutionary model is identical to v0.3.1.
  Environment-dependent fitness, originally planned for v0.4, was moved
  to v0.5 instead — see `DESIGN.md` §8c.

---

## v0.3.1

**Type:** Engineering (data integrity — see `DESIGN.md` §9)

**Question:** Is the data this simulator produces actually correct?

Five corrections to v0.3.0, found through actual use, not speculative
maintenance:

- Dominant-lineage ties now honestly report `None` instead of picking an
  arbitrary winner via `Counter` insertion order. Sweep detection
  requires two genuine (non-tied) dominant lineages.
- The "extra" offspring slot (uneven division among survivors) now
  rotates deterministically by generation number, instead of always
  going to the same low-ID survivors.
- Mutation effect classification (Beneficial/Harmful/Neutral) now uses
  the realized fitness change (after floor clipping), not the raw
  Gaussian draw — both are logged.
- Fixed a bug where a surviving elite's `parent_id` was overwritten to
  point to itself, breaking multi-generation ancestry tracing.
- `check_invariants()` now runs every generation (population size, ID
  uniqueness, no self-parenting), not inferred after the fact.
- Also recorded: v0.3.0 did not in fact implement multiple traits, as an
  earlier roadmap plan had stated — see `DESIGN.md` §8a. A plugin
  architecture for selection/mutation/fitness was considered and
  rejected — see `DESIGN.md` §8b.

---

## v0.3.0

**Type:** Biology (instrumentation only — evolutionary model unchanged
from v0.2)

- Lineage tracking, mutation logging, and event detection (fixation,
  selective sweeps, new fitness records) added on top of the unchanged
  scalar-fitness model from v0.2.
- Module docstring stated directly: "v0.3 does NOT change the
  evolutionary model."

---

## v0.2.0

**Type:** Biology

**Question:** What happens when new variation is continuously introduced
via mutation?

- Introduced rare Gaussian mutation applied to offspring fitness.
- Established ensemble runs (multiple seeds per configuration) as
  mandatory — single-seed runs were found to be actively misleading for
  a now-stochastic model.

---

## v0.1.0

**Type:** Biology

**Question:** Can natural selection alone increase the average fitness of
a population over multiple generations?

- Fixed population size, deterministic truncation selection (top 50%
  survive), exact fitness inheritance (heritability = 1), scalar
  fitness, no mutation, single-seed runs (acceptable for a fully
  deterministic model).
- Result: fitness variance reached zero rapidly (fixation at generation 7,
  seed 42) — qualitatively consistent with Fisher's Fundamental Theorem.
- Demonstrated fitness increase but no new variation entering the
  population, motivating v0.2.