"""
================================================================================
EvoLab v0.5.0
================================================================================

Version Philosophy
-------------------
v0.5 is EvoLab's first major evolutionary-model rewrite since v0.1. Every
prior version left the core model alone -- fitness was always a stored
scalar handed to an organism at birth and occasionally nudged by mutation.
v0.5 changes what an organism fundamentally *is*: it now carries an
inherited TRAIT, and fitness is *computed* from that trait via a fixed
environmental fitness landscape, rather than stored as ground truth.

Scientific Question
--------------------
"Can a population evolve toward a stable environmental optimum when
fitness is an emergent property of an inherited quantitative trait,
rather than something inherited directly?"

This introduces STABILIZING SELECTION for the first time: fitness is a
non-monotonic (Gaussian) function of trait, peaking at a fixed optimum
and falling off symmetrically in both directions. Previously, "more
fitness" was always better by definition -- there was no way to model a
trait that could be too extreme in either direction. See DESIGN.md S12.

Summary of changes from v0.4.0:
    - Organisms now carry a "trait" field (the inherited, heritable
      quantity) in addition to "fitness" (a derived, cached value).
      INVARIANT: trait is the source of truth; fitness must never be
      mutated directly -- it is always recomputed via evaluate_fitness().
    - New evaluate_fitness(trait, optimum, width) function implements the
      Gaussian fitness landscape. This is deliberately a plain function,
      not an Environment class -- there is exactly one implementation,
      and per DESIGN.md S8b, an interface shouldn't be designed around
      interchangeability until a second implementation exists to prove
      it's the right shape.
    - Mutation now perturbs organism["trait"] (clamped to [0, 1]) instead
      of organism["fitness"]. Fitness is recalculated after every
      mutation. Mutation logging now separately records trait direction
      and fitness consequence, since these can now disagree (a trait
      increase can be a fitness decrease, if it overshoots the optimum).
    - "Fixation" (fitness variance == 0) is RETIRED as a concept. Under a
      symmetric Gaussian landscape, two organisms equidistant from the
      optimum on opposite sides have identical fitness but different
      traits -- fitness variance can misleadingly read as "converged"
      while the population is genuinely bimodal in trait space. Three
      separate statistics replace it: mean distance to optimum (adaptive
      convergence), trait variance (genetic diversity), and fitness
      variance (fitness diversity), tracked independently.
    - New config fields: trait_optimum, landscape_width,
      founder_trait_min, founder_trait_max.

Scientific Assumptions (v0.5)
-------------------------------------------------------
- Single continuous quantitative trait per organism (multi-trait
  deliberately deferred a second time -- see DESIGN.md S8a correction).
- Trait bounded to [0, 1]; documented boundary-clamping distortion, same
  category of known limitation as v0.2's fitness floor.
- Environment is a FIXED (non-moving) Gaussian optimum for this version.
  A changing environment is a distinct, deferred scientific question.
- Fitness = exp(-(trait - optimum)^2 / (2 * width^2)); bounded (0, 1].
- Mutation acts on trait, not fitness.
- Selection mechanism (deterministic truncation) is UNCHANGED -- it only
  ever compares fitness values, and doesn't need to know how they were
  produced. This is the payoff of keeping fitness a plain comparable
  scalar since v0.1.
- founder_trait_min/max and trait_optimum are experimental parameters,
  not derived biological constants -- calibrate via pilot runs, same
  treatment as v0.2's mutation_rate/mutation_effect_sd.

Author: Srianiruddh Sankar
================================================================================
"""

import argparse
import csv
import itertools
import json
import math
import random
import statistics
import subprocess
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

# ==========================================================================
# Configuration (hardcoded fallbacks; overridable via config file and/or
# CLI -- see parse_args() and build_config())
# ==========================================================================

SIMULATION_NAME = "Natural Selection + Mutation + Stabilizing Selection (Trait-Based Fitness)"
VERSION = "0.5.0"

SCIENTIFIC_QUESTION = (
    "Can a population evolve toward a stable environmental optimum when "
    "fitness is an emergent property of an inherited quantitative trait, "
    "rather than something inherited directly? Fitness is now a "
    "non-monotonic (Gaussian) function of trait, introducing stabilizing "
    "selection for the first time. See DESIGN.md S12."
)

DEFAULT_POP_SIZE = 100
DEFAULT_GENERATIONS = 50
DEFAULT_SEEDS = [42, 7, 19, 88, 101, 256, 314, 500, 777, 999]
DEFAULT_SURVIVAL_RATE = 0.50
DEFAULT_MUTATION_ENABLED = True
DEFAULT_MUTATION_RATE = 0.01
DEFAULT_MUTATION_EFFECT_SD = 0.05

# v0.5 -- fitness landscape and founder initialization. These are
# experimental parameters, not derived biological constants: treated the
# same as mutation_rate/mutation_effect_sd in v0.2, i.e. deliberately
# provisional pending pilot-run calibration, not asserted as "correct."
DEFAULT_TRAIT_OPTIMUM = 0.75
DEFAULT_LANDSCAPE_WIDTH = 0.15
DEFAULT_FOUNDER_TRAIT_MIN = 0.0
DEFAULT_FOUNDER_TRAIT_MAX = 0.3

