#!/usr/bin/env python3
"""Päivitä julkinen repo tästä työtilasta (tämä repo on julkisen "forkki").

    python tools/julkaise.py -m "työtila: DXF-tuki"      # julkaise ja mergeä takaisin
    python tools/julkaise.py --kuiva                     # näytä muutokset, älä tee mitään
    python tools/julkaise.py --alusta -m "Ensimmäinen versio"   # tyhjän julkisen repon alustus

Julkaistavat polut luetellaan tiedostossa tools/julkinen.txt (!-rivi = poikkeus). Skripti
1. varmistaa, että julkinen/main on jo mergetty tähän haaraan (muuten muutokset muualta
   kumoutuisivat),
2. tekee väliaikaisen worktreen julkisesta haarasta ja korvaa siinä julkiset polut tämän
   haaran HEADin versioilla (myös poistot),
3. keskeyttää, jos julkaistavista tiedostoista löytyy jokin julkaisu_esto.txt:n
   merkkijono (nimet, sähköpostit, omat polut; tiedosto pysyy yksityisenä),
4. commitoi, pushaa remoteen ja mergeää julkisen haaran takaisin tähän haaraan, jolloin
   julkinen historia pysyy tämän repon esi-isänä.

Julkiseen repoon lisätään oma CLAUDE.md (pelkkä `@AGENTS.md`), jos siellä ei vielä ole.
--alusta luo tyhjän julkisen repon ensimmäisen commitin (orpo haara) ja mergeää sen tänne
--allow-unrelated-histories. Jos GitHub loi repoon jo commitin (esim. LICENSE), yhdistä se
ensin käsin: git merge --allow-unrelated-histories -X ours julkinen/main.
"""
import argparse
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
LISTA = ROOT / "tools" / "julkinen.txt"
ESTO = ROOT / "julkaisu_esto.txt"
JULKINEN_CLAUDE = "@AGENTS.md\n"


def git(*args, cwd=ROOT, check=True, capture=True):
    r = subprocess.run(["git", *args], cwd=cwd, text=True, encoding="utf-8",
                       capture_output=capture)
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(args)} epäonnistui:\n{r.stdout}{r.stderr}")
    return r


def lue_lista():
    polut, poikkeukset = [], []
    for rivi in LISTA.read_text(encoding="utf-8").splitlines():
        rivi = rivi.strip()
        if not rivi or rivi.startswith("#"):
            continue
        (poikkeukset if rivi.startswith("!") else polut).append(rivi.lstrip("!"))
    return polut, poikkeukset


def lue_esto():
    if not ESTO.exists():
        return []
    return [r.strip() for r in ESTO.read_text(encoding="utf-8").splitlines()
            if r.strip() and not r.startswith("#")]


def kopioi_polut(wt, haara, polut, poikkeukset):
    """Korvaa julkiset polut worktreessä haaran versioilla (myös poistetut tiedostot)."""
    for p in polut:
        git("rm", "-r", "-q", "--ignore-unmatch", "--", p, cwd=wt)
        if git("ls-tree", "-r", "--name-only", haara, "--", p.rstrip("/"), cwd=wt).stdout.strip():
            git("checkout", haara, "--", p.rstrip("/"), cwd=wt)
    for p in poikkeukset:
        git("rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", f":(glob){p}", cwd=wt)
        for f in wt.glob(p):
            f.unlink()


def tarkista_esto(wt):
    loydot = []
    for s in lue_esto():
        r = git("grep", "--cached", "-n", "-i", "-F", "-e", s, cwd=wt, check=False)
        if r.returncode == 0:
            loydot.append(f"'{s}':\n{r.stdout}")
    if loydot:
        sys.exit("Julkaisu keskeytetty, yksityisiä merkkijonoja löytyi:\n" + "\n".join(loydot))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-m", "--viesti", help="julkisen commitin viesti (älä mainitse omia malleja)")
    ap.add_argument("--remote", default="julkinen")
    ap.add_argument("--haara", default="main", help="julkisen repon haara")
    ap.add_argument("--kuiva", action="store_true", help="näytä muutokset, älä commitoi tai pushaa")
    ap.add_argument("--alusta", action="store_true", help="tyhjän julkisen repon ensimmäinen commit")
    a = ap.parse_args()
    if not a.kuiva and not a.viesti:
        sys.exit("Anna commit-viesti: -m \"...\"")

    oma = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if git("status", "--porcelain").stdout.strip():
        sys.exit("Työpuu ei ole puhdas: commitoi ensin.")
    if a.remote not in git("remote").stdout.split():
        sys.exit(f"Remote '{a.remote}' puuttuu: git remote add {a.remote} <url>")
    git("fetch", a.remote)
    jref = f"{a.remote}/{a.haara}"
    on_haara = git("rev-parse", "--verify", "-q", jref, check=False).returncode == 0
    if a.alusta and on_haara:
        sys.exit(f"{jref} on jo olemassa; --alusta on vain tyhjälle repolle.")
    if not a.alusta:
        if not on_haara:
            sys.exit(f"{jref} puuttuu. Tyhjä julkinen repo alustetaan: --alusta -m \"...\"")
        if git("merge-base", "--is-ancestor", jref, "HEAD", check=False).returncode != 0:
            sys.exit(f"{jref} sisältää muutoksia, joita täällä ei ole: git merge {jref} ensin.")

    polut, poikkeukset = lue_lista()
    wt = pathlib.Path(tempfile.mkdtemp(prefix="julkaisu_"))
    shutil.rmtree(wt)
    try:
        if a.alusta:
            git("worktree", "add", "-q", "--detach", str(wt), "HEAD")
            git("checkout", "-q", "--orphan", "julkaisu-alustus", cwd=wt)
            git("rm", "-r", "-q", "--cached", ".", cwd=wt)
            git("clean", "-fdxq", cwd=wt)
        else:
            git("worktree", "add", "-q", "--detach", str(wt), jref)
        kopioi_polut(wt, oma, polut, poikkeukset)
        if not (wt / "CLAUDE.md").exists():          # julkinen CLAUDE.md vain tuo AGENTS.md:n
            (wt / "CLAUDE.md").write_text(JULKINEN_CLAUDE, encoding="utf-8")
        git("add", "-A", cwd=wt)
        tarkista_esto(wt)
        muutokset = git("diff", "--cached", "--stat", cwd=wt).stdout
        if not a.alusta and not muutokset.strip():
            print("Ei muutoksia julkisiin polkuihin.")
            return
        print(muutokset or "\n".join(git("ls-files", cwd=wt).stdout.splitlines()))
        if a.kuiva:
            print("(kuiva ajo: ei committia eikä pushia)")
            return
        git("commit", "-q", "-m", a.viesti, cwd=wt)
        git("push", a.remote, f"HEAD:refs/heads/{a.haara}", cwd=wt, capture=False)
    finally:
        git("worktree", "remove", "--force", str(wt), check=False)
        if a.alusta:
            git("branch", "-D", "julkaisu-alustus", check=False)

    git("fetch", a.remote)
    # Julkinen commit on tämän haaran julkisten polkujen kopio, joten ainoa ero on julkinen
    # CLAUDE.md: tämän repon versio voittaa (-X ours).
    yhdista = ["merge", "--no-edit", "-X", "ours", jref]
    if a.alusta:
        yhdista += ["--allow-unrelated-histories",
                    "-m", f"Yhdistetään julkinen repo ({jref}) tämän esi-isäksi"]
    git(*yhdista, capture=False)
    print(f"Julkaistu {jref} ja mergetty haaraan {oma}.")


if __name__ == "__main__":
    main()
