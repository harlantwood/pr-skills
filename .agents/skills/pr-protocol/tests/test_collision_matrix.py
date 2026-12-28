"""`collision-matrix.sh`: which PRs change the same files, for merge ordering."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "collision-matrix.sh"

# Runs the script's own --jq over the files endpoint's JSON, as gh does.
FAKE_GH = f"#!{sys.executable}\n" + r'''import json, os, re, subprocess, sys
args = sys.argv[1:]
path = next((a for a in args if a.startswith("repos/")), "")
m = re.fullmatch(r"repos/\{owner\}/\{repo\}/pulls/(\d+)/files", path)
if args[:1] != ["api"] or not m:
    sys.stderr.write("fake gh: unexpected " + " ".join(args) + "\n"); sys.exit(2)
files = json.load(open(os.environ["FAKE_FILES"]))[m.group(1)]
jq = ["jq", "-r", args[args.index("--jq") + 1]]
sys.exit(subprocess.run(jq, input=json.dumps(files), text=True).returncode)
'''


@pytest.fixture
def matrix(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "gh").write_text(FAKE_GH)
    (bindir / "gh").chmod(0o755)

    def run(prs: dict[int, list[dict]]) -> list[str]:
        (tmp_path / "files.json").write_text(json.dumps(prs))
        env = dict(os.environ, PATH=f"{bindir}{os.pathsep}{os.environ['PATH']}",
                   FAKE_FILES=str(tmp_path / "files.json"))  # fmt: skip
        proc = subprocess.run([str(SCRIPT), *map(str, prs)], capture_output=True, text=True, env=env)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert proc.stderr == "", proc.stderr
        return proc.stdout.splitlines()

    return run


def modified(name: str) -> dict:
    return {"filename": name, "status": "modified"}


def test_prs_that_change_one_file_collide_and_the_widest_goes_first(matrix):
    out = matrix({
        1: [modified("a.py")],
        2: [modified("a.py"), modified("b.py")],
        3: [modified("c.py")],
    })  # fmt: skip
    assert out == ["COLLIDE|1|2|1|a.py", "FILES|1|1", "FILES|2|2", "FILES|3|1", "ORDER|2,1,3"]


def test_a_rename_collides_with_an_edit_of_the_old_name(matrix):
    out = matrix({
        1: [{"filename": "new.py", "previous_filename": "old.py", "status": "renamed"}],
        2: [modified("old.py")],
    })  # fmt: skip
    # The old name counts for the overlap, not for the PR's size.
    assert out == ["COLLIDE|1|2|1|old.py", "FILES|1|1", "FILES|2|1", "ORDER|1,2"]


def test_a_copy_does_not_change_its_source(matrix):
    out = matrix({
        1: [{"filename": "copy.py", "previous_filename": "src.py", "status": "copied"}],
        2: [modified("src.py")],
    })  # fmt: skip
    assert not [ln for ln in out if ln.startswith("COLLIDE|")], out
