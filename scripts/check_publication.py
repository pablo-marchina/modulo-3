#!/usr/bin/env python3
"""Check the repository against the publication criteria (#241). Fails loudly, fixes nothing.

Run it from the repository root:

    pixi run check-publication          # every rule below
    pixi run check-publication -- --final   # also: no notebook may carry outputs

Each rule carries the impact the criteria grid gives it:

    BLOCK   red on the grid, "impeditivo de publicação" - it fails the run
    WARN    amber, "não impede publicação, mas pode melhorar" - it is reported, and fails the run
            only under --strict

What it checks:

    BLOCK  the required folders exist, and `notebooks/` holds at least one notebook
    BLOCK  `.gitignore` blocks .csv .xls .xlsx .tsv .db .sql
    BLOCK  no data file is tracked, and `data/` holds nothing but its placeholder
    BLOCK  the README names the project and the group, carries every required section, and its
           description is between 150 and 600 words
    BLOCK  every team member carries a LinkedIn or portfolio link
    BLOCK  the licence is Creative Commons Attribution 4.0 International and names the project
           and Inteli
    BLOCK  documents/documentation.md names the solution and the group and has a table of
           contents and a references section
    BLOCK  every relative link in the README and documents/documentation.md resolves
    BLOCK  no private Google Drive or Docs link is tracked
    WARN   no `instruction.txt` survives from the Inteli template
    WARN   the `notebooks/` root holds notebooks and nothing else

    --final adds, as the pre-submission gate:
    BLOCK  the README links a demo video
    BLOCK  every notebook's outputs are empty

Everything is read from tracked files (`git ls-files`) and the working tree, because tracked files
are what a reader of the published repository actually gets. It needs only the standard library and
git, so it runs on the same bare image as the other repository guards and needs no project data.

`--selfcheck` grades the rules against each other instead of against the repository, so a
demo-video host that the private-link rule blocks is caught as a contradiction rather than as an
unpassable run. It reads no repository content.

`--final` holds the two rules that are release deliverables rather than development hygiene: the
demo-video link ("to be added at release") and empty notebook outputs. Both are expected to fail
throughout development, so gating every push on them would block the team.
`pixi run prepare-publication` clears the outputs and then runs this check with `--final`.

The rules live in one block below so they can be read against the criteria document without reading
the code. Their source is "Avaliação de repositórios para publicação - Escritório de Projetos -
Módulo 3", cross-checked against the Inteli template this repository was created from (commit
`7373ec7`). Four grid criteria are deliberately not automated, because they need a human or a
network: that the demo-video link resolves and the video is narrated and subtitled, that following
the README's run instructions makes the notebooks work, that the notebooks execute every cell
correctly, and that documentation.md's sections are substantively filled in.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "qa"))
from qa_config import PRIVATE_URL_PATTERNS  # noqa: E402

# ---------------------------------------------------------------------------
# the publication rules
# ---------------------------------------------------------------------------

# The grid's two impact levels.
BLOCK = "BLOCK"  # "impeditivo de publicação"
WARN = "WARN"  # "não impede publicação, mas pode melhorar"

# The template mandates assets/, documents/ (with extras/) and notebooks/. The rest are the folders
# the README's Project Structure section documents, so a rename that skips the README fails here.
REQUIRED_FOLDERS = (
    "assets",
    "dashboard",
    "data",
    "documents",
    "documents/extras",
    "notebooks",
    "scripts",
    "src",
    "tests",
)

# Placeholder files the template ships and publication requires removed.
FORBIDDEN_FILENAMES = ("instruction.txt",)

# The data-protection commitment between Inteli and its project partners. The grid names exactly
# these six; *.parquet and /data/* are this repository's own additions, held to the same standard
# because the pipeline writes both.
OFFICIAL_GITIGNORE_PATTERNS = ("*.csv", "*.xls", "*.xlsx", "*.tsv", "*.db", "*.sql")
REPOSITORY_GITIGNORE_PATTERNS = ("*.parquet", "/data/*")
REQUIRED_GITIGNORE_PATTERNS = OFFICIAL_GITIGNORE_PATTERNS + REPOSITORY_GITIGNORE_PATTERNS

# A tracked file with one of these suffixes is a data leak, whatever folder it sits in.
DATA_SUFFIXES = (".csv", ".xls", ".xlsx", ".tsv", ".db", ".sql", ".parquet")

# `data/` is git-ignored except for the placeholder that keeps the folder in the tree.
DATA_FOLDER = "data"
DATA_FOLDER_ALLOWED = (".gitkeep",)

# The notebooks folder is the deliverable's entry point: numbered notebooks, nothing else.
NOTEBOOK_FOLDER = "notebooks"
NOTEBOOK_SUFFIX = ".ipynb"

# Required README sections, as (what to call it, any heading substring that satisfies it). Matching
# is case-insensitive on heading text, so the emoji and the exact wording are free.
REQUIRED_README_SECTIONS = (
    ("Team members", ("team member",)),
    ("Advisor and instructors", ("faculty", "advisor", "instructor")),
    ("Description", ("description",)),
    ("Demo video", ("demo video", "demo", "video")),
    ("Project structure", ("project structure", "structure")),
    ("Running the project", ("running the project", "running", "how to run")),
    ("Release history", ("release history", "release")),
    ("License", ("license", "licence")),
)

# The README section whose length the criteria fix, and the bounds the template states
# ("minimum 150 words, maximum 600 words").
DESCRIPTION_SECTION = "description"
DESCRIPTION_MIN_WORDS = 150
DESCRIPTION_MAX_WORDS = 600

# The licence the grid requires: Creative Commons Attribution 4.0 International.
LICENSE_REQUIRED = (
    "creativecommons.org/licenses/by/4.0/",
    "Attribution 4.0 International",
)

# "Nome do projeto e Inteli constam na licença?" - the licence must name both.
LICENSE_MUST_NAME = ("Inteli",)

# The README's title block must name the project and the group. Taken from the README itself rather
# than hard-coded, so a rename cannot make this check stale: the project name is the first level-1
# heading that is not the institute's own banner, and the group line must say "Group".
INSTITUTE_HEADING = "inteli - institute of technology and leadership"
GROUP_HEADING = "group"

# Every member listed under Team Members needs a LinkedIn or portfolio link.
TEAM_SECTION = "team member"

# documents/documentation.md: the grid asks for the solution and group names, a table of contents
# and a bibliography. Matching is on heading text, case-insensitively.
DOCUMENTATION = "documents/documentation.md"
DOCUMENTATION_REQUIRED_SECTIONS = (
    ("Table of contents", ("table of contents", "sumário", "sumario", "contents")),
    ("References", ("reference", "bibliograf")),
)

# A demo video is a release deliverable, so it lives in --final. The grid wants a working link to a
# video on a streaming platform ("alocado em plataforma de streaming ex. Youtube"); liveness needs
# the network, so this checks that a link is there at all.
#
# Google Drive is deliberately NOT a host here. The grid asks for a streaming platform, and a Drive
# URL is exactly what the private-link rule below refuses to let into a tracked file, so accepting
# one would set two rules of this script against each other: the demo rule would pass a link the
# private-link rule blocks, and --final could never pass. `--selfcheck` asserts that no host listed
# here matches a private-link pattern, so this cannot be reintroduced by accident.
DEMO_SECTION = "demo"
VIDEO_HOSTS = ("youtube.com", "youtu.be", "vimeo.com")

# Template text that means the licence block was never filled in.
LICENSE_PLACEHOLDERS = (
    "GIT MODEL INTELI",
    "change to your project name",
    "include group members here",
    "Template_M3",
    "github.dev/Intelihub",
)

# The documents whose relative links must resolve.
LINKED_DOCUMENTS = ("README.md", "documents/documentation.md")

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\(\s*([^)\s]+)")
HTML_TARGET = re.compile(r"""(?:src|href)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*$", re.MULTILINE)
HTML_TAG = re.compile(r"<[^>]+>")
WORD = re.compile(r"[0-9A-Za-zÀ-ÿ]")
# A target that is not a path into the repository.
EXTERNAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#)", re.IGNORECASE)


