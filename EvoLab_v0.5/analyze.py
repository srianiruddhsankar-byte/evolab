"""
================================================================================
EvoLab v0.5.0 -- analyze.py
================================================================================

Responsibilities (unchanged from v0.3.0):
    - Read the CSVs main.py produces
    - Produce plots
    - Print summary statistics

Changes from v0.4.0:
    - New headline plot: mean distance to optimum by seed. This replaces
      mean fitness as the primary adaptation chart, because fitness now
      saturates near 1.0 once the population is well-adapted and stops
      being visually informative -- distance to optimum keeps showing
      the shape of the approach even after fitness has flattened out.
    - Variance plot now shows TRAIT variance, not fitness variance.
      Under a symmetric Gaussian landscape, two organisms equidistant
      from the optimum on opposite sides have identical fitness but
      different traits, so fitness variance can misleadingly read as
      "converged" while the population is still genetically diverse (or
      even bimodal). Trait variance is the honest diversity signal now;
      fitness variance is kept as a secondary statistic in the summary.
    - "Fixation" terminology removed throughout, replaced by the three
      independent v0.5 convergence events (adaptive / trait / fitness
      convergence) -- see DESIGN.md S12 and main.py's detect_events().
    - Mutation effect distribution plot now reads "Realized Trait
      Change" instead of "Realized Fitness Change", since the inherited,
      mutated quantity is now the trait, not fitness.

Usage:
    python3 analyze.py
"""

import csv
import json
import statistics
from pathlib import Path

import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).parent
RESULTS_DIR = BASE_DIR / "results"
LOGS_DIR = BASE_DIR / "logs"
VERSION = "0.5.0"


def load_csv(filepath):
    with open(filepath, newline="") as f:
        return list(csv.DictReader(f))


def as_float(row, key):
    return float(row[key])


def as_int(row, key):
    return int(row[key])


def rows_for_seed(records, seed):
    rows = [r for r in records if as_int(r, "Seed") == seed]
    rows.sort(key=lambda r: as_int(r, "Generation"))
    return rows