# Lineage IDs are offset into a distinct range from organism IDs so that a
# bare number in a CSV/log is unambiguous at a glance. Organism IDs start
# at POP_SIZE (after founder IDs 0..POP_SIZE-1). Lineage IDs (for NEW
# lineages created by mutation) start at this offset.
LINEAGE_ID_OFFSET = 1_000_000

BASE_DIR = Path(__file__).parent
RESULTS_DIR = BASE_DIR / "results"
LOGS_DIR = BASE_DIR / "logs"


# ==========================================================================
# CLI / Configuration
# ==========================================================================

def load_config_file(path):
    """
    Load a JSON config file into a plain dict.

    Unknown keys are ignored rather than raising an error -- this means an
    older config file won't break if a future version adds new recognized
    keys, and a config file can carry a human-readable "version" field
    that main.py doesn't need to consume programmatically.
    """
    with open(path) as f:
        return json.load(f)


def parse_args():
    """
    Every overridable flag defaults to None. This is the mechanism that
    makes "CLI overrides config file, config file overrides hardcoded
    defaults" possible -- see build_config()'s resolve() helper for why
    that matters.

    --no-mutation (v0.3.1, store_true-only, could never be represented in
    a config file) is replaced by --mutation-enabled / --no-mutation-enabled
    (BooleanOptionalAction), giving a real tri-state: not specified (None),
    explicitly on, or explicitly off.
    """
    parser = argparse.ArgumentParser(description=SIMULATION_NAME)
    parser.add_argument("--config", type=str, default=None,
                         help="Path to a JSON config file. CLI flags override its values.")
    parser.add_argument("--pop-size", type=int, default=None)
    parser.add_argument("--generations", type=int, default=None)
    parser.add_argument("--survival-rate", type=float, default=None)
    parser.add_argument("--mutation-rate", type=float, default=None)
    parser.add_argument("--mutation-sd", type=float, default=None)
    parser.add_argument("--mutation-enabled", action=argparse.BooleanOptionalAction,
                         default=None,
                         help="Enable/disable mutation. Overrides config file if given. "
                              "Use --mutation-enabled or --no-mutation-enabled.")
    parser.add_argument("--trait-optimum", type=float, default=None,
                         help="Trait value at which fitness peaks (v0.5).")
    parser.add_argument("--landscape-width", type=float, default=None,
                         help="Width of the Gaussian fitness landscape -- controls "
                              "fitness MAGNITUDE (how sharply fitness drops off with "
                              "distance from the optimum), not selection outcome. "
                              "Under EvoLab's rank-based truncation selection, width "
                              "does NOT change who survives -- see DESIGN.md S12 "
                              "'Known limitation: landscape_width and selection.' "
                              "(v0.5).")
    parser.add_argument("--founder-trait-min", type=float, default=None,
                         help="Lower bound of founder population's initial trait "
                              "distribution (v0.5).")
    parser.add_argument("--founder-trait-max", type=float, default=None,
                         help="Upper bound of founder population's initial trait "
                              "distribution (v0.5).")
    parser.add_argument("--seeds", type=int, nargs="+", default=None)
    parser.add_argument("--debug", action="store_true")
    return parser.parse_args()


def build_config(args):
    """
    Resolve final configuration from three layers, lowest to highest
    priority:
        1. Hardcoded DEFAULT_* constants
        2. The config file (if --config was given)
        3. Explicit CLI flags

    Why this is safe: parse_args() defaults every overridable flag to
    None, so a CLI value of None unambiguously means "the user did not
    type this flag," making it safe to fall through to the config file
    (or the hardcoded default) instead of silently overwriting it. This
    guards against the classic beginner mistake of doing
    file_config.update(vars(args)), which lets every UNSET CLI default
    clobber the config file's real values.
    """
    file_config = {}
    if args.config:
        file_config = load_config_file(args.config)
        file_version = file_config.get("version")
        if file_version is not None and file_version != VERSION:
            print(f"[warning] config file declares version {file_version}, "
                  f"but running EvoLab v{VERSION}. Fields may not all apply.")

    def resolve(cli_value, file_key, default):
        if cli_value is not None:
            return cli_value
        return file_config.get(file_key, default)

    config = {
        "pop_size": resolve(args.pop_size, "pop_size", DEFAULT_POP_SIZE),
        "generations": resolve(args.generations, "generations", DEFAULT_GENERATIONS),
        "survival_rate": resolve(args.survival_rate, "survival_rate", DEFAULT_SURVIVAL_RATE),
        "mutation_enabled": resolve(args.mutation_enabled, "mutation_enabled", DEFAULT_MUTATION_ENABLED),
        "mutation_rate": resolve(args.mutation_rate, "mutation_rate", DEFAULT_MUTATION_RATE),
        "mutation_effect_sd": resolve(args.mutation_sd, "mutation_sd", DEFAULT_MUTATION_EFFECT_SD),
        "trait_optimum": resolve(args.trait_optimum, "trait_optimum", DEFAULT_TRAIT_OPTIMUM),
        "landscape_width": resolve(args.landscape_width, "landscape_width", DEFAULT_LANDSCAPE_WIDTH),
        "founder_trait_min": resolve(args.founder_trait_min, "founder_trait_min", DEFAULT_FOUNDER_TRAIT_MIN),
        "founder_trait_max": resolve(args.founder_trait_max, "founder_trait_max", DEFAULT_FOUNDER_TRAIT_MAX),
        "seeds": resolve(args.seeds, "seeds", DEFAULT_SEEDS),
        "debug": args.debug,
        "config_file_used": args.config,
    }

    if not (0 < config["survival_rate"] <= 1):
        raise ValueError("survival_rate must be between 0 and 1.")
    config["survivor_count"] = max(1, int(config["pop_size"] * config["survival_rate"]))
    if config["survivor_count"] >= config["pop_size"]:
        raise ValueError("At least one organism must be removed each generation.")

    assert 0.0 <= config["mutation_rate"] <= 1.0, "mutation_rate must be in [0, 1]"
    assert config["mutation_effect_sd"] > 0, "mutation_effect_sd must be > 0"
    assert config["landscape_width"] > 0, "landscape_width must be > 0"
    assert 0.0 <= config["trait_optimum"] <= 1.0, "trait_optimum must be in [0, 1]"
    assert 0.0 <= config["founder_trait_min"] < config["founder_trait_max"] <= 1.0, (
        "founder_trait_min must be < founder_trait_max, both within [0, 1]"
    )

    return config


