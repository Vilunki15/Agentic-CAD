#!/usr/bin/env python3
"""Update the public repo from this workspace (this repo is a private "fork" of the public one).

    python tools/publish.py -m "workspace: DXF support"   # publish and merge back
    python tools/publish.py --dry-run                     # show the changes, do nothing
    python tools/publish.py --init -m "First version"     # first commit of an empty public repo

The published paths are listed in tools/public_paths.txt (a !-line is an exception). The script
1. checks that <remote>/main is already merged into this branch (otherwise changes made
   elsewhere would be reverted),
2. makes a temporary worktree of the public branch and replaces the public paths in it with
   the versions of this branch's HEAD (deletions included),
3. stops if any published file contains a string from publish_block.txt (names, e-mails,
   own paths; that file stays private),
4. commits, pushes to the remote and merges the public branch back into this branch, so the
   public history stays an ancestor of this repo.

A CLAUDE.md of its own (just `@AGENTS.md`) is added to the public repo if it has none.
--init creates the first commit of an empty public repo (orphan branch) and merges it here
with --allow-unrelated-histories. If GitHub already created a commit (e.g. LICENSE), merge it
by hand first: git merge --allow-unrelated-histories -X ours <remote>/main.

The remote defaults to `public` (or the old name `julkinen` if only that exists). The old
Finnish file names (tools/julkinen.txt, julkaisu_esto.txt) and flags (--viesti, --kuiva,
--alusta, --haara) still work.
"""
import argparse
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLIC_CLAUDE = "@AGENTS.md\n"


def first_existing(*paths):
    return next((p for p in paths if p.exists()), paths[0])


LIST = first_existing(ROOT / "tools" / "public_paths.txt", ROOT / "tools" / "julkinen.txt")
BLOCK = first_existing(ROOT / "publish_block.txt", ROOT / "julkaisu_esto.txt")


def git(*args, cwd=ROOT, check=True, capture=True):
    r = subprocess.run(["git", *args], cwd=cwd, text=True, encoding="utf-8",
                       capture_output=capture)
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{r.stdout}{r.stderr}")
    return r


def read_list():
    paths, exceptions = [], []
    for row in LIST.read_text(encoding="utf-8").splitlines():
        row = row.strip()
        if not row or row.startswith("#"):
            continue
        (exceptions if row.startswith("!") else paths).append(row.lstrip("!"))
    return paths, exceptions


def read_block():
    if not BLOCK.exists():
        return []
    return [r.strip() for r in BLOCK.read_text(encoding="utf-8").splitlines()
            if r.strip() and not r.startswith("#")]


def copy_paths(wt, branch, paths, exceptions):
    """Replace the public paths in the worktree with the branch's versions (deletions too)."""
    for p in paths:
        git("rm", "-r", "-q", "--ignore-unmatch", "--", p, cwd=wt)
        if git("ls-tree", "-r", "--name-only", branch, "--", p.rstrip("/"), cwd=wt).stdout.strip():
            git("checkout", branch, "--", p.rstrip("/"), cwd=wt)
    for p in exceptions:
        git("rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", f":(glob){p}", cwd=wt)
        for f in wt.glob(p):
            f.unlink()


def check_block(wt):
    hits = []
    for s in read_block():
        r = git("grep", "--cached", "-n", "-i", "-F", "-e", s, cwd=wt, check=False)
        if r.returncode == 0:
            hits.append(f"'{s}':\n{r.stdout}")
    if hits:
        sys.exit("Publishing stopped, private strings found:\n" + "\n".join(hits))


def default_remote():
    remotes = git("remote").stdout.split()
    return "julkinen" if "public" not in remotes and "julkinen" in remotes else "public"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-m", "--message", "--viesti", dest="message",
                    help="message of the public commit (do not mention private models)")
    ap.add_argument("--remote", default=None, help="remote of the public repo (default: public)")
    ap.add_argument("--branch", "--haara", dest="branch", default="main", help="branch of the public repo")
    ap.add_argument("--dry-run", "--kuiva", dest="dry_run", action="store_true",
                    help="show the changes, do not commit or push")
    ap.add_argument("--init", "--alusta", dest="init", action="store_true",
                    help="first commit of an empty public repo")
    a = ap.parse_args()
    if not a.dry_run and not a.message:
        sys.exit("Give a commit message: -m \"...\"")
    remote = a.remote or default_remote()

    own = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if git("status", "--porcelain").stdout.strip():
        sys.exit("The working tree is not clean: commit first.")
    if remote not in git("remote").stdout.split():
        sys.exit(f"Remote '{remote}' is missing: git remote add {remote} <url>")
    git("fetch", remote)
    pref = f"{remote}/{a.branch}"
    has_branch = git("rev-parse", "--verify", "-q", pref, check=False).returncode == 0
    if a.init and has_branch:
        sys.exit(f"{pref} already exists; --init is only for an empty repo.")
    if not a.init:
        if not has_branch:
            sys.exit(f"{pref} is missing. An empty public repo is initialised with: --init -m \"...\"")
        if git("merge-base", "--is-ancestor", pref, "HEAD", check=False).returncode != 0:
            sys.exit(f"{pref} has changes that are not here: git merge {pref} first.")

    paths, exceptions = read_list()
    wt = pathlib.Path(tempfile.mkdtemp(prefix="publish_"))
    shutil.rmtree(wt)
    try:
        if a.init:
            git("worktree", "add", "-q", "--detach", str(wt), "HEAD")
            git("checkout", "-q", "--orphan", "publish-init", cwd=wt)
            git("rm", "-r", "-q", "--cached", ".", cwd=wt)
            git("clean", "-fdxq", cwd=wt)
        else:
            git("worktree", "add", "-q", "--detach", str(wt), pref)
        copy_paths(wt, own, paths, exceptions)
        if not (wt / "CLAUDE.md").exists():          # the public CLAUDE.md only imports AGENTS.md
            (wt / "CLAUDE.md").write_text(PUBLIC_CLAUDE, encoding="utf-8")
        git("add", "-A", cwd=wt)
        check_block(wt)
        changes = git("diff", "--cached", "--stat", cwd=wt).stdout
        if not a.init and not changes.strip():
            print("No changes in the public paths.")
            return
        print(changes or "\n".join(git("ls-files", cwd=wt).stdout.splitlines()))
        if a.dry_run:
            print("(dry run: no commit, no push)")
            return
        git("commit", "-q", "-m", a.message, cwd=wt)
        git("push", remote, f"HEAD:refs/heads/{a.branch}", cwd=wt, capture=False)
    finally:
        git("worktree", "remove", "--force", str(wt), check=False)
        if a.init:
            git("branch", "-D", "publish-init", check=False)

    git("fetch", remote)
    # The public commit is a copy of this branch's public paths, so the only difference is
    # the public CLAUDE.md: this repo's version wins (-X ours). No rename detection: relative
    # to the public base every private file looks "added", so a file deleted from the public
    # paths could be paired with a similar private file and give a false conflict.
    merge = ["merge", "--no-edit", "-X", "ours", "-X", "no-renames", pref]
    if a.init:
        merge += ["--allow-unrelated-histories",
                  "-m", f"Merge the public repo ({pref}) as an ancestor of this one"]
    git(*merge, capture=False)
    print(f"Published {pref} and merged into {own}.")


if __name__ == "__main__":
    main()