def plot_distance_to_optimum_by_seed(generation_records, output_path):
    """
    New in v0.5. This is the headline adaptation chart: how far the
    population's mean trait is from the environmental optimum over time.
    Fitness itself saturates near 1.0 once the population is
    well-adapted and becomes visually flat -- distance to optimum keeps
    showing the shape of the approach (and any overshoot/oscillation)
    even after fitness has stopped changing much.
    """
    seeds = sorted(set(as_int(r, "Seed") for r in generation_records))

    fig, ax = plt.subplots(figsize=(10, 6))
    for seed in seeds:
        rows = rows_for_seed(generation_records, seed)
        generations = [as_int(r, "Generation") for r in rows]
        distances = [as_float(r, "Mean Distance To Optimum") for r in rows]
        ax.plot(generations, distances, label=f"seed {seed}", alpha=0.7)

    ax.set_xlabel("Generation")
    ax.set_ylabel("Mean Distance To Optimum")
    ax.set_title(f"Adaptation Toward Environmental Optimum, All Seeds (EvoLab v{VERSION})")
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_trait_variance_by_seed(generation_records, event_log, output_path):
    """
    v0.5 change: this now plots TRAIT variance, not fitness variance.
    Under a symmetric Gaussian landscape, two organisms equidistant from
    the optimum on opposite sides have identical fitness but different
    traits -- fitness variance can misleadingly read as "converged"
    while the population is genuinely diverse or bimodal in trait space.
    Trait variance is the honest genetic-diversity signal. Fitness
    variance is still recorded in the CSV as a secondary statistic; see
    print_summary() for it.
    """
    seeds = sorted(set(as_int(r, "Seed") for r in generation_records))

    fig, ax = plt.subplots(figsize=(10, 6))
    for seed in seeds:
        rows = rows_for_seed(generation_records, seed)
        generations = [as_int(r, "Generation") for r in rows]
        variances = [as_float(r, "Trait Variance") for r in rows]
        line, = ax.plot(generations, variances, label=f"seed {seed}", alpha=0.7)

        seed_events = [e for e in event_log if as_int(e, "Seed") == seed]
        sweep_gens = [as_int(e, "Generation") for e in seed_events if "Selective sweep" in e["Event"]]
        for g in sweep_gens:
            ax.axvline(g, color=line.get_color(), linestyle=":", alpha=0.4, linewidth=1)

    ax.set_xlabel("Generation")
    ax.set_ylabel("Trait Variance")
    ax.set_title(f"Trait (Genetic) Diversity Over Time, All Seeds (EvoLab v{VERSION})\n"
                 f"Dotted lines = detected selective sweeps")
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_mean_fitness_by_seed(generation_records, output_path):
    """
    Mean fitness over time. Note: under v0.5's Gaussian landscape this
    curve saturates near 1.0 as the population adapts and becomes less
    informative late in a run -- see plot_distance_to_optimum_by_seed()
    for the metric that keeps showing structure after fitness flattens.
    """
    seeds = sorted(set(as_int(r, "Seed") for r in generation_records))

    fig, ax = plt.subplots(figsize=(10, 6))
    for seed in seeds:
        rows = rows_for_seed(generation_records, seed)
        generations = [as_int(r, "Generation") for r in rows]
        means = [as_float(r, "Average Fitness") for r in rows]
        ax.plot(generations, means, label=f"seed {seed}", alpha=0.7)

    ax.set_xlabel("Generation")
    ax.set_ylabel("Average Fitness")
    ax.set_title(f"Mean Fitness Over Time, All Seeds (EvoLab v{VERSION})")
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_dominant_lineage_pct(generation_records, output_path):
    """
    Improvement: previously computed, never plotted. Shows how
    concentrated the population is in its largest lineage over time.
    Ties (no single dominant lineage) still have a meaningful "largest
    group size" percentage even though no ID is dominant -- see
    calculate_statistics() in main.py.
    """
    seeds = sorted(set(as_int(r, "Seed") for r in generation_records))

    fig, ax = plt.subplots(figsize=(10, 6))
    for seed in seeds:
        rows = rows_for_seed(generation_records, seed)
        generations = [as_int(r, "Generation") for r in rows]
        pct = [as_float(r, "Dominant Lineage %") for r in rows]
        ax.plot(generations, pct, label=f"seed {seed}", alpha=0.7)

    ax.set_xlabel("Generation")
    ax.set_ylabel("Largest Lineage Share (%)")
    ax.set_title(f"Largest Lineage Share Over Time, All Seeds (EvoLab v{VERSION})\n"
                 f"(May be a tie between multiple lineages -- see event log for confirmed sweeps)")
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_surviving_lineages(generation_records, output_path):
    """Improvement: lineage-count diversity over time, previously unplotted."""
    seeds = sorted(set(as_int(r, "Seed") for r in generation_records))

    fig, ax = plt.subplots(figsize=(10, 6))
    for seed in seeds:
        rows = rows_for_seed(generation_records, seed)
        generations = [as_int(r, "Generation") for r in rows]
        counts = [as_int(r, "Surviving Lineages") for r in rows]
        ax.plot(generations, counts, label=f"seed {seed}", alpha=0.7)

    ax.set_xlabel("Generation")
    ax.set_ylabel("Number of Surviving Lineages")
    ax.set_title(f"Lineage Diversity Over Time, All Seeds (EvoLab v{VERSION})")
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_mutation_effect_distribution(mutation_log, output_path):
    """
    Histogram of REALIZED trait change (v0.5: trait is the mutated
    quantity now, not fitness -- see main.py's apply_mutation()). Should
    look roughly like the zero-mean Gaussian it was drawn from, with
    possible skew near the boundary from [0, 1] clamping.
    """
    if not mutation_log:
        return

    effects = [as_float(m, "Realized Trait Change") for m in mutation_log]

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(effects, bins=30, edgecolor="black", alpha=0.8)
    ax.axvline(0, color="red", linestyle="--", linewidth=1)
    ax.set_xlabel("Realized Trait Change")
    ax.set_ylabel("Count")
    ax.set_title(f"Distribution of Realized Mutation Trait Effects, All Seeds (EvoLab v{VERSION})")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def print_summary(generation_records, mutation_log, event_log, ensemble_summary, trait_optimum):
    seeds = sorted(set(as_int(r, "Seed") for r in generation_records))

    print("=" * 70)
    print(f"EvoLab v{VERSION} -- Analysis Summary")
    print("=" * 70)
    print(f"Seeds analyzed: {len(seeds)}")
    print(f"Total mutation events: {len(mutation_log)}")

    if mutation_log:
        beneficial = sum(1 for m in mutation_log if m["Fitness Consequence"] == "Beneficial")
        harmful = sum(1 for m in mutation_log if m["Fitness Consequence"] == "Harmful")
        clamped = sum(1 for m in mutation_log if m["Trait Clamped"] == "True")
        print(f"  Fitness Beneficial: {beneficial}  Harmful: {harmful}  Trait Clamped: {clamped}")

        # v0.5 bugfix (found during release-readiness testing): a naive
        # "trait direction disagrees with fitness consequence" check
        # conflates two different phenomena. Decrease+Beneficial, for
        # example, is produced by (a) genuine overshoot recovery -- the
        # organism was on the far side of the optimum and this mutation
        # crossed back over it -- but ALSO by (b) an organism already
        # sitting past the optimum simply continuing to descend toward
        # it, which is ordinary behavior, not overshoot at all. The
        # correct test is whether trait_before and trait_after are on
        # OPPOSITE sides of trait_optimum: did this single mutation
        # cross the peak.
        crossings = sum(
            1 for m in mutation_log
            if (as_float(m, "Trait Before") - trait_optimum) * (as_float(m, "Trait After") - trait_optimum) < 0
        )
        print(f"  Mutations that crossed the optimum (genuine overshoot): {crossings}")

    sweep_events = [e for e in event_log if "Selective sweep" in e["Event"]]
    adaptive_convergence_events = [e for e in event_log if "Adaptive convergence" in e["Event"]]
    trait_convergence_events = [e for e in event_log if "Trait convergence" in e["Event"]]
    print(f"Total selective sweeps detected:      {len(sweep_events)}")
    print(f"Total adaptive convergence events:    {len(adaptive_convergence_events)}")
    print(f"Total trait convergence events:       {len(trait_convergence_events)}")

    sweeps_per_seed = [
        sum(1 for e in sweep_events if as_int(e, "Seed") == s) for s in seeds
    ]
    print()
    print("Selective sweeps per seed (distribution reported, "
          "no arbitrary interpretation threshold applied):")
    print(f"  mean={statistics.mean(sweeps_per_seed):.2f}  "
          f"median={statistics.median(sweeps_per_seed):.1f}  "
          f"min={min(sweeps_per_seed)}  max={max(sweeps_per_seed)}")

    final_distances = [as_float(r, "Final Mean Distance To Optimum") for r in ensemble_summary]
    final_fitness_values = [as_float(r, "Final Average Fitness") for r in ensemble_summary]
    print()
    print(f"Final mean distance to optimum across seeds: "
          f"min={min(final_distances):.4f}, "
          f"max={max(final_distances):.4f}, "
          f"mean={statistics.mean(final_distances):.4f}, "
          f"stdev={statistics.stdev(final_distances) if len(final_distances) > 1 else 0.0:.4f}")
    print(f"Final average fitness across seeds:          "
          f"min={min(final_fitness_values):.4f}, "
          f"max={max(final_fitness_values):.4f}, "
          f"mean={statistics.mean(final_fitness_values):.4f}, "
          f"stdev={statistics.stdev(final_fitness_values) if len(final_fitness_values) > 1 else 0.0:.4f}")


