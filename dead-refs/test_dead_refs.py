"""End-to-end tests: build a throwaway git repo, run dead_refs.py on it."""
import subprocess
import sys
import tempfile
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "dead_refs.py"
failed = []


def check(label, condition, detail=""):
    print(("ok   " if condition else "FAIL ") + label)
    if not condition:
        failed.append(label)
        print(detail)


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


def run(repo, *args):
    r = subprocess.run([sys.executable, str(TOOL), "--root", str(repo), *args],
                       capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


def write(repo, name, text):
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(text, encoding="utf-8")


def commit(repo):
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "c")


with tempfile.TemporaryDirectory() as tmp:
    repo = Path(tmp)
    git(repo, "init", "-q")
    write(repo, "src/loader.py", "x")
    write(repo, "scripts/go.sh", "x")
    write(repo, ".claude/settings.json", "{}")
    write(repo, "CLAUDE.md",
          "Load `src/loader.py`, or just loader.py.\n"
          "Run ./scripts/go.sh and scripts\\go.sh\n"
          "Settings: .claude/settings.json\n"
          "Not files: https://example.com/a.md, main..HEAD, Next.js, Mozilla/5.0\n"
          "Not ours: ~/.config/x.toml and C:\\tools\\y.py\n")
    commit(repo)
    code, out = run(repo)
    check("a clean repo passes, and look-alikes are ignored", code == 0 and "0 missing" in out, out)

    (repo / "src/loader.py").unlink()
    code, out = run(repo)
    check("a file deleted but not yet staged is caught", code == 1 and "src/loader.py" in out, out)
    check("it says which file and line", "CLAUDE.md:1" in out, out)
    commit(repo)
    check("still caught once committed", run(repo)[0] == 1)
    check("the earlier commit was fine", run(repo, "--at", "HEAD~1")[0] == 0)

    write(repo, "AGENTS.md", "See scripts\\gone.py and .claude/gone.json\n")
    code, out = run(repo)
    check("a Windows-style path is checked", "scripts/gone.py" in out, out)
    check("a path under a dot-folder is checked", ".claude/gone.json" in out, out)

    code, out = run(repo, "--update-baseline")
    check("after recording a baseline, old problems pass", code == 0, out)
    write(repo, "skills/a/SKILL.md", "also uses src/loader.py\n")
    code, out = run(repo)
    check("a NEW mention of an already-known missing file fails",
          code == 1 and "skills/a/SKILL.md:1" in out, out)
    code, out = run(repo, "--update-baseline")
    check("updating the baseline does not let it grow", code == 1, out)

    (repo / "skills/a/SKILL.md").unlink()
    write(repo, "src/loader.py", "x")
    code, out = run(repo)
    check("a fix is noticed", code == 0 and "improved" in out, out)
    run(repo, "--update-baseline")
    (repo / "src/loader.py").unlink()
    check("once locked in, the same file going missing fails again", run(repo)[0] == 1)

with tempfile.TemporaryDirectory() as tmp:
    check("outside a git repo it says it could not check", run(Path(tmp))[0] == 2)
    git(Path(tmp), "init", "-q")
    write(Path(tmp), "notes.md", "nothing")
    check("no instruction files is not reported as a pass", run(Path(tmp))[0] == 2)

print(f"\n{len(failed)} failure(s)")
sys.exit(1 if failed else 0)
