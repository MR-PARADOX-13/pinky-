#!/usr/bin/env python3
"""Release preflight: every Pinky Flow check that needs no microphone, real
desktop session or root. Prints PASS/FAIL/SKIP per check and the open release
blockers it can see. Exit code 1 if any check failed.

    .venv/bin/python scripts/release/preflight.py            # offline checks
    .venv/bin/python scripts/release/preflight.py --network  # + CVE audit, arm64/amd64 wheels

Manual checks live in scripts/release/manual_validation.py.
"""

import argparse
import ast
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY = sys.executable
results = []


def check(name):
    def wrap(fn):
        def run(*args):
            try:
                outcome = fn(*args)
                status, detail = outcome if isinstance(outcome, tuple) else ("PASS", outcome or "")
            except Exception as error:  # a broken check is a failed check
                status, detail = "FAIL", f"{type(error).__name__}: {error}"
            results.append((status, name, detail))
            print(f"[{status}] {name}{' - ' + detail if detail else ''}", flush=True)
        return run
    return wrap


def sh(*cmd, **kw):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, **kw)


@check("pytest (whole suite)")
def tests():
    out = sh(PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", timeout=1200)
    summary = (out.stdout.strip().splitlines() or ["no output"])[-1]
    return ("PASS" if out.returncode == 0 else "FAIL", summary)


@check("Python 3.12 syntax (snap runtime is core24's 3.12)")
def syntax_312():
    files = [*ROOT.joinpath("flow").rglob("*.py"), ROOT / "config.py", *ROOT.joinpath("core").glob("*.py")]
    for path in files:
        ast.parse(path.read_text(), str(path), feature_version=(3, 12))
    return f"{len(files)} files"


@check("systemd user unit")
def unit():
    if not shutil.which("systemd-analyze"):
        return "SKIP", "systemd-analyze not installed"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "pinky-flow.service"
        path.write_text(ROOT.joinpath("packaging/pinky-flow.service").read_text()
                        .replace("__PINKY_FLOW_SERVICE_BIN__", "/bin/true"))
        out = sh("systemd-analyze", "--user", "verify", str(path))
        problems = [l for l in out.stderr.splitlines() if "pinky-flow" in l]
        return ("FAIL", "; ".join(problems)) if out.returncode or problems else ("PASS", "")


@check("desktop entries (source install)")
def desktop():
    if not shutil.which("desktop-file-validate"):
        return "SKIP", "desktop-file-validate not installed"
    # snap/gui/*.desktop is skipped: its Icon=${SNAP}/... is rewritten by snapcraft.
    out = sh("desktop-file-validate", *map(str, ROOT.glob("packaging/*.desktop")))
    return ("FAIL", out.stdout + out.stderr) if out.returncode or out.stdout.strip() else ("PASS", "")


@check("shell scripts (shellcheck)")
def shellcheck():
    if not shutil.which("shellcheck"):
        return "SKIP", "shellcheck not installed (apt install shellcheck)"
    out = sh("shellcheck", "-S", "warning", *map(str, ROOT.glob("scripts/flow/*.sh")))
    return ("FAIL", out.stdout[-400:]) if out.returncode else ("PASS", "")


@check("GNOME Shell extension syntax (node --check)")
def extension():
    node = shutil.which("node")
    if not node:
        return "SKIP", "node not installed; tests/test_indicator_shell.py covers behaviour"
    for js in ROOT.glob("gnome-extension/*.js"):
        out = sh(node, "--check", "--input-type=module", input=js.read_text(), timeout=30)
        if out.returncode:
            return "FAIL", f"{js.name}: {out.stderr[-300:]}"
    return "every module parses"


@check("wheel from HEAD ships code only")
def wheel():
    if not shutil.which("uv"):
        return "SKIP", "uv not installed"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        archive = subprocess.run(["git", "archive", "HEAD", "--prefix=src/"], cwd=ROOT, capture_output=True, check=True)
        subprocess.run(["tar", "-x", "-C", tmp], input=archive.stdout, check=True)
        sh("uv", "build", "--wheel", "-q", "-o", str(Path(tmp) / "whl"), str(src), timeout=300)
        wheels = list((Path(tmp) / "whl").glob("*.whl"))
        if not wheels:
            return "FAIL", "no wheel built"
        names = zipfile.ZipFile(wheels[0]).namelist()
        extra = [n for n in names if not n.endswith(".py") and ".dist-info/" not in n]
        entry = zipfile.ZipFile(wheels[0]).read(next(n for n in names if n.endswith("entry_points.txt"))).decode()
        missing = [s for s in ("pinky-flow =", "pinky-flow-service =", "pinky-flow-ui =") if s not in entry]
        if extra or missing:
            return "FAIL", f"non-code files {extra[:5]}, missing entry points {missing}"
        return f"{len(names)} files, only .py + metadata (HEAD, not the working tree)"


@check("dependency CVEs (pip-audit, Flow runtime pins)")
def cves(network):
    if not network:
        return "SKIP", "pass --network"
    if not shutil.which("uvx"):
        return "SKIP", "uvx not installed"
    out = sh("uvx", "pip-audit", "--no-deps", "--disable-pip", "-r", "snap/constraints.txt", timeout=600)
    return ("PASS", "no known vulnerabilities") if out.returncode == 0 else ("FAIL", (out.stdout + out.stderr)[-500:])


@check("amd64 + arm64 cp312 wheels exist for every pinned binary package")
def wheels(network):
    if not network:
        return "SKIP", "pass --network"
    source_built = {"dbus-python", "pygobject", "pycairo"}  # compiled in the snap build
    missing = []
    for line in ROOT.joinpath("snap/constraints.txt").read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, version = line.strip().split("==")
        if name in source_built:
            continue
        with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=30) as r:
            files = [u["filename"] for u in json.load(r)["urls"]]
        if any(f.endswith("-none-any.whl") for f in files):
            continue
        for arch in ("x86_64", "aarch64"):
            if not any(arch in f and "manylinux" in f and ("cp312" in f or "abi3" in f) for f in files):
                missing.append(f"{name}=={version} ({arch})")
    return ("FAIL", ", ".join(missing)) if missing else ("PASS", "")