def main():
    generation_records = load_csv(RESULTS_DIR / f"generation_stats_v{VERSION}.csv")
    ensemble_summary = load_csv(RESULTS_DIR / f"ensemble_summary_v{VERSION}.csv")
    mutation_log = load_csv(LOGS_DIR / f"mutation_log_v{VERSION}.csv")
    event_log = load_csv(LOGS_DIR / f"event_log_v{VERSION}.csv")

    with open(LOGS_DIR / f"experiment_metadata_v{VERSION}.json") as f:
        metadata = json.load(f)
    trait_optimum = metadata["trait_optimum"]

    print_summary(generation_records, mutation_log, event_log, ensemble_summary, trait_optimum)

    figures_dir = RESULTS_DIR / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    plot_distance_to_optimum_by_seed(generation_records,
                                      figures_dir / f"distance_to_optimum_by_seed_v{VERSION}.png")
    plot_trait_variance_by_seed(generation_records, event_log,
                                 figures_dir / f"trait_variance_by_seed_v{VERSION}.png")
    plot_mean_fitness_by_seed(generation_records,
                               figures_dir / f"mean_fitness_by_seed_v{VERSION}.png")
    plot_dominant_lineage_pct(generation_records,
                               figures_dir / f"dominant_lineage_pct_v{VERSION}.png")
    plot_surviving_lineages(generation_records,
                             figures_dir / f"surviving_lineages_v{VERSION}.png")
    plot_mutation_effect_distribution(mutation_log,
                                       figures_dir / f"mutation_effect_distribution_v{VERSION}.png")

    print()
    print(f"Figures saved to: {figures_dir}")


if __name__ == "__main__":
    main()