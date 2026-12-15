"""Обновляет data/catalog.json и data/versions.json по публичному трекеру SteamTracking/GameTracking-Deadlock.

Трекер на каждое обновление игры делает коммит «<ClientVersion> | ...» и (с октября 2026) хранит
manifests/manifest_<депот>.txt — вывод DepotDownloader с ID манифеста. Отсюда:
  versions.json — версия → дата выхода (по ней программа знает, когда сыгран реплей);
  catalog.json  — версия → ID манифестов трёх депотов (автоматически) + ручные записи из catalog.manual.json.

    python build/update_catalog.py            # клонирует трекер во временную папку
    python build/update_catalog.py --repo /path/to/GameTracking-Deadlock
"""

import argparse
import json
import os
import re
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
TRACKER = "https://github.com/SteamTracking/GameTracking-Deadlock.git"
DEPOTS = ["1422451", "1422452", "1422456"]
SUBJ = re.compile(r"^(\d{4,6}) \|")
MID = re.compile(r"Manifest ID / date\s*:\s*(\d+)\s*/\s*([\d/]+)")


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True).stdout


def era_of(ver, eras):
    for e in eras:
        if e["from"] <= ver <= e["to"]:
            return e["id"]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo")
    a = ap.parse_args()
    repo = a.repo
    if not repo:
        repo = os.path.join(tempfile.gettempdir(), "GameTracking-Deadlock")
        if not os.path.isdir(os.path.join(repo, ".git")):
            subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout", TRACKER, repo], check=True)
        else:
            subprocess.run(["git", "-C", repo, "fetch", "-q", "origin"], check=True)
            subprocess.run(["git", "-C", repo, "reset", "-q", "--soft", "origin/HEAD"], check=True)

    with open(os.path.join(DATA, "eras.json"), encoding="utf-8") as f:
        eras = json.load(f)

    # версия → дата первого появления
    versions = {}
    for line in git(repo, "log", "--reverse", "--date=short", "--format=%ad %s").splitlines():
        date, _, subj = line.partition(" ")
        m = SUBJ.match(subj)
        if m and m.group(1) not in versions:
            versions[m.group(1)] = date

    # версия → манифесты (только коммиты, где менялись manifests/)
    auto = {}
    for line in git(repo, "log", "--format=%H %s", "--", "manifests").splitlines():
        sha, _, subj = line.partition(" ")
        m = SUBJ.match(subj)
        if not m or m.group(1) in auto:
            continue
        ver, mf, date = m.group(1), {}, None
        for d in DEPOTS:
            try:
                txt = git(repo, "show", f"{sha}:manifests/manifest_{d}.txt")
            except subprocess.CalledProcessError:
                break
            mm = MID.search(txt)
            if not mm:
                break
            mf[d] = mm.group(1)
            date = date or mm.group(2)
        if len(mf) == len(DEPOTS):
            auto[ver] = {"name": "автоматически из GameTracking-Deadlock", "date": versions.get(ver, ""),
                         "era": era_of(int(ver), eras), "manifests": mf, "source": "tracker"}

    manual_path = os.path.join(DATA, "catalog.manual.json")
    with open(manual_path, encoding="utf-8") as f:
        manual = {k: v for k, v in json.load(f).items() if not k.startswith("_")}

    catalog = {"_readme": "Сгенерировано build/update_catalog.py. Ручные записи — в catalog.manual.json."}
    for ver in sorted(set(auto) | set(manual), key=int):
        entry = dict(auto.get(ver, {}))
        entry.update(manual.get(ver, {}))
        entry.setdefault("date", versions.get(ver, ""))
        entry.setdefault("era", era_of(int(ver), eras))
        catalog[ver] = entry

    with open(os.path.join(DATA, "catalog.json"), "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=1)
    with open(os.path.join(DATA, "versions.json"), "w", encoding="utf-8") as f:
        json.dump(versions, f, ensure_ascii=False, separators=(",", ":"))
    print(f"versions: {len(versions)}, catalog: {len(catalog) - 1} (auto {len(auto)}, manual {len(manual)})")


if __name__ == "__main__":
    main()
