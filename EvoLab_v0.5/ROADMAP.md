# Roadmap

## Version pipeline

```
v0.1  Natural selection                          (done)
v0.2  Mutation                                   (done)
v0.3  Scientific instrumentation                 (done)
v0.3.1  Bugfix & hygiene                         (done)
v0.4  Configuration & reproducibility             (done)
v0.5  Trait -> Environment -> Fitness             (next)
v0.6+ Multiple traits, changing environments,     (not yet scoped)
      spatial structure, ecology
```

v0.5 is the next real scientific milestone: fitness stops being a stored
scalar and becomes a computed function of an organism's trait and an
environmental optimum. See DESIGN.md for why this was deliberately kept
out of v0.4.

## Deferred infrastructure

These were part of the original 20-item improvement list. Each is parked
here with a reason, not forgotten. Revisit an item only when a real
scientific question, observed engineering pain, or a genuine dependency
justifies it — not because "professional software" tends to have it.

| Item | Why it's deferred |
|---|---|
| Statistics (entropy, diversity indices, confidence intervals, etc.) | No current question needs them. Add a metric when a question demands it. |
| Visualization (publication-quality plots) | Audience is currently just one person. |
| Performance profiling | No evidence of a speed problem at current population/generation scale. |
| Full code-quality audit | Ongoing hygiene as files are touched, not a standalone milestone. |
| GUI | No users beyond the author; no presentation layer to separate from yet. |
| "Follow standards" (general) | Too vague to scope directly; satisfied indirectly by the other disciplined items. |
| Scalability (100k+ organisms) | No evidence current scale is a bottleneck. |
| Extensibility redesign | v0.5's actual trait/environment work is the evidence-gathering step for this — don't redesign blind. |
| Full scientific validation suite | DESIGN.md's Known Limitations section already covers this at the level currently needed. |
| UI/UX polish | No external users. |
| Full folder reorganization (biology/, statistics/, io/, etc.) | No evidence that a single main.py has caused real editing pain. |
| Portability (multi-OS testing) | Never run outside one machine; revisit if that changes. |
| Full automation pipeline (one command runs everything) | Not enough manual steps yet to justify automating. |
| Auto-generated experiment reports | Hand-written experiments/*.md has worked fine so far. |
| Security hardening | Not applicable at solo, local-file scale. |
| Robustness / graceful failure handling | Add specific handling when a specific crash actually happens, not preemptively. |
| Interoperability (VCF/FASTA/Newick export) | No external tool to interoperate with yet. |
| ASSUMPTIONS.md / CONTRIBUTING.md / STYLE_GUIDE.md / TESTING.md | No contributors yet; assumptions already live in DESIGN.md. |

## Already done (not deferred)

- Run metadata (git commit, timestamp, runtime, config used) — v0.3.1 / v0.4
- `compare_versions.py` — real computed version comparison
- Basic descriptive statistics (mean, variance, range, lineage counts)
- Basic plots (variance, mean fitness, lineage share, mutation effects)