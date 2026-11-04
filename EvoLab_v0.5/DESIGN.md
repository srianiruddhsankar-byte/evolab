# DESIGN.md

This document explains why EvoLab is built the way it is — not what the code does, but the reasoning behind each scientific and engineering choice. It is a living document: new sections are added as the project grows, and old reasoning is never deleted, only built upon.

---

## 1. Purpose

EvoLab exists to turn population genetics theory into something observable and falsifiable, rather than something learned only through equations. Each version of the project isolates one evolutionary mechanism, implements it, and tests one specific question about how that mechanism behaves.

This document answers a single recurring question, asked fresh at every version: **why was EvoLab designed this way?**

---

## 2. Design Principles

These principles govern every decision in this project, from the current single-file architecture to future rewrites. They are the lens every later choice is evaluated through — including the ones documented below.

- Every version answers one scientific question.
- Simplicity is preferred over flexibility until complexity is demonstrably needed.
- Assumptions are explicit, never hidden defaults.
- Scientific claims never exceed what the model's assumptions can support.
- Documentation is part of the implementation, not an afterthought.

---

## 3. Scientific Philosophy

EvoLab is not attempting to be a biologically realistic simulator. Real evolution involves overlapping mechanisms — selection, drift, mutation, recombination, environmental variation — acting simultaneously and confounding each other. A model that includes all of them from the start makes it impossible to know which mechanism produced which outcome.

EvoLab instead treats evolution the way a controlled experiment treats a system: one variable is changed at a time, against a fixed baseline, so that any observed effect can be attributed to a specific, named cause. Realism is added deliberately, version by version, only once the isolated mechanism is understood on its own.

This is why the project is versioned around scientific questions rather than features. "v0.2 adds mutation" is a feature description. "v0.2 asks how mutation interacts with drift-dominated fixation" is an experiment. The second framing is the one this project is built around.

**Not every version asks a biological question, and that's by design (added in v0.4.0).** v0.3.1 and v0.4.0 both shipped without a new scientific question — v0.3.1 asked "is the data this simulator produces actually correct?" and v0.4.0 asked "can an experiment be fully specified and reproduced without editing code?" Both are real, falsifiable questions; they're just engineering questions rather than biological ones. Conflating the two kinds — testing new biology on top of untrustworthy tooling, or padding an infrastructure release with a throwaway biological model — is the actual mistake. Versions alternate between "does the biology behave as expected" (v0.1, v0.2, and next, v0.5) and "can the results be trusted and reproduced" (v0.3.1, v0.4.0) as needed, not on a fixed schedule.

---

## 4. Engineering Philosophy

The codebase follows the same discipline as the model: complexity is added only in response to a problem that has actually appeared, not one that is anticipated. A single-file, class-light v0.1.0 is not a temporary shortcut waiting to be "done properly" — it is the correct architecture for a project whose entire current scientific model is "fixed population, deterministic selection, exact inheritance." Architecture that anticipates v0.5's genome representation today would be solving a problem that doesn't exist yet, at the cost of making today's actual problem harder to reason about.

Architecture changes when the model changes, not before.

This principle was tested directly during the v0.3 → v0.4 planning cycle, when a "plugin architecture" for selection/mutation/fitness was proposed. It was rejected for the same reason stated here: only one implementation of each mechanism exists so far, so an interchangeable-module abstraction would be guessing at a shape the project doesn't yet have evidence for. See §8a.

**This was tested again going into v0.4.0 (added in v0.4.0).** A single-file `main.py` remained unsplit for v0.4.0's config-file work, for the same reason: no observed pain from editing the file, only an anticipated one. The config system was added as two new functions plus a modified `build_config()`, not as a reason to modularize. See §10.

---

## 5. Scientific Model (v0.1.0)

Each assumption below is a deliberate simplification, chosen so that the v0.1.0 scientific question — *can natural selection alone increase the average fitness of a population over multiple generations?* — can be answered without confounding factors. Each entry also states what the assumption rules out, so the boundary of what this version can and cannot claim is explicit rather than implied.

