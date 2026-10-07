# ART 9 Publication Criteria Checklist

Source: Project Office publication criteria sheet, Module 3 (predictive), one row per criterion. Checked against `develop` on 2026-10-05.

**Severity.** 30 criteria: 20 `blocking` (red, "Publication Blocking") and 10 `caveat` (orange, "Can be published, but with caveats"). Any blocking miss makes ART 9 a 0.0. Caveat misses cap the grade at 8.0 (up to two), 6.0 (up to four), 4.0 (up to six), 2.0 (up to eight) and 0.0 (nine or more).

**Status.** `pass`, `fail`, `partial`, `verify` (needs a manual or automated check), `in progress`.

**Day.** Sprint 5 runbook day (D1 is Mon Sep 28, D8 is the release on Mon Oct 5).

## 1. Repository organization

| # | Criterion | Severity | Status | Evidence | Owner | Day |
|---|---|---|---|---|---|---|
| 1.1 | `documents/` at the root with the documentation | blocking | pass | `documents/documentation.md` | Leonardo | D8 |
| 1.2 | Images and media in `assets/` | caveat | pass | `assets/`; new figures go to `assets/final_model/`; dashboard UI icons stay in `dashboard/frontend/`, noted in the README structure section | Leonardo | D4 |
| 1.3 | Extra documents in `documents/extras/` | caveat | fail | `artifact8_qa_harness.md`, `evidence_framework_4_4.md`, `partner_feedback_interpretation.md` and `references_source_pack.md` sit at the `documents/` root; move them to `documents/extras/` and fix every link to them | Leonardo | D6 |
| 1.4 | `notebooks/` at the root | blocking | pass | `notebooks/` | Leonardo | D8 |
| 1.5 | Every `instruction.txt` removed | caveat | pass | No `instruction.txt` in `git ls-files` | Leonardo | D8 |
| 1.6 | `.gitignore` blocks .csv .xls .xlsx .tsv .db .sql | blocking | pass | `.gitignore` lines 4 to 9; zero data files tracked | Leonardo | D8 |
| 1.7 | No personal or sensitive data exposed; any sharing restricted to the Inteli domain | blocking | partial | No Drive link in tracked files; `.env.example` holds an empty `PARTNER_DRIVE_FOLDER_URL`; team copy of the partner export in a Drive folder restricted to the Inteli domain, link only in each member's git-ignored `.env`; the old link remains in 3 past commits and in MRs !33 and !108 (history purge deferred) | Leonardo (folder), Pablo (purge) | D1, after the deadline |

## 2. documentation.md

| # | Criterion | Severity | Status | Evidence | Owner | Day |
|---|---|---|---|---|---|---|
| 2.1 | Solution name and group name present | blocking | pass | Title block of `documents/documentation.md`: solution name and "Pathways - Group 03"; title wording rechecked in the wording audit | Leonardo | D6 |
| 2.2 | Table of contents present | blocking | pass | `Table of Contents` at the top of `documentation.md` | Leonardo | D8 |
| 2.3 | Table of contents navigable | caveat | partial | Every entry to be clicked in GitLab's rendered view | Leonardo | D6 |
| 2.4 | All links reachable, except NDA data | blocking | verify | `check-publication` report | Maria Clara (check), Leonardo (fixes) | D6 |
| 2.5 | Structure follows the template (Introduction, Objectives, Methodology, etc.) | blocking | verify | Top-level headings compared with the InteliHub M3 template | Leonardo | D6 |
| 2.6 | Bibliographic references present | blocking | pass | `References`, entries [1] to [58]: the Sprint 5 methods are [50] to [54], and the normality references moved to [55] to [58] | Leonardo | D5 |
| 2.7 | All sections filled | blocking | in progress | Section 2 (D1), Section 4.5 (D3, D5), Section 5 (D2, D6) | Anna | D6 |
| 2.8 | All subsections filled, at least with "Not applicable" | blocking | verify | Heading-by-heading walk of `documentation.md` | Leonardo | D6 |

## 3. README.md

| # | Criterion | Severity | Status | Evidence | Owner | Day |
|---|---|---|---|---|---|---|
| 3.1 | Project name and group name | blocking | pass | README title and the "Group 03 - Pathways" heading | Leonardo | D4 |
| 3.2 | Members, advisor and instructors | caveat | pass | `Team Members` and `Advisor and Instructors` sections | Leonardo | D4 |
| 3.3 | LinkedIn or portfolio link for every member, present and correct | caveat | pass | All eight members, the advisor and the five instructors link to LinkedIn | Leonardo | D4 |
| 3.4 | Short description, 150 to 600 words | blocking | pass | `Description` rewritten in plain language for the final model and the dashboard (362 words) | Leonardo | D4 |
| 3.5 | Demo video up to 2 minutes, narrated and subtitled, on YouTube, link works | blocking | in progress | Slot in `Demo Video`; link added when the video is published | Maria Clara, Leonardo | D7, D4 |
| 3.6 | Folder-structure section matches the repo | blocking | pass | `Project Structure` lists every root folder, including `config/` | Leonardo | D4 |
| 3.7 | Following "Running the project", the notebook works | blocking | verify | `Running the Project` opens with notebook 8 on Colab or locally; a fresh Colab run following only the README is still to do | Maria Clara | D8 |
| 3.8 | Release history, at least one entry per sprint | caveat | pass | `Release History` has one entry for each of Sprints 1 to 5 | Leonardo | D4 |
| 3.9 | License is Creative Commons Attribution 4.0 International | blocking | pass | `License` section with the CC BY 4.0 badge | Leonardo | D8 |
| 3.10 | Project name and Inteli named in the license | blocking | pass | License line names the project and Inteli, and its title links to this repository | Leonardo | D4 |

## 4. Notebooks

| # | Criterion | Severity | Status | Evidence | Owner | Day |
|---|---|---|---|---|---|---|
| 4.1 | At least one `.ipynb` in `notebooks/` | blocking | pass | Eight notebooks today; `8_final_model.ipynb` still to land | Guilherme | D6 |
| 4.2 | Other files in a proper subfolder | caveat | pass | No non-notebook file at the `notebooks/` root | Leonardo | D8 |
| 4.3 | Instructions for connecting to the data | caveat | partial | Only notebook 7 has a data-loading section; a "Connecting to the data" cell goes at the top of every notebook | Leonardo | D6 |
| 4.4 | Code-cell outputs empty | caveat | fail | All notebooks carry outputs; cleared by `pixi run prepare-publication` in the release commit, after the `art8-evidence` tag | Guilherme | D8 |
| 4.5 | All cells run correctly | blocking | verify | Notebooks 1 to 7 and `normal_distribution_hypothesis_testing.ipynb` end to end; notebook 8 on a fresh Colab runtime | Pablo, Maria Clara | D7, D8 |

## Decisions behind this checklist

- **Notebook outputs.** The sheet asks the Project Office to delete every code-cell output before publishing. The full run is kept at the tag `art8-evidence` (execution counts 1 to N) and the graders' Colab copy is made from it; the published `main` has every code-cell output empty. `check-art7-release` and `check-art8-release` run against their tags (`art7-release` is `b3db3f6`), not against `main`.
- **Partner export.** The partner will not restrict their folder, so the team keeps its own copy in a Drive folder restricted to the Inteli domain. The link is a non-public data key: it lives only in each member's git-ignored `.env`, never in a notebook, tracked file, merge request or public channel.
- **Git-history purge.** Not done this sprint, since every open branch would break mid-sprint.
