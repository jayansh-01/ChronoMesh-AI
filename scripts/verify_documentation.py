
"""Verify ChronoMesh AI documentation and submission artifacts."""

import json
import re
import subprocess
import xml.etree.ElementTree as ET

from pathlib import Path
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parent.parent

ERRORS = []
WARNINGS = []
PASSED = []


REQUIRED_DOCUMENTS = [
    "README.md",
    "requirements.txt",
    ".gitignore",
    "docs/INSTALLATION.md",
    "docs/ARCHITECTURE.md",
    "docs/DATABASE.md",
    "docs/EVALUATION.md",
    "docs/REPRODUCIBILITY.md",
    "docs/database_schema.txt"
]


REQUIRED_REPORTS = [
    "evaluation/results/dataset_statistics.json",
    "evaluation/results/fact_extraction_results.json",
    "evaluation/results/contradiction_results.json",
    "evaluation/results/decision_results.json",
    "evaluation/results/safeguard_results.json",
    "evaluation/results/semantic_retrieval_results.json",
    "evaluation/results/temporal_retrieval_results.json",
    "evaluation/results/baseline_comparison_results.json",
    "evaluation/results/challenge_comparison_results.json",
    "evaluation/results/combined_evaluation_results.json",
    "evaluation/results/evaluation_report.md",
    "evaluation/results/before_retrieval_improvement/challenge_comparison_results.json",
    "evaluation/figures/chart_manifest.json",
    "benchmarks/results/model_benchmark_results.json",
    "benchmarks/results/retrieval_benchmark_results.json",
    "benchmarks/results/temporal_benchmark_results.json",
    "benchmarks/results/dependency_benchmark_results.json",
    "benchmarks/results/ollama_benchmark_results.json",
    "benchmarks/results/combined_performance_results.json",
    "benchmarks/results/performance_report.md"
]


REQUIRED_PACKAGES = {
    "streamlit",
    "torch",
    "sentence-transformers",
    "numpy",
    "networkx",
    "matplotlib",
    "psutil",
    "pytest",
    "pyvis",
    "requests"
}


PROTECTED_PATHS = [
    "chronomesh.db",
    "chronomesh.db-wal",
    "chronomesh.db-shm",
    "chronomesh.db-journal",
    ".env",
    ".venv/example.txt",
    ".streamlit/secrets.toml",
    "report_structure.txt",
    "__pycache__/example.pyc",
    ".pytest_cache/example.txt"
]


def passed(message):

    PASSED.append(message)

    print(f"[PASS] {message}")


def failed(message):

    ERRORS.append(message)

    print(f"[FAIL] {message}")


def warning(message):

    WARNINGS.append(message)

    print(f"[WARN] {message}")


def heading(title):

    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)


def verify_required_files(files):

    for filename in files:

        path = ROOT / filename

        if not path.is_file():

            failed(f"Missing file: {filename}")

            continue

        if path.stat().st_size == 0:

            failed(f"Empty file: {filename}")

            continue

        passed(filename)


def get_markdown_files():

    files = [ROOT / "README.md"]

    files.extend(
        sorted((ROOT / "docs").rglob("*.md"))
    )

    files.extend(
        sorted(
            (ROOT / "evaluation" / "results")
            .rglob("*.md")
        )
    )

    files.extend(
        sorted(
            (ROOT / "benchmarks" / "results")
            .rglob("*.md")
        )
    )

    return sorted(set(
        path for path in files
        if path.is_file()
    ))


def markdown_without_code(content):

    output = []

    active_fence = None

    for line in content.splitlines():

        match = re.match(
            r"^\s*(`{3,}|~{3,})(.*)$",
            line
        )

        if match:

            marker = match.group(1)

            remainder = match.group(2).strip()

            if active_fence is None:

                active_fence = marker

                continue

            if (
                marker[0] == active_fence[0]
                and len(marker) >= len(active_fence)
                and not remainder
            ):

                active_fence = None

                continue

        if active_fence is None:

            output.append(line)

    return "\n".join(output), active_fence is None