def blockers():
    found = []
    if not any(ROOT.glob("LICENSE*")):
        found.append("No LICENSE file (owner decision, PKG-1)")
    if "grade: devel" in ROOT.joinpath("snap/snapcraft.yaml").read_text():
        found.append("snap grade is devel (flip after the checklist passes)")
    checklist = ROOT.joinpath("docs/release/RELEASE_CHECKLIST.md").read_text()
    open_items = checklist.count("- [ ]")
    if open_items:
        found.append(f"{open_items} unticked items in docs/release/RELEASE_CHECKLIST.md")
    results_dir = ROOT / "docs" / "release" / "validation"
    if not any(results_dir.glob("manual-*.md")):
        found.append("No manual validation record in docs/release/validation/ (run scripts/release/manual_validation.py)")
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--network", action="store_true", help="also query PyPI/OSV (sends package names and versions only)")
    parser.add_argument("--skip-tests", action="store_true", help="skip the pytest run")
    args = parser.parse_args()

    if not args.skip_tests:
        tests()
    syntax_312()
    unit()
    desktop()
    shellcheck()
    extension()
    wheel()
    cves(args.network)
    wheels(args.network)

    print("\nOpen release blockers this script can see (it cannot see the manual ones):")
    for item in blockers() or ["none detected"]:
        print(f"  - {item}")
    failed = [name for status, name, _ in results if status == "FAIL"]
    print(f"\n{len(results)} checks: {sum(s == 'PASS' for s, *_ in results)} passed, "
          f"{len(failed)} failed, {sum(s == 'SKIP' for s, *_ in results)} skipped")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