# ==========================================================================
# Fitness Landscape (new in v0.5)
# ==========================================================================

def evaluate_fitness(trait, optimum, width):
    """
    The entire v0.5 "Environment": a Gaussian fitness landscape peaking at
    1.0 when trait == optimum, falling off symmetrically and continuously
    in both directions. This is deliberately a plain function rather than
    a class -- there is exactly one implementation of "environment" in
    this version, and per DESIGN.md S8b, designing an interface around
    interchangeability before a second implementation exists to test it
    against is speculative architecture.

    This is the source of STABILIZING selection: unlike v0.1-v0.4's
    implicit "higher is always better" model, a trait can now be too
    extreme in either direction and be penalized for it.

    KNOWN LIMITATION (found during v0.5 pilot calibration): `width`
    controls fitness MAGNITUDE -- how sharply fitness falls off with
    distance from optimum -- but NOT selection outcome. For any width >
    0, an organism closer to `optimum` always has strictly higher
    fitness than one farther away; the RANKING by fitness never changes
    with width. Since select_survivors() uses rank-based truncation
    (top-K survive) rather than fitness-proportionate selection, `width`
    has been empirically confirmed to have zero effect on realized
    selection dynamics or trait trajectories -- only on the numbers
    themselves (and therefore on fitness-based event thresholds and
    logged statistics). See DESIGN.md S12.
    """
    return math.exp(-((trait - optimum) ** 2) / (2 * width ** 2))


# ==========================================================================
# Invariant Checking (extended in v0.5)
# ==========================================================================

def check_invariants(population, config, generation, seed):
    """
    Continuously verifies structural correctness so bugs are caught the
    moment they happen, not inferred later from suspicious-looking
    statistics. Fail loud, fail fast -- a silently-wrong population is
    worse than a crashed script.

    v0.5 addition: fitness must always equal evaluate_fitness(trait, ...).
    This is the single most important invariant this version introduces --
    trait is the source of truth, fitness is derived, cached state, and it
    must never be assigned directly. Catching a violation here the moment
    it happens is far cheaper than debugging suspicious statistics later.
    """
    assert len(population) == config["pop_size"], (
        f"[seed {seed}, gen {generation}] Population size drifted: "
        f"expected {config['pop_size']}, got {len(population)}"
    )

    ids = [o["id"] for o in population]
    assert len(ids) == len(set(ids)), (
        f"[seed {seed}, gen {generation}] Duplicate organism IDs detected."
    )

    for o in population:
        assert o["parent_id"] != o["id"], (
            f"[seed {seed}, gen {generation}] Organism {o['id']} is its own "
            f"parent (Bug 4 regression)."
        )

        expected_fitness = evaluate_fitness(
            o["trait"], config["trait_optimum"], config["landscape_width"]
        )
        assert math.isclose(o["fitness"], expected_fitness, rel_tol=1e-9, abs_tol=1e-12), (
            f"[seed {seed}, gen {generation}] Organism {o['id']} fitness "
            f"({o['fitness']}) does not match evaluate_fitness(trait={o['trait']}) "
            f"({expected_fitness}) -- fitness was likely mutated directly instead "
            f"of being recomputed from trait."
        )

        assert 0.0 <= o["trait"] <= 1.0, (
            f"[seed {seed}, gen {generation}] Organism {o['id']} trait "
            f"{o['trait']} outside bounds [0, 1]."
        )


# ==========================================================================
# Population Functions (unchanged from v0.3.1)
# ==========================================================================