def verify_markdown():

    files = get_markdown_files()

    for path in files:

        relative = path.relative_to(ROOT)

        content = path.read_text(
            encoding="utf-8"
        )

        text, balanced = markdown_without_code(
            content
        )

        if balanced:

            passed(f"Markdown fences: {relative}")

        else:

            failed(
                f"Unclosed Markdown fence: {relative}"
            )

        links = re.findall(
            r"!?\[[^\]]*\]\(([^)]+)\)",
            text
        )

        local_count = 0

        missing_count = 0

        for link in links:

            link = link.strip().strip("<>")

            if link.startswith((
                "https://",
                "http://",
                "mailto:",
                "#",
                "data:"
            )):

                continue

            target_text = unquote(
                link.split("#", 1)[0]
            )

            if not target_text:

                continue

            target = (
                path.parent / target_text
            ).resolve()

            local_count += 1

            if not target.exists():

                missing_count += 1

                failed(
                    f"Broken link in {relative}: "
                    f"{link}"
                )

        if missing_count == 0:

            passed(
                f"Local links: {relative} "
                f"({local_count} checked)"
            )


def verify_json_reports():

    folders = [
        ROOT / "evaluation" / "results",
        ROOT / "benchmarks" / "results",
        ROOT / "evaluation" / "figures",
        ROOT / "datasets"
    ]

    for folder in folders:

        for path in sorted(
            folder.rglob("*.json")
        ):

            relative = path.relative_to(ROOT)

            try:

                with path.open(
                    encoding="utf-8"
                ) as file:

                    json.load(file)

                passed(f"Valid JSON: {relative}")

            except Exception as error:

                failed(
                    f"Invalid JSON: {relative}: "
                    f"{error}"
                )


def verify_figures(folder, expected):

    directory = ROOT / folder

    png = sorted(directory.glob("*.png"))

    svg = sorted(directory.glob("*.svg"))

    if len(png) == expected:

        passed(
            f"{folder}: {expected} PNG files"
        )

    else:

        failed(
            f"{folder}: expected {expected} "
            f"PNG files, found {len(png)}"
        )

    if len(svg) == expected:

        passed(
            f"{folder}: {expected} SVG files"
        )

    else:

        failed(
            f"{folder}: expected {expected} "
            f"SVG files, found {len(svg)}"
        )

    png_names = {
        path.stem for path in png
    }

    svg_names = {
        path.stem for path in svg
    }

    if png_names == svg_names:

        passed(f"Matching PNG/SVG names: {folder}")

    else:

        failed(
            f"PNG/SVG filename mismatch: {folder}"
        )

    for path in png:

        try:

            with path.open("rb") as file:

                signature = file.read(8)

            if signature != b"\x89PNG\r\n\x1a\n":

                failed(
                    f"Invalid PNG: {path.name}"
                )

            else:

                passed(f"PNG signature: {path.name}")

        except Exception as error:

            failed(f"{path.name}: {error}")

    for path in svg:

        try:

            tree = ET.parse(path)

            if tree.getroot().tag.split("}")[-1] != "svg":

                failed(
                    f"Invalid SVG root: {path.name}"
                )

            else:

                passed(f"Valid SVG: {path.name}")

        except Exception as error:

            failed(f"{path.name}: {error}")


def normalize_package(name):

    return re.sub(
        r"[-_.]+",
        "-",
        name
    ).lower()


def verify_dependencies():

    path = ROOT / "requirements.txt"

    if not path.is_file():

        failed("requirements.txt unavailable")

        return

    packages = set()

    for line in path.read_text(
        encoding="utf-8"
    ).splitlines():

        line = line.strip()

        if not line or line.startswith("#"):

            continue

        match = re.match(
            r"^([A-Za-z0-9_.-]+)",
            line
        )

        if match:

            packages.add(
                normalize_package(
                    match.group(1)
                )
            )

    for package in sorted(REQUIRED_PACKAGES):

        if normalize_package(package) in packages:

            passed(f"Dependency declared: {package}")

        else:

            failed(
                f"Missing dependency: {package}"
            )


