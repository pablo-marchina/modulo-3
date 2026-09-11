# Write-up Style Guide (§3 and §4.3)

A one-page reference so §3 and §4.3 read as one document. Check your prose against this before opening an MR. Examples are taken from the current `documentation.md`.

## Tone

- **Person.** Impersonal third person. Write "This section explores...", "Every column was classified...", never "I" or "we" in §3 and §4.3. (Example, §4.2.1: "Every column was classified by analytical type independently of its pandas `dtype`.")
- **Tense.** Present tense to describe what a method or pipeline does ("the pipeline separates features by analytical meaning"); past tense for a specific completed step ("18 exact duplicate rows are dropped", "the four true numerical variables were summarized").
- **Formality.** Precise and formal, but readable. Spell out an acronym the first time it appears, then reuse the short form (e.g. "interquartile-range (IQR) rule", then "IQR").
- **Hedging matches the evidence.** For correlational or uncertain findings use "consistent with", "suggests", "does not prove"; reserve strong verbs for results actually established. (Example, §4.2.3, Hypothesis 3: "This result provides evidence consistent with, though it does not prove, this project's premise.")
- **Spelling.** US English throughout.
- **No em dashes.** Do not use the `—` character; use a comma, colon, or period instead. It reads as AI-generated text.

## Vancouver inline citations

- **In-text marker.** A bracketed number placed at the end of the clause it supports, before the punctuation. (Example, §1: "...employing approximately 16,000 people globally [1].")
- **Numbering.** Numbers run in order of first appearance across the whole document; once a source has a number, it keeps that same number on every later reuse.
- **Multiple sources.** Comma-separated inside one bracket, no spaces: `[30,32]`.
- **Reference list.** Each entry is numbered to match its in-text marker, in Vancouver format. (Example entry 29: "Virtanen P, Gommers R, Oliphant TE, et al. SciPy 1.0: fundamental algorithms for scientific computing in Python. Nat Methods. 2020;17:261-272. doi:10.1038/s41592-019-0686-2.")
- **New citations continue the sequence.** The References list currently ends at [32]; the next new source you add is [33], never a repeat or a gap.

## Heading style

- **Top-level sections.** `## N. Title` with an HTML anchor. (Example: `## <a name="c4"></a>4. Development and Results`.)
- **Sub-levels.** Add one `#` and one decimal per level: `### 4.2. Data Understanding`, then `#### 4.2.1. Data Exploration`, then `##### 4.2.1.1 ...`.
- **Capitalization.** Title Case for section headings.
- **Numbering.** The number matches the hierarchy (4 leads to 4.2 leads to 4.2.1); do not skip levels.

## Quick checklist before you commit

- [ ] No "I" or "we" in the section.
- [ ] No `—` characters anywhere.
- [ ] Every claim's strength matches its evidence (hedged where correlational).
- [ ] Every `[N]` resolves to a real, correctly numbered entry in References.
- [ ] Headings follow the `N.N.N Title` pattern and skip no level.
- [ ] US spelling.