def tracked_files() -> list[str]:
    result = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True)
    return [path for path in result.stdout.decode("utf-8").split("\0") if path]


def read(relative: str) -> str:
    return (REPO / relative).read_text(encoding="utf-8", errors="ignore")


def headings(text: str) -> list[tuple[int, str]]:
    return [(len(hashes), title.strip()) for hashes, title in HEADING.findall(text)]


def section_body(text: str, needle: str) -> str | None:
    """The body of the first heading whose text contains `needle`, up to the next heading."""
    matches = list(HEADING.finditer(text))
    for index, match in enumerate(matches):
        if needle.lower() not in match.group(2).lower():
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        return text[match.end() : end]
    return None


def word_count(body: str) -> int:
    """Prose words: HTML stripped, link syntax reduced to its text, punctuation-only tokens dropped."""
    plain = HTML_TAG.sub(" ", body)
    plain = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", plain)
    plain = re.sub(r"[`*_>#|]", " ", plain)
    return sum(1 for token in plain.split() if WORD.search(token))


def link_targets(text: str) -> list[str]:
    return [*MARKDOWN_LINK.findall(text), *HTML_TARGET.findall(text)]


def notebook_outputs(path: Path) -> list[str]:
    """Which cells of a notebook still carry output, by cell index."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return [f"could not be read: {error}"]
    dirty = []
    for index, cell in enumerate(document.get("cells", [])):
        if cell.get("cell_type") != "code":
            continue
        if cell.get("outputs"):
            dirty.append(f"cell {index} has {len(cell['outputs'])} output(s)")
        elif cell.get("execution_count") is not None:
            dirty.append(f"cell {index} keeps execution_count {cell['execution_count']}")
    return dirty


# ---------------------------------------------------------------------------
# the checks
# ---------------------------------------------------------------------------


def check_required_folders(tracked: list[str]) -> list[str]:
    problems = [f"required folder is missing: {folder}/" for folder in REQUIRED_FOLDERS if not (REPO / folder).is_dir()]
    notebooks = [path for path in tracked if path.lower().endswith(NOTEBOOK_SUFFIX) and Path(path).parts[:1] == (NOTEBOOK_FOLDER,)]
    if not notebooks:
        problems.append(f"{NOTEBOOK_FOLDER}/ holds no {NOTEBOOK_SUFFIX} file; at least one is required")
    return problems


def check_no_instruction_files(tracked: list[str]) -> list[str]:
    forbidden = {name.lower() for name in FORBIDDEN_FILENAMES}
    return [f"{path} is a template placeholder and must not be published" for path in tracked if Path(path).name.lower() in forbidden]


def check_gitignore_patterns(tracked: list[str]) -> list[str]:
    path = REPO / ".gitignore"
    if not path.is_file():
        return [".gitignore is missing; the data-protection patterns are what keep data out"]
    lines = {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.strip().startswith("#")}
    return [f".gitignore no longer ignores {pattern}" for pattern in REQUIRED_GITIGNORE_PATTERNS if pattern not in lines]


def check_no_tracked_data(tracked: list[str]) -> list[str]:
    problems = []
    for path in tracked:
        if Path(path).suffix.lower() in DATA_SUFFIXES:
            problems.append(f"{path} is a tracked data file")
    for path in tracked:
        parts = Path(path).parts
        if parts and parts[0] == DATA_FOLDER and Path(path).name not in DATA_FOLDER_ALLOWED:
            problems.append(f"{path} is tracked under {DATA_FOLDER}/, which must hold only {', '.join(DATA_FOLDER_ALLOWED)}")
    return sorted(set(problems))


def check_notebook_root(tracked: list[str]) -> list[str]:
    problems = []
    for path in tracked:
        parts = Path(path).parts
        if len(parts) == 2 and parts[0] == NOTEBOOK_FOLDER and not path.lower().endswith(NOTEBOOK_SUFFIX):
            problems.append(f"{path} is not a notebook; the {NOTEBOOK_FOLDER}/ root holds only {NOTEBOOK_SUFFIX} files")
    return problems


def check_readme_sections(tracked: list[str]) -> list[str]:
    if not (REPO / "README.md").is_file():
        return ["README.md is missing"]
    titles = [title.lower() for _, title in headings(read("README.md"))]
    problems = []
    for label, alternatives in REQUIRED_README_SECTIONS:
        if not any(any(alternative in title for title in titles) for alternative in alternatives):
            problems.append(f"the README has no {label} section")
    return problems


def check_readme_names_project_and_group(tracked: list[str]) -> list[str]:
    if not (REPO / "README.md").is_file():
        return ["README.md is missing"]
    found = headings(read("README.md"))
    titles = [title for _, title in found]
    project = [title for level, title in found if level == 1 and INSTITUTE_HEADING not in title.lower()]
    problems = []
    if not project:
        problems.append("the README does not name the project in a top-level heading")
    if not any(GROUP_HEADING in title.lower() for title in titles):
        problems.append("the README does not name the group")
    return problems


def check_team_member_links(tracked: list[str]) -> list[str]:
    if not (REPO / "README.md").is_file():
        return ["README.md is missing"]
    body = section_body(read("README.md"), TEAM_SECTION)
    if body is None:
        return ["the README has no Team Members section"]
    members = [line.strip() for line in body.splitlines() if line.strip().startswith(("-", "*", "+"))]
    if not members:
        return ["the README's Team Members section lists no one"]
    return [f"this team member carries no LinkedIn or portfolio link: {member}" for member in members if not link_targets(member)]


def check_documentation_sections(tracked: list[str]) -> list[str]:
    path = REPO / DOCUMENTATION
    if not path.is_file():
        return [f"{DOCUMENTATION} is missing"]
    text = path.read_text(encoding="utf-8", errors="ignore")
    found = headings(text)
    titles = [title.lower() for _, title in found]
    problems = []
    if not any(level == 1 for level, _ in found):
        problems.append(f"{DOCUMENTATION} does not name the solution in a top-level heading")
    if not any(GROUP_HEADING in title for title in titles):
        problems.append(f"{DOCUMENTATION} does not name the group")
    for label, alternatives in DOCUMENTATION_REQUIRED_SECTIONS:
        if not any(any(alternative in title for title in titles) for alternative in alternatives):
            problems.append(f"{DOCUMENTATION} has no {label} section")
    return problems


def check_demo_video_link(tracked: list[str]) -> list[str]:
    """A link to the demo video. Whether it resolves needs the network, so that is left to a human."""
    if not (REPO / "README.md").is_file():
        return ["README.md is missing"]
    text = read("README.md")
    body = section_body(text, DEMO_SECTION)
    scope = body if body is not None else text
    for target in link_targets(scope):
        if any(host in target.lower() for host in VIDEO_HOSTS):
            return []
    return [f"the README links no demo video (expected a link to one of: {', '.join(VIDEO_HOSTS)})"]


def check_description_length(tracked: list[str]) -> list[str]:
    if not (REPO / "README.md").is_file():
        return ["README.md is missing"]
    body = section_body(read("README.md"), DESCRIPTION_SECTION)
    if body is None:
        return ["the README has no Description section to measure"]
    count = word_count(body)
    if count < DESCRIPTION_MIN_WORDS:
        return [f"the README description is {count} words; the minimum is {DESCRIPTION_MIN_WORDS}"]
    if count > DESCRIPTION_MAX_WORDS:
        return [f"the README description is {count} words; the maximum is {DESCRIPTION_MAX_WORDS}"]
    return []


def check_license(tracked: list[str]) -> list[str]:
    if not (REPO / "README.md").is_file():
        return ["README.md is missing"]
    text = read("README.md")
    body = section_body(text, "licen")
    if body is None:
        return ["the README has no License section"]
    # The licence URL lives in an href, so it is matched against the markup. The names have to be
    # readable in the attribution itself, so they are matched against the visible text only: the
    # repository URL in that same href contains "inteli", which would otherwise satisfy the rule on
    # a licence block that never names the institute.
    visible = HTML_TAG.sub(" ", body)
    problems = [f"the licence block does not state {required!r}" for required in LICENSE_REQUIRED if required not in body]
    problems += [f"the licence attribution does not name {name!r}" for name in LICENSE_MUST_NAME if name.lower() not in visible.lower()]
    problems += [f"the licence block still carries the template placeholder {placeholder!r}" for placeholder in LICENSE_PLACEHOLDERS if placeholder.lower() in body.lower()]

    # "Nome do projeto ... constam na licença": the project named in the title must appear here too.
    project = [title for level, title in headings(text) if level == 1 and INSTITUTE_HEADING not in title.lower()]
    if project and project[0].lower() not in visible.lower():
        problems.append(f"the licence attribution does not name the project {project[0]!r}")
    return problems


def check_relative_links(tracked: list[str]) -> list[str]:
    problems = []
    for document in LINKED_DOCUMENTS:
        path = REPO / document
        if not path.is_file():
            problems.append(f"{document} is missing")
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for target in link_targets(text):
            if EXTERNAL.match(target):
                continue
            cleaned = target.split("#", 1)[0].split("?", 1)[0].replace("%20", " ").strip()
            if not cleaned:
                continue  # a bare in-page anchor
            resolved = (path.parent / cleaned).resolve()
            if not resolved.exists():
                problems.append(f"{document} links to {target}, which does not exist")
    return sorted(set(problems))


def check_no_private_links(tracked: list[str]) -> list[str]:
    patterns = [re.compile(pattern) for pattern in PRIVATE_URL_PATTERNS]
    problems = []
    for relative in tracked:
        path = REPO / relative
        if not path.is_file() or path.stat().st_size > 5_000_000:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in patterns:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                problems.append(f"{relative}:{line} carries a private Drive or Docs link")
    return sorted(set(problems))


def check_notebook_outputs(tracked: list[str]) -> list[str]:
    problems = []
    for relative in sorted(path for path in tracked if path.lower().endswith(NOTEBOOK_SUFFIX)):
        dirty = notebook_outputs(REPO / relative)
        if dirty:
            head = "; ".join(dirty[:3]) + (f"; and {len(dirty) - 3} more" if len(dirty) > 3 else "")
            problems.append(f"{relative} still carries outputs ({head})")
    return problems


CHECKS = (
    (BLOCK, "the required folders exist and notebooks/ holds a notebook", check_required_folders),
    (BLOCK, "the data-protection .gitignore patterns are intact", check_gitignore_patterns),
    (BLOCK, "no data file is tracked", check_no_tracked_data),
    (BLOCK, "the README names the project and the group", check_readme_names_project_and_group),
    (BLOCK, "the README carries every required section", check_readme_sections),
    (BLOCK, "the README description is 150 to 600 words", check_description_length),
    (BLOCK, "every team member carries a profile link", check_team_member_links),
    (BLOCK, "the licence is CC BY 4.0 and names the project and Inteli", check_license),
    (BLOCK, "documents/documentation.md has its title block, contents and references", check_documentation_sections),
    (BLOCK, "every relative link resolves", check_relative_links),
    (BLOCK, "no private Drive or Docs link is tracked", check_no_private_links),
    (WARN, "no instruction.txt is published", check_no_instruction_files),
    (WARN, "the notebooks/ root holds only notebooks", check_notebook_root),
)

# Release deliverables: expected to be outstanding until the submission is prepared.
FINAL_CHECKS = (
    (BLOCK, "the README links a demo video", check_demo_video_link),
    (BLOCK, "every notebook's outputs are empty", check_notebook_outputs),
)


def selfcheck() -> int:
    """Assert the rules above are consistent with each other. Needs no repository content.

    These are the mistakes that make two checks disagree about the same input, which is worse than
    either being wrong on its own: the run is then unpassable rather than merely strict.
    """
    problems = []

    # A host accepted for the demo video must not be one the private-link rule refuses, or --final
    # would demand a link that another rule blocks.
    patterns = [re.compile(pattern) for pattern in PRIVATE_URL_PATTERNS]
    for host in VIDEO_HOSTS:
        probe = f"https://{host}/watch?v=example"
        for pattern in patterns:
            if pattern.search(probe):
                problems.append(f"VIDEO_HOSTS accepts {host!r}, which the private-link rule blocks ({pattern.pattern})")

    # Whatever .gitignore is required to block, the tracked-data rule must also recognise.
    for pattern in OFFICIAL_GITIGNORE_PATTERNS:
        suffix = pattern.removeprefix("*")
        if suffix.startswith(".") and suffix not in DATA_SUFFIXES:
            problems.append(f".gitignore requires {pattern} but DATA_SUFFIXES does not list {suffix}")

    # Section matching lowercases the heading, so an uppercase needle could never match.
    for label, alternatives in (*REQUIRED_README_SECTIONS, *DOCUMENTATION_REQUIRED_SECTIONS):
        for alternative in alternatives:
            if alternative != alternative.lower():
                problems.append(f"the {label} needle {alternative!r} is not lowercase and can never match")

    if DATA_FOLDER not in REQUIRED_FOLDERS:
        problems.append(f"{DATA_FOLDER}/ is checked for stray tracked files but is not a required folder")

    for problem in problems:
        print(f"FAIL   {problem}")
    if problems:
        print(f"\nselfcheck: {len(problems)} rule(s) contradict each other.")
        return 1
    print("selfcheck: the publication rules are internally consistent.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check the repository against the publication criteria.")
    parser.add_argument(
        "--final",
        action="store_true",
        help="also require the demo-video link and empty notebook outputs (the pre-submission gate)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="fail on the amber rules too, which on the grid do not block publication",
    )
    parser.add_argument(
        "--selfcheck",
        action="store_true",
        help="check the rules against each other and exit; reads no repository content",
    )
    args = parser.parse_args(argv)

    if args.selfcheck:
        return selfcheck()

    tracked = tracked_files()
    checks = CHECKS + (FINAL_CHECKS if args.final else ())

    blocking, advisory, passed = 0, 0, 0
    for severity, title, check in checks:
        problems = check(tracked)
        if not problems:
            passed += 1
            print(f"PASS   {title}")
            continue
        if severity == BLOCK:
            blocking += 1
        else:
            advisory += 1
        print(f"{severity}  {title}")
        for problem in problems:
            print(f"         {problem}")

    mode = "final" if args.final else "standard"
    print(f"\n{passed}/{len(checks)} publication checks passed ({mode} mode, {len(tracked)} tracked files).")
    if advisory:
        print(f"{advisory} amber rule(s) reported: they do not block publication, but are worth fixing.")
    if blocking:
        print(f"{blocking} rule(s) block publication. Fix them and run the check again.")
    elif advisory and not args.strict:
        print("Nothing blocks publication.")
    if not args.final:
        print("Note: --final adds the demo-video link and the notebook-output rule; `pixi run prepare-publication` clears the outputs.")

    return 1 if blocking or (advisory and args.strict) else 0


if __name__ == "__main__":
    raise SystemExit(main())