def git_command(arguments):

    return subprocess.run(
        ["git", *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True
    )


def verify_git_protection():

    for path in PROTECTED_PATHS:

        result = git_command([
            "check-ignore",
            "--no-index",
            "--quiet",
            path
        ])

        if result.returncode == 0:

            passed(f"Ignored: {path}")

        elif result.returncode == 1:

            failed(f"Not ignored: {path}")

        else:

            failed(
                f"Git ignore check failed: {path}"
            )

    result = git_command(["ls-files"])

    if result.returncode != 0:

        failed("Could not inspect tracked Git files")

        return

    sensitive = []

    for filename in result.stdout.splitlines():

        path = Path(filename)

        name = path.name.lower()

        if (
            name == ".env"
            or (
                name.startswith(".env.")
                and name != ".env.example"
            )
            or name == "secrets.toml"
            or name == "credentials.json"
            or name in {"id_rsa", "id_ed25519"}
            or path.suffix.lower() in {
                ".db",
                ".sqlite",
                ".sqlite3",
                ".pem",
                ".key"
            }
            or re.search(
                r"\.(db|sqlite|sqlite3)"
                r"-(wal|shm|journal)$",
                name
            )
            or any(
                part in {".venv", "venv"}
                for part in path.parts
            )
        ):

            sensitive.append(filename)

    if sensitive:

        for filename in sensitive:

            failed(
                f"Potentially private tracked file: "
                f"{filename}"
            )

    else:

        passed(
            "No tracked sensitive filenames detected"
        )


def verify_report_paths():

    folders = [
        ROOT / "evaluation" / "results",
        ROOT / "benchmarks" / "results"
    ]

    matches = []

    for folder in folders:

        for path in folder.rglob("*"):

            if (
                not path.is_file()
                or path.suffix not in {".json", ".md"}
            ):

                continue

            content = path.read_text(
                encoding="utf-8",
                errors="replace"
            )

            if re.search(
                r"/Users/[^/\s\"']+/|"
                r"/home/[^/\s\"']+/|"
                r"[A-Za-z]:\\+Users\\+",
                content
            ):

                matches.append(
                    str(path.relative_to(ROOT))
                )

    if matches:

        for filename in matches:

            warning(
                f"Machine-specific path: {filename}"
            )

    else:

        passed(
            "No machine-specific report paths detected"
        )


def verify_git_diff():

    for arguments, label in [
        (["diff", "--check"], "Unstaged changes"),
        (
            ["diff", "--cached", "--check"],
            "Staged changes"
        )
    ]:

        result = git_command(arguments)

        if result.returncode == 0:

            passed(f"Whitespace check: {label}")

        else:

            failed(f"Whitespace check: {label}")

            print(result.stdout)
            print(result.stderr)


def main():

    heading("CHRONOMESH AI DOCUMENTATION VERIFICATION")

    heading("1. REQUIRED DOCUMENTS")

    verify_required_files(
        REQUIRED_DOCUMENTS
    )

    heading("2. REQUIRED EXPERIMENTAL REPORTS")

    verify_required_files(
        REQUIRED_REPORTS
    )

    heading("3. MARKDOWN AND LOCAL LINKS")

    verify_markdown()

    heading("4. JSON REPORT VALIDATION")

    verify_json_reports()

    heading("5. EVALUATION FIGURES")

    verify_figures(
        "evaluation/figures",
        expected=10
    )

    heading("6. PERFORMANCE FIGURES")

    verify_figures(
        "benchmarks/figures",
        expected=8
    )

    heading("7. REQUIRED DEPENDENCIES")

    verify_dependencies()

    heading("8. GIT REPOSITORY PROTECTION")

    verify_git_protection()

    heading("9. REPORT PRIVACY REVIEW")

    verify_report_paths()

    heading("10. GIT WHITESPACE VERIFICATION")

    verify_git_diff()

    heading("FINAL DOCUMENTATION VERIFICATION")

    print("Passed checks:", len(PASSED))

    print("Warnings:", len(WARNINGS))

    print("Failed checks:", len(ERRORS))

    if ERRORS:

        print("\nFAILED CHECKS:")

        for index, error in enumerate(
            ERRORS,
            start=1
        ):

            print(f"{index}. {error}")

        print(
            "\nDOCUMENTATION VERIFICATION FAILED"
        )

        raise SystemExit(1)

    if WARNINGS:

        print(
            "\nReview warnings before publication."
        )

    print(
        "\nALL REQUIRED DOCUMENTATION CHECKS PASSED"
    )


if __name__ == "__main__":

    main()