def create_initial_population(config, rng):
    """
    Create the founding population. Each founder is its own lineage
    (lineage_id == id) and has no parent (parent_id = None).

    v0.5 change: founders are no longer given a fitness value directly.
    Each founder's TRAIT is drawn uniformly from
    [founder_trait_min, founder_trait_max] -- a deliberately narrow,
    below-optimum range, so the population starts with room to adapt
    rather than beginning close to the optimum by construction. Fitness
    is then derived from that trait via evaluate_fitness().
    """
    population = []
    for organism_id in range(config["pop_size"]):
        trait = rng.uniform(config["founder_trait_min"], config["founder_trait_max"])
        fitness = evaluate_fitness(trait, config["trait_optimum"], config["landscape_width"])
        population.append({
            "id": organism_id,
            "lineage_id": organism_id,
            "parent_id": None,
            "trait": trait,
            "fitness": fitness,
        })
    return population


def calculate_statistics(population, config):
    """
    Summarize a population's fitness distribution, trait distribution,
    AND its lineage composition for this generation. Dominance is an
    honest statistic: if the top lineage count is a tie, there IS no
    dominant lineage (None) -- we never pick an arbitrary winner.

    v0.5 change: fitness variance alone is no longer a valid convergence
    signal. Under a symmetric Gaussian landscape, two organisms
    equidistant from the optimum on opposite sides have identical fitness
    but different traits -- a population can be genuinely bimodal in
    trait space while fitness variance reads as near-zero. Three
    statistics now track different, deliberately separate questions:
        - Mean Distance To Optimum: has the population adapted?
        - Trait Variance: is the population genetically uniform?
        - Fitness Variance: are organisms similarly well-adapted?
    Mean Trait is also tracked so a low distance-to-optimum reading can
    be distinguished from a population that's merely centered on the
    optimum on average while actually split into two clusters around it.
    """
    fitness_values = [o["fitness"] for o in population]
    trait_values = [o["trait"] for o in population]
    lineage_counts = Counter(o["lineage_id"] for o in population)
    n = len(population)

    max_count = max(lineage_counts.values())
    top_lineages = [lid for lid, count in lineage_counts.items() if count == max_count]

    if len(top_lineages) == 1:
        dominant_lineage_id = top_lineages[0]
        dominant_pct = (max_count / n) * 100
    else:
        dominant_lineage_id = None
        dominant_pct = (max_count / n) * 100

    distances_to_optimum = [abs(t - config["trait_optimum"]) for t in trait_values]

    return {
        "Average Fitness": sum(fitness_values) / n,
        "Highest Fitness": max(fitness_values),
        "Lowest Fitness": min(fitness_values),
        "Fitness Range": max(fitness_values) - min(fitness_values),
        "Fitness Variance": statistics.pvariance(fitness_values),
        "Mean Trait": sum(trait_values) / n,
        "Trait Variance": statistics.pvariance(trait_values),
        "Mean Distance To Optimum": sum(distances_to_optimum) / n,
        "Population Size": n,
        "Distinct Fitness Count": len(set(fitness_values)),
        "Dominant Lineage ID": dominant_lineage_id,
        "Dominant Lineage Tied": len(top_lineages) > 1,
        "Dominant Lineage %": dominant_pct,
        "Surviving Lineages": len(lineage_counts),
    }


def select_survivors(population, config):
    """Deterministic truncation selection: keep the top survival_rate."""
    ranked = sorted(population, key=lambda o: o["fitness"], reverse=True)
    return ranked[:config["survivor_count"]]


def reproduce_population(survivors, id_counter, config, generation):
    """
    Survivors persist unchanged into the next generation (elitism).
    Remaining slots are filled with new offspring, distributed as evenly
    as possible across survivors. The remainder is distributed via
    deterministic rotation keyed on generation number (not randomized,
    to avoid adding a second stochastic variable on top of mutation).
    """
    offspring_needed = config["pop_size"] - len(survivors)

    next_population = [
        {
            "id": survivor["id"],
            "lineage_id": survivor["lineage_id"],
            "parent_id": survivor["parent_id"],
            "trait": survivor["trait"],
            "fitness": survivor["fitness"],
        }
        for survivor in survivors
    ]

    base_children = offspring_needed // len(survivors)
    remainder = offspring_needed % len(survivors)

    ordered_survivors = sorted(survivors, key=lambda o: o["id"])
    n = len(ordered_survivors)

    rotation_start = generation % n if n > 0 else 0
    bonus_indices = {(rotation_start + i) % n for i in range(remainder)}

    new_offspring_ids = []

    for index, parent in enumerate(ordered_survivors):
        children = base_children + (1 if index in bonus_indices else 0)
        for _ in range(children):
            child_id = next(id_counter)
            next_population.append({
                "id": child_id,
                "lineage_id": parent["lineage_id"],
                "parent_id": parent["id"],
                "trait": parent["trait"],
                "fitness": parent["fitness"],
            })
            new_offspring_ids.append(child_id)

    assert len(next_population) == config["pop_size"]
    return next_population, new_offspring_ids


