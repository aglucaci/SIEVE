<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/sieve-logo-dark.svg">
    <img src="assets/sieve-logo.svg" alt="Sieve, Bayesian inference of viral host sharing" width="560">
  </picture>
</p>

**Evolutionary and Ecological Networks of Viral Host Sharing**

A Nextflow DSL2 pipeline that downloads public virome datasets, harmonizes
their metadata, runs Bayesian ecological and evolutionary analyses, and
generates manuscript figures, tables and legends from validated analysis
outputs. Every source file is recorded with its URL, retrieval date and
checksum before anything is interpreted.

The name is the method: apparent viral sharing is passed through successive
meshes (sequencing effort, host composition, site, habitat, host phylogeny)
and what the pipeline reports is what is left on the other side.

---

## The question

Across sequencing libraries, does the probability of detecting a given
viral RNA lineage differ between human-settlement and wild habitats, once the
comparison is standardized to the same host species, tissues, sequencing
effort and sampling design, and which host species are expected to co-detect
the same lineages under that common design?

### What that question is, and is not

It is a question about **detection probability in a sequencing library**, not
about infection prevalence in an animal. The unit is a library × lineage cell:
*was this lineage found in this library, given that this library was screened
for it at adequate depth?* Prevalence in a host population is a different
quantity, and a virome deposit generally cannot support it, pooled libraries
are not independently sampled animals, and the number of animals behind a
detection is often unrecorded.

Each clause in the question is there because the literature it speaks to
makes it necessary:

- **"between human-settlement and wild habitats"**: the expectation under
  test. Zoonotic host diversity is higher in human-dominated ecosystems
  ([Gibb et al., *Nature* 2020](https://doi.org/10.1038/s41586-020-2562-8)),
  and the mammalian traits predicting spillover are themselves associated
  with synanthropy ([Olival et al., *Nature*
  2017](https://doi.org/10.1038/nature22975)). Virome surveys of game animals
  and of urban rodents are routinely read against that expectation
  ([He et al., *Cell* 2022](https://doi.org/10.1016/j.cell.2022.02.014);
  [Xiang et al., *Commun Biol*
  2026](https://doi.org/10.1038/s42003-026-10711-0)). Sieve asks whether the
  deposits can actually carry that reading.

- **"standardized to the same host species, tissues, sequencing effort and
  sampling design"**: without this the contrast is not interpretable. A
  habitat difference in raw detection rate is equally consistent with a
  difference in which species were caught, which tissues were sequenced, or
  how deeply. The standardization is g-computation over a common covariate
  distribution ([Robins, *Math Model*
  1986](https://doi.org/10.1016/0270-0255(86)90088-6); [Hernán & Robins,
  *Causal Inference: What If*,
  2020](https://miguelhernan.org/whatifbook)), which is why the estimand is
  an average difference at a *new* site and batch rather than a raw
  group contrast. It remains an observational association, not a causal
  effect of urbanization.

- **"the probability of detecting"**: this presupposes a denominator. A
  detection matrix holding only positives cannot support a probability,
  because every unobserved cell is consistent both with a true negative and
  with a cell that was never screened. This is the decisive practical
  constraint on reuse, and it is a property of how a dataset was deposited,
  fixed at deposition and unrecoverable afterwards. Unbiased metagenomic
  sequencing has made these surveys routine ([Zhang et al., *Cell*
  2018](https://doi.org/10.1016/j.cell.2018.02.043)), but routine sequencing
  does not produce a recoverable denominator.

- **"which host species are expected to co-detect the same lineages"**, the
  second half is a prediction under the fitted model, not an observed
  network. Atlases such as [VIRION](https://doi.org/10.1128/mbio.02985-21)
  record host–virus pairs that *have been observed*; the quantity here is
  expected co-detection under a common sampling design, which is what makes
  observed and unobserved pairs comparable.

The design that makes this answerable is visible in environmental
metatranscriptomics, where the exposure contrast is a sampling variable from
the outset and every sequenced unit carries the setting it came from
([Gao et al., *Nat Commun*
2026](https://doi.org/10.1038/s41467-026-73605-z)). Animal-host surveys are
where the gradient matters most for spillover ([Plowright et al., *Nat Rev
Microbiol* 2017](https://doi.org/10.1038/nrmicro.2017.45)), and they are
where that property is most often missing.

## What Sieve does not claim

These limits are enforced in code, not only in prose. They appear in the QC
report, in every figure legend, and in the model metadata.

- **Detections are library-level viral RNA detections.** They are not
  confirmed infections of individual animals. A pooled library is not one
  independently sampled animal per constituent species, and mixed-species
  pools are excluded from the single-host model rather than split.
- **Absence is not evidence of absence.** A library × lineage cell counts as a
  negative only when that library was screened against the common reference
  panel at adequate sequencing depth. Everything else stays `unassessable`
  and carries no response. Positives from unscreened libraries are recorded
  but kept out of the likelihood, because counting them while discarding the
  same library's zeros would bias detection upward exactly where effort was
  lowest.
- **The habitat contrast is an observational association**, standardized to a
  common sampling distribution. It is not a causal effect of urbanization.
- **Connectivity is expected co-detection** under the fitted model, not
  inferred host-to-host transmission.
- **Synthetic results are never presented as empirical ones.** They are
  watermarked across every panel and labelled in every table and legend.

## Related tools, and why this is separate

Before writing anything, the question was whether an existing tool already
answered it. Four cover neighbouring ground, and none covers this one:

- **[VIRION](https://doi.org/10.1128/mbio.02985-21)** (Carlson et al., *mBio*
  2022) is the reference atlas of vertebrate–virus associations. It records
  which host–virus pairs have been *observed*. It does not record which pairs
  were *looked for and not found*, nor at what sequencing effort, which is
  precisely the distinction this analysis turns on.
- **[unmarked](https://doi.org/10.18637/jss.v043.i10)** (Fiske & Chandler,
  *J Stat Softw* 2011) and
  **[spOccupancy](https://doi.org/10.1111/2041-210x.13897)** (Doser et al.,
  *Methods Ecol Evol* 2022) fit exactly the right class of model:
  detection-conditional occupancy with imperfect detection. They expect
  repeat-visit survey designs with a defined sampling frame. Public virome
  deposits are not surveys: effort is a sequencing depth, not a visit count,
  and the frame is whatever the depositors happened to collect.
- **[geNomad](https://doi.org/10.1038/s41587-023-01953-y)** (Camargo et al.,
  *Nat Biotechnol* 2023) and platforms such as CZ ID identify viral sequence
  in reads. They produce the detections this pipeline consumes. They are
  upstream of the question here, not an answer to it.

The gap is the join between them: a three-state detection matrix, detected,
screened-and-absent, never-assessed, carried through an effort-standardized
hierarchical model without ever imputing an unscreened cell as a zero. No tool
found does that, and bolting it onto any of the four would mean changing the
assumption each of them is built on. That is the test from
[Tip 2 of the PLOS trustworthy-tools guidance](https://doi.org/10.1371/journal.pcbi.1015015):
contribute before you create, unless the capability needs different
scientific assumptions. It does.

This search was run again before release. Repeat it before relying on the
answer; the landscape moves.

## Design principle

Data sources and sample harmonization are validated *before* any Bayesian
model runs. An incorrect relationship between an SRA run, a sequencing
library, a host species and a viral lineage would invalidate every downstream
estimate, so the pipeline refuses to proceed past that point on trust.

```
discovery → download → harmonize → QC gates ─┬─ pass → inference → manuscript
                                             └─ fail → descriptive only + report
```

---

## Quick start

```bash
git clone https://github.com/aglucaci/SIEVE.git
cd Sieve
```

Then build the environment and install the package into it:

```bash
conda env create -f environment.yml
```

```bash
conda activate sieve
```

```bash
pip install -e .
```

**The third step is not optional.** The first two install dependencies; it is
`pip install -e .` that builds the `sieve` command from `pyproject.toml` and
puts it on your `PATH`. Without it there is no `sieve` command, only
`PYTHONPATH=scripts python -m sieve.cli`.

`-e` installs in editable mode, so the command always runs the code in your
checkout, edit a module and the next `sieve` invocation uses it, with no
reinstall. Drop the `-e` for a fixed copy.

Check it:

```bash
sieve --version
```

Conda is recommended because the evolution and raw-read workflows need
external tools (MAFFT, IQ-TREE 2, HyPhy, SRA Toolkit) that pip cannot
install, and because `sieve fetch` needs `bsdtar` from libarchive to open
publisher archives. For the Python side alone, in any virtual environment:

```bash
pip install -e ".[bayes,docs]"
```

The extras are `bayes` (PyMC/ArviZ, the intended sampler, without it the
pipeline falls back to its built-in Pólya-Gamma Gibbs engine and records that
it did), `docs` (python-docx, for `sieve bibliography`), `dev` (pytest and
ruff) and `all`.

Run the deterministic synthetic test, no downloads, a few minutes on a laptop:

```bash
nextflow run . -profile test
```

Nextflow 24.04 or newer is required. Note that Nextflow bundles its own Groovy
runtime, so it must also match your JDK: Java 25 needs Nextflow 26+, while
Nextflow 24.x and 25.x run on Java 17–24. A mismatch fails with
`Unsupported class file major version` before any pipeline code is read.

Or drive the same steps directly, without Nextflow:

```bash
sieve acquire --out-dir results/test/acquisition --synthetic --offline
```

Check which sampler is available in your environment:

```bash
sieve engines
```

---

## Demo

One command, no downloads, no credentials, about a minute on a laptop. This
is the same path CI runs on every push, so if it works here it works there.

```bash
bin/run_synthetic_pipeline.sh results/demo
```

It walks all nine stages and prints each as it goes:

```
=== Sieve synthetic pipeline -> results/demo ===
--- 01 acquire (synthetic, offline) ---
--- 02 harmonize ---
--- 03 QC gates ---
--- 04 detection matrix ---
--- 05 Bayesian inference ---
--- 06 connectivity ---
--- 07 validation ---
--- 08 evolution (no sequences supplied: expect a documented exclusion) ---
--- 09 manuscript outputs ---
=== done ===
SYNTHETIC DATA: these outputs validate software only.
```

When it finishes, `results/demo/` holds the full artifact set the real
analysis produces:

| Path | What is in it |
| --- | --- |
| `figures/` | Figures 1–5 as PDF, PNG and SVG, plus a `_notes.json` per figure |
| `tables/` | The source table behind every panel, one parquet each |
| `qc/` | The seven-gate verdict, per deposit, with margins |
| `bayesian/` | Posterior summaries and a `run_record_*.json` per fit |
| `validation/` | Held-out calibration and leave-one-library-out CV |
| `connectivity/` | Expected co-detection between host species |
| `manuscript/` | Assembled figure legends and manuscript tables |

Every panel is watermarked **SYNTHETIC** and every table and legend says so.
These outputs validate the software; they are not results about any real
deposit, and the pipeline will not let them be presented as such.

Two things worth noticing in the log, because both are the pipeline working
as designed rather than failing:

- **Stage 08 reports a documented exclusion.** No sequences are supplied in
  the demo, so the evolutionary analyses have nothing to run on and say so
  rather than emitting an empty result.
- **Stage 05 prints convergence warnings.** The demo samples 300 draws over
  2 chains to stay fast, which is below what the convergence floors want:

  ```
  WARN M0 convergence: max R-hat 1.020 exceeds 1.01 (worst parameter: sigma_virus_family)
  WARN M0 convergence: minimum bulk ESS 91 below 400
  ```

  The diagnostics are reported rather than suppressed, and they are recorded
  in the run record. Raise them with `SIEVE_DRAWS`, `SIEVE_TUNE` and
  `SIEVE_CHAINS` if you want a quiet run:

  ```bash
  SIEVE_DRAWS=1000 SIEVE_TUNE=1000 SIEVE_CHAINS=4 bin/run_synthetic_pipeline.sh results/demo
  ```

The same demo runs under Nextflow, if you would rather exercise the workflow
engine than the CLI:

```bash
nextflow run . -profile test
```

To change the size of the synthetic deposit, 90 libraries and 24 viruses by
default:

```bash
bin/run_synthetic_pipeline.sh results/demo 200 48
```

---

## Running on real data

The real analysis is intentionally **not** a single command, because step 2
requires a human decision.

**1. Acquire and inventory.** Nothing is interpreted yet; the published files
are downloaded unmodified and described.

```bash
nextflow run . -profile processed --acquisition_mode processed_only
```

This writes `results/processed/acquisition/manifest.json` (identifiers, URLs,
retrieval dates, checksums, versions) and `results/processed/qc/inventory.md`
(every real table header, dtype, missingness and example values).

**2. Approve the column mapping.** Read `inventory.md`, complete
`config/metadata_mapping.yaml`, and set `approved: true` with your name and
the inventory checksum you reviewed. Until you do, harmonization stops with an
explanatory report. This is the single most consequential step in the project.

**3. Run the analysis.**

```bash
nextflow run . -profile processed
```

**4. Read the QC report before any result.**
`results/processed/qc/qc_report.md` states whether the primary habitat
analysis was allowed to run at all.

---

## Execution profiles

| Profile | Data | Computation | Purpose |
| --- | --- | --- | --- |
| `test` | Deterministic synthetic | Very small | Unit and integration testing |
| `laptop` | Small verified public subset | Limited chains and viral panel | Exercise metadata and modelling |
| `processed` | Full published processed dataset | Moderate | Main analysis |
| `full` | Full published processed dataset | SLURM/HPC | Main analysis at full sampling, M0–M5 |
| `evolution` | Selected coding lineages | Moderate/HPC | Molecular evolutionary analyses |
| `manuscript` | Existing validated results | Low | Regenerate figures, tables, legends |

`full` is `processed` with a SLURM executor, the complete model ladder
including M5, and a larger sampling budget (4 chains × 2000 draws, 1000
permutations). Set `SIEVE_QUEUE` and, if your site needs them,
`SIEVE_CLUSTER_OPTS` before submitting, and give Nextflow a work directory
with quota:

```bash
SIEVE_QUEUE=your_partition nextflow run . -profile full,conda -w /scratch/$USER/sieve-work -resume
```

M5 additionally needs `--host_newick`, a Newick tree over the host species
names as they appear in `hosts.host_species_resolved`. Without it M5 is
skipped and the connectivity-versus-relatedness panel of Figure 3 is marked
as not generated.

Combine with `docker`, `singularity`, `conda` or `hpc`. The container profiles
expect an image built from the repository `Dockerfile`; **no image is
published**, so build and push it first, or point `--container` at your own
tag:

```bash
docker build -t ghcr.io/aglucaci/sieve:0.1.0 . && docker push ghcr.io/aglucaci/sieve:0.1.0
```

### What `raw_reads` does and does not do

`--acquisition_mode raw_reads` retrieves FASTQ from SRA with per-run
checksums, and **nothing downstream consumes it**. Sieve has no
read-mapping, assembly or detection-reconstruction stage: assessability and
the library × lineage response both come from the published deposit's own
screening metadata. A `raw_reads` run therefore produces the same results as
`processed_only` after a far larger download, so the pipeline refuses the mode
unless you pass `--allow_unused_read_download true` to stage the files for
your own use.

---

## Statistical model

For library *l* and viral lineage unit *v*:

$$Y_{lv} \sim \mathrm{Bernoulli}(p_{lv})$$

$$
\begin{aligned}
\mathrm{logit}(p_{lv}) &= \alpha + a_{f(v)} + a_v + \beta_U U_l + b_{h(l)} + \kappa_{h(l),f(v)} \\
 &\quad + c_{t(l)} + g_{r(l)} + \gamma_D \log D_l + \gamma_N \log N_l + \gamma_T T_l + \boldsymbol{\theta}^\top E_l
\end{aligned}
$$

Viral family and lineage effects, host and tissue effects, a
shrinkage-regularized host-by-family interaction, site and batch effects,
sequencing depth, pool size, time, and supported ecological covariates. The
host-by-family interaction matters: without it, host-sharing predictions are
dominated by overall differences in host and lineage detection frequency
rather than by lineage-specific host associations.

| Model | Adds | Purpose |
| --- | --- | --- |
| M0 | Viral identity + technical covariates | Detection baseline |
| M1 | Host and tissue | Sample composition |
| M2 | Site | Geographic confounding |
| M3 | Habitat + host × family | **Primary habitat comparison** |
| M4 | Supported ecology | Ecological explanation |
| M5 | Host phylogenetic covariance | Evolutionary host relatedness |

**Primary estimand:** the difference in average lineage-level detection
probability between settlement and wild habitats, standardized to the same
overlap-supported host and sampling distribution, at a *new* site and batch
drawn from their estimated population distributions.

### Samplers

PyMC with NUTS is the intended engine for published results. If PyMC is not
installed, Sieve falls back to a self-contained Pólya-Gamma Gibbs sampler
with interweaved centered/non-centered scale updates, so the whole pipeline
runs on a bare laptop and in CI. The engine is recorded in every artifact and
named in every legend: a fallback fit can never be mistaken for a NUTS fit.
The same R-hat, ESS and posterior-predictive gates apply to both.

---

## The seven data gates

A critical failure stops the primary habitat analysis and emits an explanatory
QC report. Descriptive outputs still run, labelled as descriptive-only.

| Gate | Condition | Critical |
| --- | --- | --- |
| G1 | Every detection maps to a valid library and catalogued lineage | yes |
| G2 | Host species and pool relationships are documented | no |
| G3 | Positives and assay-tested negatives are distinguishable | yes |
| G4 | Habitat is known at a supported observational level | yes |
| G5 | Host comparisons across habitats are estimable | yes |
| G6 | Repeated libraries and shared pools are representable | no |
| G7 | Eligible mammal-associated RNA viral lineages are curated | yes |

### Will my design clear them?

Open [`docs/design_calculator.html`](docs/design_calculator.html) in a browser.
Pick libraries per arm, host overlap and a true effect size, and it reports
whether G4 and G5 would admit the deposit and what the model recovered. Every
number is a count from a sweep of 864 fits, embedded in the page, so it needs
no server and cannot drift from the artifact. It does not interpolate between
the sweep's grid points, and every proportion carries its interval: at 24
replicates per cell that interval is the number worth reading.

From Python, the same thing:

```python
from sieve.design import assess_design
assess_design(libraries_per_arm=60, host_overlap=0.5, effect_logit=0.35)
```

---

## Outputs and the manuscript

| Figure | File | Content |
| --- | --- | --- |
| 1 | `results/*/figures/Figure1.*` | Sampling structure, host × habitat overlap, effort, exclusions |
| 2 | `results/*/figures/Figure2.*` | Raw rates, standardized predictions, posterior contrast, sensitivity |
| 3 | `results/*/figures/Figure3.*` | Host–virus structure, connectivity, nulls, host relatedness |
| 4 | `results/*/figures/Figure4.*` | Phylogenies, divergence, selection, host breadth |
| 5 | `results/*/figures/Figure5.*` | Model comparison, calibration, posterior checks, held-out scores |

Each figure writes its source tables and a `FigureN_legend.md` generated from
the analysis outputs. Tables 1–4 and Supplementary 1–5 are emitted as both
data files and formatted Markdown. **If an analysis is unavailable, the figure,
table and legend say "NOT GENERATED" and name what is missing.** No sample
size, interval or conclusion is ever fabricated.

### The submission documents

The four documents that go to the journal are Word files, and the Word file is
the document, there is no Markdown source beside it:

| File | What it is |
| --- | --- |
| [docs/FRONTIERS_MANUSCRIPT.docx](docs/FRONTIERS_MANUSCRIPT.docx) | The manuscript |
| [docs/SUPPLEMENTARY.docx](docs/SUPPLEMENTARY.docx) | Supplementary figures and legends |
| [docs/SUPPLEMENTARY_TABLE_S1.docx](docs/SUPPLEMENTARY_TABLE_S1.docx) | The screening registry, generated |
| [docs/COVER_LETTER.docx](docs/COVER_LETTER.docx) | The cover letter |

Three of them are edited in Word. The fourth is not written at all:
`scripts/make_screening_table.py` builds Supplementary Table S1 from
[config/screening_candidates.yaml](config/screening_candidates.yaml) on every
run, so the table cannot drift from the registry the screening scan
reproduces. Editing that `.docx` by hand loses the edit at the next rebuild.

The manuscript's prose is still checked. `scripts/verify_manuscript.py` and
`tests/test_manuscript_claims.py` read the text straight out of the Word file,
`scripts/sieve/docx_text.py` unzips it with the standard library, so this
works in CI, where neither pandoc nor python-docx is installed. All eleven
checks run against the document a reviewer actually receives.

[docs/SUBMISSION.md](docs/SUBMISSION.md) is the manifest: the four files,
the figures that are uploaded separately, and a hash per document. It is
generated by `scripts/make_submission_manifest.py` and checked by
`tests/test_submission.py`, which fails if a hash no longer matches the
file. That is the point of it. A document edited in Word after the checks
ran looks exactly like one that was not, and the hash is the only thing
that tells them apart.

`docs/archive/MANUSCRIPT.md` is not one of these. Everything under
`docs/archive/` is out of the submission: the superseded earlier draft,
banner-marked as such and kept as a record of what changed.

---

## Figure colour

Every figure, and the logo above, draws from one palette, defined once in
[config/palette.yaml](config/palette.yaml). That file records what each colour
is for and (more importantly), why the categorical order is what it is.

The order is not the order the palette was handed over in. Golden amber beside
burnt orange measures ΔE 5.2 under deuteranopia and 8.3 with normal vision,
against a floor of 15: a pair most readers cannot separate, colour-blind or
not. Keeping them apart brings the worst adjacent pair to ΔE 11.6. The
contrast that carries the paper's result, terracotta settlement against deep
ocean wild, measures 23.8 under protanopia and 36.3 with normal vision, so it
survives colour blindness and a greyscale print alike.

Two colours fall below 3:1 against white and so never carry a thin line or an
unlabelled marker: amber and orange appear as fills with a label or a legend
beside them. `config/figures.yaml` maps the palette onto figure roles, and
[tests/test_palette.py](tests/test_palette.py) holds the two files in step, so
a colour cannot be changed in one and silently left old in the other.

Changing a colour means re-running the validator, not just editing a hex.

## Repository layout

```
main.nf  nextflow.config  conf/      Nextflow entry point and profiles
workflows/  modules/                 DSL2 subworkflows and processes
scripts/sieve/                    The Python package (all analysis logic)
config/                              Datasets, mapping, filters, priors, gates
docs/                                Data sources, dictionary, methods, reproducibility
tests/                               Unit and integration tests
results/                             Generated outputs (not committed)
```

Large raw data, read-mapping intermediates and MCMC traces are not committed.
The repository keeps manifests, checksums, code, configuration and lightweight
publication outputs.

## Documentation

- [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md), accessions, publications, licensing
- [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md), canonical schema (generated)
- [`docs/STATISTICAL_METHODS.md`](docs/STATISTICAL_METHODS.md), likelihood, priors, estimands, diagnostics
- [`docs/WORKFLOW.md`](docs/WORKFLOW.md), DAG, processes, parameters, profiles
- [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md), versions, seeds, checksums, rerunning a release

## Testing

```bash
pytest -q
nextflow run . -profile test
```

CI runs the unit tests, the metadata-schema tests and the small deterministic
integration test. Full-data analyses and long MCMC runs are not CI jobs.

## Project status and support

**Status: experimental.** Sieve is research code supporting one manuscript. It
is not a maintained general-purpose package, and no API stability is promised
between commits.

- **Maintainer:** Alexander G. Lucaci (sole author and sole maintainer).
- **Bug reports and questions:** open a GitHub issue. Response is best-effort;
  there is no service commitment.
- **Security:** report privately through GitHub's security advisory form
  rather than in a public issue.
- **Scope of validation.** The pipeline has been exercised on the five deposits
  analysed in the manuscript, on synthetic data, and in CI on Python 3.11 and
  3.12 across two Nextflow versions. It has not been validated on deposits
  outside that set, on other host taxa, or on assay types other than
  metatranscriptomic sequencing. Treat it as a reproduction pipeline for this
  analysis first and a reusable tool second.
- **Reproducing the published numbers:** install from `requirements-lock.txt`,
  not `requirements.txt`. See [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

### Generative AI

Parts of this repository were written with AI assistance (Anthropic's Claude,
through Claude Code); commits that it contributed to carry a `Co-Authored-By`
trailer naming it. Every scientific choice, model specification, gate
thresholds, contrast declarations, and the claims in the manuscript, was set
and verified by the author, who is responsible for all of it. Contributors
should disclose AI assistance the same way; see
[CONTRIBUTING.md](CONTRIBUTING.md).

## Citation

See [`CITATION.cff`](CITATION.cff). Cite the underlying data sources
independently: see [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).

## License

MIT for the pipeline code. The public datasets carry their own terms; verify
them in the source deposits before redistribution.