**Fixed population size.** The population neither grows nor shrinks across generations. This removes population-size effects (e.g. genetic drift's known sensitivity to small N) as a variable, isolating selection as the only mechanism in play. It means v0.1.0 cannot speak to how population size itself affects selection outcomes.

**Deterministic truncation selection.** The top-performing individuals by fitness reproduce; there is no randomness in who is selected. This makes the effect of selection maximally visible and directly comparable to Fisher's Fundamental Theorem, which describes selection's effect on fitness variance under idealized conditions. It also means v0.1.0 cannot yet speak to drift-dominated dynamics — that requires probabilistic selection, introduced in v0.1.1.

**Exact fitness inheritance (heritability = 1).** Offspring inherit their parent's fitness value exactly, with no variation introduced during reproduction. This isolates selection's effect from any effect of imperfect heritability or new variation entering the population. It means v0.1.0 cannot address how selection behaves when inheritance itself is noisy or incomplete — a real biological condition this model does not yet represent.

**Scalar fitness.** Each organism is represented by a single fitness number rather than a genome, trait set, or phenotype. This keeps the unit of selection unambiguous while the project focuses purely on selection dynamics. It means v0.1.0 says nothing about how fitness arises from underlying traits or genetics — that begins in v0.3 and is treated properly starting v0.5. *(Correction, added in v0.3.1: v0.3 did not in fact begin trait-based fitness — see §8a. Traits are now planned to begin in v0.5 only.)* *(Correction, added in v0.5.0: this assumption is now superseded. As of v0.5.0, fitness is no longer stored directly — each organism instead carries an inherited quantitative trait, and fitness is computed from it via a fixed environmental fitness landscape. The scalar-fitness abstraction was sufficient for isolating pure selection and mutation dynamics in v0.1–v0.4, but cannot represent trait-environment interactions or non-monotonic (stabilizing) selection. See §12.)*

**No mutation.** The population's fitness distribution can only be reshuffled by selection, never expanded with new variation. This ensures any change in average or variance observed in v0.1.0 is attributable to selection alone, not to new variation appearing mid-experiment. It means v0.1.0 cannot distinguish selection's effect from mutation's effect — that comparison is the explicit purpose of v0.2.

**Single-seed runs.** v0.1.0 does not yet run multiple seeds per configuration. This is acceptable for a deterministic model, since deterministic truncation selection produces the same outcome regardless of seed. It becomes a real limitation the moment stochasticity enters the model in v0.1.1, which is why ensemble runs are planned there rather than here.

---

## 6. Software Architecture

**Why one file?** The current scientific model has one population, one selection rule, and one inheritance rule. Splitting this into `population.py`, `organism.py`, and `selection.py` would create module boundaries around a system that doesn't yet have separable concerns — the split would be organizational theater, not a reflection of real structure in the problem.

**Why no classes beyond what exists?** Class hierarchies are a commitment to a particular way of modeling relationships between entities. Committing to that structure before the model has more than one kind of entity (a population of scalar-fitness individuals) would be guessing at a shape the project doesn't have evidence for yet.

**Why no premature abstraction?** Abstraction has a cost: it makes the specific case harder to read in exchange for flexibility that may never be used. `main.py` currently does exactly what v0.1.0 needs and nothing more. When v0.5's genome rewrite happens, it will happen because the organism model has outgrown a scalar, not because a hypothetical future need was guessed at in advance.

---

## 7. Data Collection

**Why these statistics?** Average fitness, highest fitness, lowest fitness, fitness variance, and population size are the minimum set of measurements that can answer the v0.1.0 scientific question. Average fitness shows whether selection is working. Variance shows whether the population is converging — the specific quantity Fisher's theorem makes a claim about. Highest and lowest fitness bound the distribution without requiring a full histogram. Population size is recorded because it is currently fixed, and any deviation would indicate a bug, not a scientific finding.

**Why CSV?** CSV is the simplest format that is both human-readable and immediately usable by any plotting or analysis tool. No schema, no dependencies, no format that requires justification of its own.

---

## 8. Future Architectural Evolution

Architecture changes when the model requires it, not in anticipation of it. The following are the known points at which the current single-file, scalar-fitness architecture is expected to be outgrown:

- **v0.2 (mutation):** Introduces the first source of new variation. Architecture is not expected to change — mutation modifies the reproduction step, not the organism representation.
- **v0.3 (multiple traits):** The scalar fitness model becomes insufficient once fitness must be derived from more than one trait. This is the first point where the organism representation itself needs to change.
- **v0.5 (explicit genome):** Planned as a deliberate rewrite of the organism model, not an incremental extension. This is called out now so that when it happens, it is understood as a scheduled architectural transition rather than a sign that v0.1.0–v0.4 were built wrong.

### 8a. Correction: v0.3 did not implement multiple traits (added in v0.3.1)

The plan above states v0.3 as "the first point where the organism representation itself needs to change." In practice, v0.3.0 shipped as an instrumentation-only release (lineage tracking, mutation logging, event detection) on top of the unchanged scalar-fitness model from v0.2. Its own module docstring says so directly: *"v0.3 does NOT change the evolutionary model."*

This is recorded here as a deliberate, acknowledged scope change, not corrected retroactively by pretending v0.3 did something it didn't. Multiple traits remain deferred to the v0.5 organism-model rewrite referenced above. ~~v0.4 (environment-dependent fitness) will therefore also operate on the scalar-fitness model — environment will modulate a single fitness number, not interact with multiple traits.~~ **Superseded, see §8c.** This is a real limitation of v0.4's scope, named explicitly here so it isn't rediscovered by surprise later: v0.4 cannot yet ask how environment interacts with trait-level tradeoffs, because there are no traits yet to trade off.

**Why not implement multi-trait now, before v0.4?** Because doing so would mean making a second major organism-model change (multi-trait) immediately followed by a third (v0.5's genome rewrite) in quick succession, with no version in between to isolate and understand multi-trait dynamics on their own — which is exactly the "one variable at a time" discipline this document is built around (§3). Multi-trait, when it happens, deserves its own version and its own scientific question, not a rushed insertion ahead of a rewrite that will change the organism model again shortly after.

**Second correction, added in v0.5.0: multi-trait is deferred again, past v0.5.** The plan above (and §5's original wording) implied traits, plural, would arrive "properly starting v0.5." In practice, v0.5.0 introduces exactly ONE quantitative trait, not multiple. This is a deliberate scope decision, not an oversight: v0.5 already changes three things at once relative to v0.4 (explicit inherited trait replacing implicit scalar fitness, an environment that computes fitness rather than storing it, and non-monotonic/stabilizing selection). Adding trait-to-trait interactions (tradeoffs, pleiotropy, correlated evolution) on top of that would violate the same "one variable at a time" principle this correction note is itself invoking a second time. Multi-trait remains a real, deliberately deferred future question — likely v0.6 or later — not a cancelled one.

### 8b. Plugin architecture: considered and rejected for now (added in v0.3.1)

During v0.3 → v0.4 planning, the idea of a plugin/interchangeable-module architecture for selection, mutation, and fitness computation was raised — allowing these mechanisms to be swapped without touching the rest of the codebase. This was rejected for v0.3.1 and v0.4 on the same grounds as §6: there is currently exactly one implementation of each mechanism. An abstraction layer designed around interchangeability, with no second implementation yet to prove the interface is even right, is speculative architecture — the exact anti-pattern this document has argued against since v0.1.0.

This is not a permanent rejection. If ~~v0.4's environment-dependent fitness work~~ **v0.5's trait/environment work (see §8c)** reveals concrete coupling problems in practice (for example, mutation code needing to reach into environment state in ways that are awkward under the current structure), that friction — observed, not predicted — would be legitimate evidence to revisit this decision. The distinction that matters: design in response to friction you have actually hit, not friction you are anticipating.

### 8c. Correction: environment-dependent fitness moved from v0.4 to v0.5 (added in v0.4.0)

§8a and §8b both describe v0.4 as the version that introduces environment-dependent fitness. That plan changed before v0.4 shipped, and the reasoning is worth recording rather than quietly erasing.

Two ways environment could modulate fitness were considered:

1. **Environment as a multiplier on stored fitness** (`fitness = fitness * environment_factor`) — cheap to implement, but biologically hollow. Nothing about the organism has any structure for an environment to act on; the "environment" becomes an arbitrary number scaling an already-arbitrary number. This would not be modeling an environment, it would be relabeling noise.
2. **Environment as a fitness landscape acting on a trait** (`fitness = f(trait, environment_optimum)`, e.g. fitness falling off with distance from an optimum) — biologically real, but requires the organism to have a trait at all, which v0.2/v0.3 deliberately deferred (§5, §8a).

Building option 1 now and replacing it with option 2 at the v0.5 genome rewrite would mean building the same concept twice and discarding the first attempt — the opposite of this document's "one variable at a time, do it once" discipline (§3, §8a). So: **v0.4 remains an engineering-only release** (see §10). v0.5 is where scalar fitness is replaced by a computed `trait -> environment -> fitness` model, and environment-dependent fitness is asked and answered properly, once, rather than approximated twice.

---

## 9. Data Integrity Corrections (v0.3.1)

v0.3.1 shipped no new biology and no new scientific question (§3). Its role was to make v0.3's data trustworthy before further versions build on it — five specific corrections, each protecting a principle from §2.

**Honest statistics over convenient ones.** v0.3.0 broke ties in "dominant lineage" by Python's `Counter` insertion order, silently picking a winner where none scientifically existed. v0.3.1 reports `None` on a genuine tie. This is the same commitment as §2's "scientific claims never exceed what the model's assumptions can support" — applied to a data structure, not just a written claim. Selective sweep detection was corrected downstream of this fix: a sweep now requires two *genuine* (non-tied) dominant lineages whose identity actually changed, not a tie resolving into ambiguity.

**Deterministic corrections, not randomized ones.** v0.3.0 always gave the "extra" offspring slot (from uneven division of reproduction slots among survivors) to the same low-ID survivors, a systematic bias. The fix rotates which survivor receives it, keyed on generation number — not randomized, deliberately. Adding a second random draw on top of an already-stochastic mutation model would make it harder to attribute observed effects to mutation specifically (§3's "one variable at a time").

**Realized effects over intended effects.** Mutation's Beneficial/Harmful/Neutral classification was based on the raw Gaussian draw, not what actually happened to the organism after the fitness floor clipped it. Near the floor, a mutation with a large negative raw effect could be fully absorbed by clipping — the raw-draw classification would call this "harmful" when the organism's fitness didn't change at all. Both the raw and realized values are now logged, so this distinction is auditable rather than asserted.

**True ancestry over convenient ancestry.** A surviving elite's `parent_id` was being overwritten to point to itself. This broke the ability to trace ancestry more than one generation back for any lineage that had survived multiple generations unchanged.

**Structural correctness checked continuously, not assumed.** `check_invariants()` now runs every generation (population size, ID uniqueness, no organism is its own parent), so a structural bug is caught the moment it happens rather than inferred later from suspicious-looking statistics.

---

## 10. Configuration & Reproducibility (v0.4.0)

Like v0.3.1, v0.4.0 asks an engineering question, not a biological one (§3): *can an experiment be fully specified, run, and reproduced without editing code?*

**Why config files, and why now.** v0.5's trait/environment work (§8c) multiplies the parameter space that already existed (mutation rate × sigma × population size × seed) by whatever new trait/environment parameters it introduces. Hand-editing constants or retyping long CLI commands does not scale across that many combinations, and a forgotten flag silently produces an unreproducible run. This is evidence-based, not anticipatory: the ensemble-seed discipline already established (§5, "single-seed runs are misleading") was already straining against CLI-only configuration before v0.5 makes it worse.

**Why CLI flags override config files, not the reverse.** A config file gives a reusable, named, shareable description of one experiment (e.g. `configs/baseline.json`). CLI flags let a one-off variant be run without writing a new file. Precedence has to run one direction consistently, and "the most specific, most recently typed instruction wins" is the direction that supports both use cases without contradiction.

**Why `mutation_enabled` had to be config-file-settable, not CLI-only.** If two people (or two runs) used the same config file but different CLI mutation flags, the config file would no longer fully describe the experiment — it would describe *part* of it, with a silent asterisk depending on how it was invoked. That breaks the exact property config files exist to provide: a config file plus a seed should reproduce a run completely, with nothing left to depend on unrecorded shell history.

**Why no file split (see also §4, §6).** No pain had been observed from editing a single `main.py`, only anticipated pain. The config system was added as two functions (`load_config_file`, and a modified `build_config`) rather than as justification for restructuring the file. Consistent with §6: architecture changes when the model requires it, and nothing about loading a JSON file requires a new module boundary.

---

## 12. Scientific Model (v0.5.0)

### Scientific question

Can a population evolve toward a stable environmental optimum when fitness is an emergent property of an inherited quantitative trait, rather than something inherited directly?

This is EvoLab's first major evolutionary-model change since v0.1.0. Every version from v0.1 through v0.4 left the organism representation itself alone (§8a documents this explicitly) — fitness was always a stored scalar, handed to a founder at birth and occasionally nudged by mutation. v0.5.0 changes what an organism fundamentally *is*.

### The model

```
Trait (inherited, mutated)
    |
    v
Environment (fixed Gaussian landscape)
    |
    v
Fitness (computed, cached — never assigned directly)
    |
    v
Selection (unchanged truncation, ranks by fitness)
```

**Trait replaces stored fitness as the inherited quantity.** Each organism carries a single continuous `trait` value. `fitness` is still present on the organism dict, but only as a cached, derived value — the invariant `fitness == evaluate_fitness(trait, trait_optimum, landscape_width)` must hold for every organism, every generation, and is checked by `check_invariants()`. Rules in: an explanation for why an organism has the fitness it has. Rules out: fitness ever being assigned directly anywhere outside `evaluate_fitness()` — a violation of this is a bug, not a modeling choice.

**Fitness landscape is a fixed, symmetric Gaussian centered on an optimum.** `fitness = exp(-(trait - optimum)^2 / (2 * width^2))`, bounded (0, 1], maximized at `trait == optimum`. This is deliberately non-monotonic — the first time EvoLab has modeled a trait that can be *too extreme* in either direction, not just "too low." This introduces **stabilizing selection**. Implemented as a plain function, not an `Environment` class: there is exactly one implementation, and per §8b, designing an interchangeable interface before a second implementation exists to prove the interface is right would be the same speculative architecture already rejected once for selection/mutation. `trait_optimum` is fixed (non-moving) for this version — a changing environment is a distinct, deferred scientific question.

**Mutation acts on trait, not fitness.** Gaussian perturbation of `trait` (same mechanism as v0.2/v0.3.1, redirected to a different field), clamped to [0, 1], followed by recomputing fitness from the new trait. Because the landscape is non-monotonic, trait direction and fitness consequence are logged **separately** and can disagree: a trait increase can be a fitness *decrease* if it overshoots the optimum. Collapsing these into one "Effect Type" column, as v0.2/v0.3.1 did, would hide exactly the behavior this version exists to demonstrate.

**Trait is bounded [0, 1], clamped.** Same category of known limitation as v0.2's fitness floor: clamping near a boundary can systematically absorb mutations, biasing dynamics near the edge. `trait_optimum` and `founder_trait_min`/`founder_trait_max` should generally be chosen to keep meaningful dynamics away from the boundary, though this is a documented limitation, not a solved one.

**Founder initialization and optimum placement are experimental parameters, not derived biological constants.** Treated identically to how §5 and v0.2 already require calibrating `mutation_rate`/`mutation_effect_sd` via pilot runs rather than asserting a value from first-principles reasoning: the only *frozen* claim is the relationship — founders begin measurably distant from the optimum, so adaptation is observable rather than assumed. The specific numbers (`founder_trait_min=0.0`, `founder_trait_max=0.3`, `trait_optimum=0.75`, `landscape_width=0.15` as shipped in `configs/baseline.json`) are provisional defaults pending calibration, exactly like v0.2's mutation defaults were.

**Selection and reproduction are unchanged.** `select_survivors()` and `reproduce_population()` only ever compare/copy `fitness`; neither needed to change at all. This is the direct payoff of keeping fitness a plain, comparable scalar since v0.1.0 — selection doesn't need to know how fitness was produced.

**Known limitation, found during v0.5 pilot calibration: `landscape_width` does not affect realized selection dynamics.** `select_survivors()` uses rank-based truncation selection (the top `survivor_count` by fitness survive) — it was never redesigned for v0.5, per the point above. For any `width > 0`, `evaluate_fitness()` is a strictly monotonic decreasing function of distance from `trait_optimum`: an organism closer to the optimum always has higher fitness than one farther away, regardless of width. Since truncation selection only uses *rank*, never fitness *magnitude*, the identical set of organisms survives at every width — confirmed empirically by running pilot calibration at `width=0.15` and `width=0.30` at two different mutation rates and observing bit-identical ensemble outcomes. `width` still has real effects — it changes fitness magnitude, and therefore when fitness-based events (new fitness record, fitness convergence) fire, and what raw numbers appear in logs — but it does not change which organisms reproduce or how the trait distribution evolves. This would only become a genuine dynamical lever under fitness-*proportionate* selection (reproduction probability scaling with relative fitness), which is out of scope for v0.5 — changing the selection mechanism is a decision for a later, deliberate version, not a quiet patch here. Framing `landscape_width` as controlling "selection strength" (as informally discussed during v0.5's design) is incorrect for the selection mechanism as implemented, and is corrected here rather than silently.

### Convergence and diversity: three separate statistics, not one

The single "fixation" event used in v0.1.0–v0.4.0 (`fitness variance == 0.0`) is **retired**. Under a symmetric Gaussian landscape, two organisms equidistant from the optimum on opposite sides have identical fitness but different traits — fitness variance can misleadingly read as "converged" while the population is genuinely bimodal in trait space. Three independent statistics replace it, and are **not** guaranteed to co-occur:

- **Adaptive convergence** (`Mean Distance To Optimum`) — has the population adapted?
- **Trait convergence** (`Trait Variance`) — has the population become genetically uniform?
- **Fitness convergence** (`Fitness Variance`) — are organisms similarly well-adapted?

This is not a hypothetical concern: the first pilot run of this version produced exactly this dissociation — a population reached trait convergence (variance → 0, single surviving lineage) at generation 13 while still 0.40 away from the optimum, having lost genetic diversity to drift before finishing adaptation. Adaptive convergence and trait convergence measuring different things is a real, observed property of this model, not a theoretical edge case.

### Included / excluded

**Included:** one quantitative trait; Gaussian stabilizing selection; fixed optimum; mutation on trait; computed (never directly assigned) fitness; independent trait/fitness/adaptive diversity tracking.

**Excluded (deliberately deferred):** multiple traits (deferred a second time — see §8a's second correction); a changing/moving optimum; genetic recombination; migration; drift as a named, isolated mechanism; speciation; literal genome sequences (DNA, alleles, chromosomes) — the "genome" here is a single continuous number, the minimal representation needed to make trait-environment-fitness meaningful, not a claim about molecular biology.

### Benchmark seeds and release criterion

`DEFAULT_SEEDS` (`[42, 7, 19, 88, 101, 256, 314, 500, 777, 999]`) has been the project's seed list since v0.2 and is treated here as the frozen benchmark set, not something to be replaced per version — v0.1's seed-42 finding (fixation at generation 7) is only comparable to later versions' seed-42 runs because the seed itself hasn't changed. v0.5's release criterion: at least 8 of the 10 benchmark seeds must reach adaptive convergence within the configured generation budget. Verified at the finalized baseline (`mutation_rate=0.05`): 9/10 converged, with the nine converged seeds clustered well clear of the threshold rather than sitting borderline against it — see `experiments/v0.5_findings.md`.

---

## 13. Closing Remarks

EvoLab's architecture and scientific model are deliberately behind what a "complete" evolutionary simulator would look like. That gap is not a deficiency to be apologized for — it is the record of which mechanisms have been isolated and understood so far, and which have not. Each future version's addition to this document should extend that record, not replace it.