def apply_mutation(organism, generation, seed, lineage_counter, mutation_log, config, rng):
    """
    Apply Gaussian mutation to a single offspring's TRAIT, mutating in
    place, then recompute fitness from the new trait.

    v0.5 change: mutation now perturbs organism["trait"], not
    organism["fitness"] -- trait is the inherited quantity, fitness is
    always derived. Trait direction and fitness consequence are logged
    SEPARATELY, because under a non-monotonic (Gaussian optimum)
    landscape they can disagree: a trait increase can be a fitness
    DECREASE if it overshoots the optimum. Collapsing these into one
    "Effect Type" column (as v0.2/v0.3.1 did) would hide exactly the
    stabilizing-selection behavior this version exists to demonstrate.
    """
    if rng.random() >= config["mutation_rate"]:
        return

    trait_before = organism["trait"]
    fitness_before = organism["fitness"]

    raw_trait_effect = rng.gauss(0.0, config["mutation_effect_sd"])
    raw_trait_after = trait_before + raw_trait_effect
    trait_after = min(1.0, max(0.0, raw_trait_after))
    realized_trait_change = trait_after - trait_before
    trait_clamped = raw_trait_after != trait_after

    fitness_after = evaluate_fitness(trait_after, config["trait_optimum"], config["landscape_width"])
    realized_fitness_change = fitness_after - fitness_before

    parent_lineage_id = organism["lineage_id"]
    new_lineage_id = next(lineage_counter)

    organism["trait"] = trait_after
    organism["fitness"] = fitness_after
    organism["lineage_id"] = new_lineage_id

    if realized_trait_change > 0:
        trait_direction = "Increase"
    elif realized_trait_change < 0:
        trait_direction = "Decrease"
    else:
        trait_direction = "None"

    if realized_fitness_change > 0:
        fitness_consequence = "Beneficial"
    elif realized_fitness_change < 0:
        fitness_consequence = "Harmful"
    else:
        fitness_consequence = "Neutral"

    mutation_log.append({
        "Seed": seed,
        "Generation": generation,
        "Organism ID": organism["id"],
        "Parent ID": organism["parent_id"],
        "Parent Lineage ID": parent_lineage_id,
        "New Lineage ID": new_lineage_id,
        "Trait Before": trait_before,
        "Trait After": trait_after,
        "Raw Trait Change": raw_trait_effect,
        "Realized Trait Change": realized_trait_change,
        "Trait Clamped": trait_clamped,
        "Fitness Before": fitness_before,
        "Fitness After": fitness_after,
        "Realized Fitness Change": realized_fitness_change,
        "Trait Direction": trait_direction,
        "Fitness Consequence": fitness_consequence,
    })


def mutate_new_offspring(population, new_offspring_ids, generation, seed,
                          lineage_counter, mutation_log, config, rng):
    """
    Apply mutation only to genuinely new children this generation.
    Survivors carried over by reproduce_population are left untouched.
    """
    if not config["mutation_enabled"]:
        return population

    new_id_set = set(new_offspring_ids)
    for organism in population:
        if organism["id"] in new_id_set:
            apply_mutation(organism, generation, seed, lineage_counter,
                            mutation_log, config, rng)

    return population


def summarize_generation_mutations(mutation_log, generation):
    """Aggregate mutation_log entries belonging to one generation."""
    entries = [m for m in mutation_log if m["Generation"] == generation]

    if not entries:
        return {
            "Mutations": 0,
            "Beneficial": 0,
            "Harmful": 0,
            "Neutral": 0,
            "Avg Realized Magnitude": 0.0,
            "Largest Beneficial": 0.0,
            "Largest Harmful": 0.0,
            "Clipped Count": 0,
        }

    beneficial = [e["Realized Fitness Change"] for e in entries if e["Fitness Consequence"] == "Beneficial"]
    harmful = [e["Realized Fitness Change"] for e in entries if e["Fitness Consequence"] == "Harmful"]
    neutral = [e for e in entries if e["Fitness Consequence"] == "Neutral"]
    magnitudes = [abs(e["Realized Fitness Change"]) for e in entries]
    clipped = [e for e in entries if e["Trait Clamped"]]

    return {
        "Mutations": len(entries),
        "Beneficial": len(beneficial),
        "Harmful": len(harmful),
        "Neutral": len(neutral),
        "Avg Realized Magnitude": sum(magnitudes) / len(magnitudes),
        "Largest Beneficial": max(beneficial) if beneficial else 0.0,
        "Largest Harmful": min(harmful) if harmful else 0.0,
        "Clipped Count": len(clipped),
    }


# v0.5 -- convergence thresholds. Kept as plain module constants for now
# rather than config fields: these are reporting/event-detection cutoffs,
# not model parameters that change simulation dynamics, so they don't need
# the same calibrate-via-pilot-run treatment as mutation_rate or
# landscape_width. Revisit if that distinction stops holding.
TRAIT_CONVERGENCE_THRESHOLD = 0.0005
FITNESS_CONVERGENCE_THRESHOLD = 0.0005
ADAPTIVE_CONVERGENCE_THRESHOLD = 0.02


def detect_events(generation, stats, previous_stats,
                   previous_dominant_lineage, previous_dominant_tied,
                   previous_highest, previous_min_distance):
    """
    Compare this generation's stats against the previous generation's to
    detect scientifically meaningful events. A "selective sweep" requires
    BOTH generations to have had a genuine (non-tied) dominant lineage,
    and that lineage's identity to have actually changed.

    v0.5 change: the old single "fixation" event (fitness variance == 0)
    is RETIRED. Under a symmetric Gaussian landscape, two organisms
    equidistant from the optimum on opposite sides have identical fitness
    but different traits, so fitness variance can misleadingly read as
    "converged" while the population is genuinely bimodal in trait space.
    Three separate, independently-tracked events replace it:
        - Adaptive convergence: population has closed in on the optimum
        - Trait convergence: population has become genetically uniform
        - Fitness convergence: population is similarly well-adapted
    These are not guaranteed to co-occur, and that's the point -- see
    DESIGN.md S12.
    """
    events = []

    prev_distance = previous_stats["Mean Distance To Optimum"] if previous_stats else None
    prev_trait_var = previous_stats["Trait Variance"] if previous_stats else None
    prev_fitness_var = previous_stats["Fitness Variance"] if previous_stats else None

    if (stats["Mean Distance To Optimum"] < ADAPTIVE_CONVERGENCE_THRESHOLD
            and (prev_distance is None or prev_distance >= ADAPTIVE_CONVERGENCE_THRESHOLD)):
        events.append("Adaptive convergence: population reached the environmental optimum.")

    if (stats["Trait Variance"] < TRAIT_CONVERGENCE_THRESHOLD
            and (prev_trait_var is None or prev_trait_var >= TRAIT_CONVERGENCE_THRESHOLD)):
        events.append("Trait convergence: population became genetically uniform.")

    if (stats["Fitness Variance"] < FITNESS_CONVERGENCE_THRESHOLD
            and (prev_fitness_var is None or prev_fitness_var >= FITNESS_CONVERGENCE_THRESHOLD)):
        events.append("Fitness convergence: population became similarly well-adapted.")

    current_dominant = stats["Dominant Lineage ID"]
    current_tied = stats["Dominant Lineage Tied"]

    had_real_previous_dominant = (previous_dominant_lineage is not None) and not previous_dominant_tied
    has_real_current_dominant = (current_dominant is not None) and not current_tied

    if had_real_previous_dominant and has_real_current_dominant and current_dominant != previous_dominant_lineage:
        events.append(
            f"Selective sweep: dominant lineage replaced "
            f"(lineage {previous_dominant_lineage} -> lineage {current_dominant})."
        )

    if previous_highest is not None and stats["Highest Fitness"] > previous_highest:
        events.append(
            f"New fitness record: {previous_highest:.4f} -> {stats['Highest Fitness']:.4f}."
        )

    if previous_min_distance is not None and stats["Mean Distance To Optimum"] < previous_min_distance:
        events.append(
            f"Closest approach to optimum: {previous_min_distance:.4f} -> "
            f"{stats['Mean Distance To Optimum']:.4f}."
        )

    return events


# ==========================================================================
# Single-Seed Simulation (extended in v0.5)
# ==========================================================================

def run_single_simulation(seed, config):
    """
    Run the full generations-length simulation for one seed. Uses an
    explicit random.Random(seed) instance (not the global random module)
    so reproducibility never depends on call-order-sensitive global state.
    """
    rng = random.Random(seed)

    id_counter = itertools.count(config["pop_size"])
    lineage_counter = itertools.count(LINEAGE_ID_OFFSET)

    mutation_log = []
    event_log = []
    generation_records = []

    population = create_initial_population(config, rng)
    check_invariants(population, config, 0, seed)

    previous_stats = None
    previous_dominant_lineage = None
    previous_dominant_tied = False
    previous_highest = None
    previous_min_distance = None

    for generation in range(config["generations"] + 1):

        stats = calculate_statistics(population, config)
        mutation_summary = summarize_generation_mutations(mutation_log, generation)

        events = detect_events(
            generation, stats, previous_stats,
            previous_dominant_lineage, previous_dominant_tied,
            previous_highest, previous_min_distance,
        )
        for event_text in events:
            event_log.append({"Seed": seed, "Generation": generation, "Event": event_text})
            print(f"[seed {seed}] Generation {generation:2d} | {event_text}")

        record = {"Seed": seed, "Generation": generation, **stats, **mutation_summary}
        generation_records.append(record)

        if config["debug"]:
            dom_str = "TIE" if stats["Dominant Lineage Tied"] else str(stats["Dominant Lineage ID"])
            print(
                f"  Generation {generation:2d} | "
                f"Mean Trait: {stats['Mean Trait']:.4f} | "
                f"Dist To Optimum: {stats['Mean Distance To Optimum']:.4f} | "
                f"Trait Var: {stats['Trait Variance']:.6f} | "
                f"Avg Fitness: {stats['Average Fitness']:.4f} | "
                f"Lineages: {stats['Surviving Lineages']} | "
                f"Dominant: {dom_str} ({stats['Dominant Lineage %']:.1f}%)"
            )

        previous_stats = stats
        previous_dominant_lineage = stats["Dominant Lineage ID"]
        previous_dominant_tied = stats["Dominant Lineage Tied"]
        previous_highest = stats["Highest Fitness"]
        previous_min_distance = (
            stats["Mean Distance To Optimum"] if previous_min_distance is None
            else min(previous_min_distance, stats["Mean Distance To Optimum"])
        )

        if generation == config["generations"]:
            break

        survivors = select_survivors(population, config)
        population, new_offspring_ids = reproduce_population(
            survivors, id_counter, config, generation + 1
        )
        population = mutate_new_offspring(
            population, new_offspring_ids, generation + 1, seed,
            lineage_counter, mutation_log, config, rng,
        )

        check_invariants(population, config, generation + 1, seed)

    return generation_records, mutation_log, event_log


# ==========================================================================
# Export Functions
# ==========================================================================

def fieldnames_from_records(records, required_first=("Seed", "Generation")):
    """
    Derive CSV fieldnames from the actual first record's keys (preserving
    a stable, readable ordering for the "identity" columns), instead of
    hand-duplicating a fieldname list that silently KeyErrors if a field
    is added to the data but not the list.
    """
    if not records:
        return list(required_first)
    keys = list(records[0].keys())
    ordered = [k for k in required_first if k in keys]
    ordered += [k for k in keys if k not in required_first]
    return ordered


def export_csv(records, filepath, fieldnames=None):
    if fieldnames is None:
        fieldnames = fieldnames_from_records(records)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in records:
            writer.writerow(row)
    return filepath


def get_git_commit_hash():
    """Metadata should be traceable to exact code state."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=BASE_DIR, capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except (subprocess.SubprocessError, FileNotFoundError):
        pass
    return None


def export_experiment_metadata(config, elapsed_seconds):
    """
    Records the config that produced this run's data, so results are
    interpretable later without digging through git history or shell
    history. v0.4 change: now also records config_file_used, so it's
    visible at a glance whether a run came from a named config file or
    from raw CLI flags.
    """
    metadata = {
        "simulation_name": SIMULATION_NAME,
        "version": VERSION,
        "scientific_question": SCIENTIFIC_QUESTION,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": get_git_commit_hash(),
        "runtime_seconds": round(elapsed_seconds, 4),
        "config_file_used": config["config_file_used"],
        "population_size": config["pop_size"],
        "generations": config["generations"],
        "seeds": config["seeds"],
        "survival_rate": config["survival_rate"],
        "mutation_enabled": config["mutation_enabled"],
        "mutation_model": "gaussian",
        "mutation_rate": config["mutation_rate"],
        "mutation_effect_sd": config["mutation_effect_sd"],
        "mutation_parameters_calibrated": False,
        "trait_optimum": config["trait_optimum"],
        "landscape_width": config["landscape_width"],
        "founder_trait_min": config["founder_trait_min"],
        "founder_trait_max": config["founder_trait_max"],
        "environment_parameters_calibrated": False,
    }
    filepath = LOGS_DIR / f"experiment_metadata_v{VERSION}.json"
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, "w") as f:
        json.dump(metadata, f, indent=2)
    return filepath


def build_ensemble_summary_row(seed, generation_records, event_log):
    """
    v0.5 change: "Generations At Fixation" (fitness-variance-based) is
    retired -- see detect_events(). Replaced with generation counts for
    each of the three independent convergence signals, plus the final
    mean distance to optimum as the headline adaptation metric.
    """
    final = generation_records[-1]
    total_mutations = sum(r["Mutations"] for r in generation_records)
    total_beneficial = sum(r["Beneficial"] for r in generation_records)
    total_harmful = sum(r["Harmful"] for r in generation_records)
    adaptive_convergence_generations = sum(
        1 for r in generation_records if r["Mean Distance To Optimum"] < ADAPTIVE_CONVERGENCE_THRESHOLD
    )
    trait_convergence_generations = sum(
        1 for r in generation_records if r["Trait Variance"] < TRAIT_CONVERGENCE_THRESHOLD
    )
    sweeps_this_seed = sum(
        1 for e in event_log if e["Seed"] == seed and "Selective sweep" in e["Event"]
    )
    return {
        "Seed": seed,
        "Final Average Fitness": final["Average Fitness"],
        "Final Mean Trait": final["Mean Trait"],
        "Final Mean Distance To Optimum": final["Mean Distance To Optimum"],
        "Final Trait Variance": final["Trait Variance"],
        "Final Fitness Variance": final["Fitness Variance"],
        "Surviving Lineages (final)": final["Surviving Lineages"],
        "Total Mutations": total_mutations,
        "Total Beneficial": total_beneficial,
        "Total Harmful": total_harmful,
        "Generations At Adaptive Convergence": adaptive_convergence_generations,
        "Generations At Trait Convergence": trait_convergence_generations,
        "Selective Sweeps": sweeps_this_seed,
    }


# ==========================================================================
# Ensemble Driver
# ==========================================================================

def run_ensemble(config):
    start_time = time.monotonic()

    print("=" * 70)
    print(f"{SIMULATION_NAME}")
    print(f"EvoLab Version : {VERSION}")
    print(f"Config file    : {config['config_file_used'] or '(none -- CLI/defaults only)'}")
    print(f"Population     : {config['pop_size']}")
    print(f"Generations    : {config['generations']}")
    print(f"Seeds          : {config['seeds']}")
    print(f"Mutation       : enabled={config['mutation_enabled']}, "
          f"rate={config['mutation_rate']}, sd={config['mutation_effect_sd']} "
          f"(placeholder, uncalibrated)")
    print(f"Environment    : optimum={config['trait_optimum']}, "
          f"width={config['landscape_width']} (placeholder, uncalibrated)")
    print(f"Founders       : trait ~ Uniform({config['founder_trait_min']}, "
          f"{config['founder_trait_max']})")
    print("=" * 70)
    print()

    all_generation_records = []
    all_mutation_log = []
    all_event_log = []
    ensemble_summary = []

    for seed in config["seeds"]:
        generation_records, mutation_log, event_log = run_single_simulation(seed, config)

        all_generation_records.extend(generation_records)
        all_mutation_log.extend(mutation_log)
        all_event_log.extend(event_log)

        summary_row = build_ensemble_summary_row(seed, generation_records, event_log)
        ensemble_summary.append(summary_row)

        print(
            f"  -> Seed {seed} done. Final Dist To Optimum: "
            f"{summary_row['Final Mean Distance To Optimum']:.4f} | "
            f"Final Avg Fitness: {summary_row['Final Average Fitness']:.4f} | "
            f"Total mutations: {summary_row['Total Mutations']} "
            f"({summary_row['Total Beneficial']} beneficial, "
            f"{summary_row['Total Harmful']} harmful) | "
            f"Sweeps: {summary_row['Selective Sweeps']}"
        )
        print()

    elapsed = time.monotonic() - start_time
    metadata_path = export_experiment_metadata(config, elapsed)

    generation_csv = export_csv(
        all_generation_records, RESULTS_DIR / f"generation_stats_v{VERSION}.csv"
    )
    mutation_csv = export_csv(
        all_mutation_log, LOGS_DIR / f"mutation_log_v{VERSION}.csv"
    )
    event_csv = export_csv(
        all_event_log, LOGS_DIR / f"event_log_v{VERSION}.csv"
    )
    ensemble_csv = export_csv(
        ensemble_summary, RESULTS_DIR / f"ensemble_summary_v{VERSION}.csv"
    )

    print("=" * 70)
    print("Ensemble Complete")
    print("=" * 70)
    print(f"Runtime:          {elapsed:.3f}s")
    print(f"Metadata:         {metadata_path}")
    print(f"Generation stats: {generation_csv}")
    print(f"Mutation log:     {mutation_csv}")
    print(f"Event log:        {event_csv}")
    print(f"Ensemble summary: {ensemble_csv}")

    total_mutations_all = sum(r["Total Mutations"] for r in ensemble_summary)
    total_beneficial_all = sum(r["Total Beneficial"] for r in ensemble_summary)
    total_harmful_all = sum(r["Total Harmful"] for r in ensemble_summary)
    avg_adaptive_convergence_gens = (
        sum(r["Generations At Adaptive Convergence"] for r in ensemble_summary) / len(ensemble_summary)
    )
    final_distances = [r["Final Mean Distance To Optimum"] for r in ensemble_summary]

    sweep_counts = [r["Selective Sweeps"] for r in ensemble_summary]

    print()
    print("Ensemble Summary (across all seeds)")
    print("-" * 70)
    print(f"Total mutations observed        : {total_mutations_all} "
          f"({total_beneficial_all} beneficial, {total_harmful_all} harmful)")
    print(f"Final mean distance to optimum   : "
          f"mean={statistics.mean(final_distances):.4f}, "
          f"min={min(final_distances):.4f}, max={max(final_distances):.4f}")
    print(f"Avg generations at adaptive conv.: "
          f"{avg_adaptive_convergence_gens:.1f} / {config['generations'] + 1}")
    print(f"Selective sweeps per seed        : "
          f"mean={statistics.mean(sweep_counts):.2f}, "
          f"median={statistics.median(sweep_counts):.1f}, "
          f"min={min(sweep_counts)}, max={max(sweep_counts)}")
    print()
    print("No fixed interpretation threshold is applied here -- interpret "
          "the distribution above directly.")

    return {
        "metadata_path": metadata_path,
        "generation_csv": generation_csv,
        "mutation_csv": mutation_csv,
        "event_csv": event_csv,
        "ensemble_csv": ensemble_csv,
    }


def main():
    args = parse_args()
    config = build_config(args)
    run_ensemble(config)


if __name__ == "__main__":
    main()