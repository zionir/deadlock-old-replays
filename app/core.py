"""Логика Deadlock Old Replays: реплеи, билды, каталог, запуск, скачивание. Только stdlib."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

from demheader import DemError, read_fileinfo, read_header, read_steam_inf

APP_ID = 1422450
DEPOTS = [
    ("1422451", "общие файлы", "~450 МБ"),
    ("1422452", "Windows-бинарники", "~680 МБ"),
    ("1422456", "контент игры", "~35 ГБ"),
]
HERE = os.path.dirname(os.path.abspath(__file__))          # app/
ROOT = os.path.dirname(HERE)                                # папка программы
DATA = os.path.join(ROOT, "data")                           # каталог и эпохи, идут с программой
CONFIG_PATH = os.path.join(ROOT, "config.json")
USER_CATALOG_PATH = os.path.join(ROOT, "catalog.user.json")
CACHE_DIR = os.path.join(ROOT, "cache")
TOOLS_DIR = os.path.join(ROOT, "tools")
DEFAULT_REPO = "zionir/deadlock-old-replays"
IS_WIN = sys.platform == "win32"
DONE_MARK = ".oldreplays_done"
FAIL_MARK = ".oldreplays_failed"

# что не тащим из текущей игры в старый билд: моды, их бэкапы, реплеи, кэши, дампы падений
SEED_EXCLUDE_DIRS = ["addons", "addons-backups", "replays", "_fps_backup*", "modlock_dev",
                     "dmm_localization_default", "rpt", "save", ".DepotDownloader"]
SEED_EXCLUDE_FILES = ["*.mdmp", "*.dmp", "*.log", "*.stats", "*.soc", "gameinfo.gi.*",
                      "reconnect.dat", "hero_presence_cache*.json", "steam_appid.txt"]
# start — меню (и то, что пишется в заголовок новых реплеев), dl_midtown — основная карта, dl_hideout — хайдаут-меню
ALWAYS_MAPS = ["start", "dl_midtown", "dl_hideout"]

# Эпохи между крупными обновлениями. Реплей обычно открывается любым билдом своей эпохи.
# Границы по версиям примерные (по реальным реплеям: 6084 ещё до OGNB, 6280 уже после;
# 6694 — последний перед CNS, 6865 уже после). Можно поправить в eras.json.
DEFAULT_ERAS = [
    {
        "id": "lanes4",
        "name": "4 линии · ранний доступ",
        "from": 0,
        "to": 5495,
        "start": "",
        "until": "25.02.2025",
        "target": "5491",
        "steamdb": "https://steamdb.info/patchnotes/17328846/",
        "hint": "последний манифест до 25.02.2025 (версия 5491, 12.02.2025)"
    },
    {
        "id": "lanes3",
        "name": "3 линии · до Old Gods, New Blood",
        "from": 5496,
        "to": 6126,
        "start": "25.02.2025",
        "until": "22.01.2026",
        "target": "6111",
        "steamdb": "https://steamdb.info/patchnotes/21580998/",
        "hint": "последний манифест до 22.01.2026 (версия 6111, 21.01.2026)"
    },
    {
        "id": "ognb",
        "name": "Old Gods, New Blood",
        "from": 6127,
        "to": 6710,
        "start": "22.01.2026",
        "until": "29.09.2026",
        "target": "6694",
        "hint": "последний манифест до 29.09.2026"
    },
    {
        "id": "cns",
        "name": "City Never Sleeps",
        "from": 6711,
        "to": 999999,
        "start": "29.09.2026",
        "until": "",
        "hint": "текущая эпоха — обычно хватает самой игры"
    }
]
def load_eras():
    for p in (os.path.join(ROOT, "eras.user.json"), os.path.join(CACHE_DIR, "eras.json"), os.path.join(DATA, "eras.json")):
        e = load_json(p, None)
        if isinstance(e, list) and e:
            return e
    return DEFAULT_ERAS


def era_of(ver, eras):
    v = to_int(ver)
    if v is None:
        return None
    for e in eras:
        if e["from"] <= v <= e["to"]:
            return e["id"]
    return None


# ---------------------------------------------------------------- json/конфиг

def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_config():
    cfg = {"deadlock_dir": "", "builds_dir": "", "depotdownloader": "", "steam_account": "",
           "extra_replays": [], "langs": ["russian"], "repo": DEFAULT_REPO,
           # под каким AppID Steam видит старый билд: 480 (Spacewar) — отдельно от настоящего Deadlock,
           # без его оверлея и облачных настроек; 1422450 — как сам Deadlock
           "old_appid": "480"}
    cfg.update(load_json(CONFIG_PATH, {}))
    if not cfg["deadlock_dir"]:
        cfg["deadlock_dir"] = guess_deadlock_dir()
    if not cfg["builds_dir"]:
        # по умолчанию — рядом с игрой (тот же диск: быстрее копировать основу)
        dl = cfg["deadlock_dir"]
        cfg["builds_dir"] = (os.path.join(os.path.splitdrive(dl)[0] + os.sep, "DeadlockOldBuilds")
                             if dl and os.path.splitdrive(dl)[0] else os.path.join(ROOT, "builds"))
    return cfg


def fetch_remote(cfg, name, timeout=4):
    """data/<name> из репозитория на GitHub (свежий каталог без обновления программы). Кэшируется."""
    import urllib.request
    url = f"https://raw.githubusercontent.com/{cfg.get('repo') or DEFAULT_REPO}/main/data/{name}"
    cache = os.path.join(CACHE_DIR, name)
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        os.makedirs(CACHE_DIR, exist_ok=True)
        save_json(cache, data)
        return data
    except Exception:  # noqa: BLE001 — нет сети / репо ещё нет: берём кэш
        return load_json(cache, None)


def load_catalog(cfg=None, remote=False):
    """Каталог «версия → манифесты»: встроенный < скачанный с GitHub < добавленный пользователем."""
    cat = {}
    for src in (load_json(os.path.join(DATA, "catalog.json"), {}),
                (fetch_remote(cfg, "catalog.json") if remote and cfg else load_json(os.path.join(CACHE_DIR, "catalog.json"), None)) or {},
                load_json(USER_CATALOG_PATH, {})):
        cat.update({k: v for k, v in src.items() if not k.startswith("_")})
    return cat


def load_versions():
    """Версия игры → дата выхода (из трекера). По ней видно, когда примерно сыгран реплей."""
    v = load_json(os.path.join(DATA, "versions.json"), {})
    v.update(load_json(os.path.join(CACHE_DIR, "versions.json"), {}) or {})
    return v


def save_user_catalog_entry(ver, entry):
    user = load_json(USER_CATALOG_PATH, {})
    user[ver] = entry
    save_json(USER_CATALOG_PATH, user)


def find_dd(cfg):
    for p in (cfg.get("depotdownloader"), os.path.join(TOOLS_DIR, "DepotDownloader", "DepotDownloader.exe"),
              os.path.join(TOOLS_DIR, "DepotDownloader", "DepotDownloader"),
              shutil.which("DepotDownloader")):
        if p and os.path.isfile(p):
            return p
    return None


# ---------------------------------------------------------------- поиск игры

def steam_libraries():
    roots = []
    if IS_WIN:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                roots.append(winreg.QueryValueEx(k, "SteamPath")[0].replace("/", "\\"))
        except OSError:
            pass
        roots += [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam", r"D:\Steam"]
    libs = []
    for root in roots:
        vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
        if os.path.isfile(vdf):
            with open(vdf, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith('"path"'):
                        libs.append(line.split('"')[3].replace("\\\\", "\\"))
        libs.append(root)
    return list(dict.fromkeys(libs))


def guess_deadlock_dir():
    for lib in steam_libraries():
        p = os.path.join(lib, "steamapps", "common", "Deadlock")
        if os.path.isdir(os.path.join(p, "game")):
            return p
    return ""


def game_version(install_dir):
    inf = os.path.join(install_dir, "game", "citadel", "steam.inf")
    return read_steam_inf(inf) if os.path.isfile(inf) else {}


def find_exe(install_dir):
    win64 = os.path.join(install_dir, "game", "bin", "win64")
    for name in ("deadlock.exe", "project8.exe", "citadel.exe"):
        p = os.path.join(win64, name)
        if os.path.isfile(p):
            return p
    return ""


def to_int(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def replay_version(hdr):
    """game_directory = .../citadel_v6014/citadel → 6014 (то же число, что ClientVersion в steam.inf)."""
    m = re.search(r"citadel_v(\d+)", str(hdr.get("game_directory", "")))
    if m:
        return m.group(1)
    v = hdr.get("build_num")
    return str(v) if v is not None else ""


def folder_size(path):
    total, stack = 0, [path]
    while stack:
        p = stack.pop()
        try:
            with os.scandir(p) as it:
                for e in it:
                    try:
                        if e.is_symlink():
                            continue
                        if e.is_dir():
                            stack.append(e.path)
                        else:
                            total += e.stat().st_size
                    except OSError:
                        pass
        except OSError:
            pass
    return total


def game_running():
    if not IS_WIN:
        return False
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq deadlock.exe", "/NH"],
                             capture_output=True, text=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return "deadlock.exe" in out.lower()
    except (OSError, subprocess.SubprocessError):
        return False


# ---------------------------------------------------------------- реплеи и билды

_replay_cache = {}


def load_replay(path):
    mtime = os.path.getmtime(path)
    hit = _replay_cache.get(path)
    if hit and hit["mtime"] == mtime:
        return dict(hit)
    name = os.path.basename(path)
    m = re.search(r"\d+", os.path.splitext(name)[0])
    r = {"path": path, "name": name, "match": m.group(0) if m else os.path.splitext(name)[0],
         "mtime": mtime, "size": os.path.getsize(path), "ver": "", "map": "", "dur": None,
         "server": "", "err": None}
    try:
        hdr = read_header(path)
        r.update(ver=replay_version(hdr), map=hdr.get("map_name", ""), server=hdr.get("server_name", ""),
                 dur=read_fileinfo(path).get("playback_time"))
    except (OSError, DemError) as e:
        r["err"] = str(e)
    _replay_cache[path] = r
    return dict(r)


def scan_builds(cfg):
    out = []
    dl = cfg["deadlock_dir"]
    if dl and os.path.isdir(dl):
        inf = game_version(dl)
        out.append({"label": "Текущая игра", "path": dl, "current": True,
                    "ver": inf.get("ClientVersion", ""), "date": inf.get("VersionDate", "")})
    bd = cfg["builds_dir"]
    if bd and os.path.isdir(bd):
        for name in sorted(os.listdir(bd)):
            p = os.path.join(bd, name)
            if name.startswith("_") or not os.path.isdir(p):
                continue
            meta = load_json(os.path.join(p, "oldreplays_manifests.json"), {})
            started = bool(meta.get("started"))
            if not find_exe(p) and not started:
                continue
            inf = game_version(p)
            failed = os.path.exists(os.path.join(p, FAIL_MARK))
            done = os.path.exists(os.path.join(p, DONE_MARK))
            err = ""
            if failed:
                try:
                    with open(os.path.join(p, FAIL_MARK), encoding="utf-8", errors="replace") as f:
                        err = f.read().strip()
                except OSError:
                    pass
            out.append({"label": name, "path": p, "current": False,
                        "ver": inf.get("ClientVersion", ""), "date": inf.get("VersionDate", ""),
                        "mode": meta.get("mode", ""), "maps": meta.get("maps", []), "failed": failed,
                        "era_hint": meta.get("era"), "expect_ver": str(meta.get("expect_ver") or ""),
                        "complete": done or (not started and bool(find_exe(p))), "error": err,
                        "downloading": started and not failed and not os.path.exists(os.path.join(p, DONE_MARK))})
    return out


def classify(r, builds, eras):
    """exact — та же версия; era — билд той же эпохи; try — только чужая эпоха; none — билдов нет."""
    r["status"], r["target"], r["target_path"] = "error", None, None
    r["era"] = era_of(r["ver"], eras)
    if r["err"]:
        return
    ready = [b for b in builds if b["current"] or b.get("complete")]   # недокачанные не считаются
    rv = to_int(r["ver"])

    def dist(b):
        bv = to_int(b["ver"])
        return abs(bv - rv) if rv is not None and bv is not None else 1 << 30
    exact = [b for b in ready if b["ver"] and b["ver"] == r["ver"]]
    same = sorted([b for b in ready if b["era"] and b["era"] == r["era"]], key=dist)
    if exact:
        b, st = exact[0], "exact"
    elif same:
        b, st = same[0], "era"
    else:
        old = sorted([b for b in ready if not b["current"]], key=dist)
        if not old:
            r["status"] = "none"
            return
        b, st = old[0], "try"
    r["status"], r["target"], r["target_path"] = st, b["label"], b["path"]
    r["in_current"] = b["current"]


def replay_paths(cfg):
    paths = []
    dl = cfg["deadlock_dir"]
    if dl:
        for sub in ("replays", os.path.join("addons", "replays")):
            rd = os.path.join(dl, "game", "citadel", sub)
            if os.path.isdir(rd):
                paths += [os.path.realpath(os.path.join(rd, f)) for f in os.listdir(rd) if f.lower().endswith(".dem")]
    paths += [p for p in cfg.get("extra_replays", []) if os.path.isfile(p)]
    return list(dict.fromkeys(paths))


def state(cfg, catalog):
    eras = load_eras()
    versions = load_versions()
    builds = scan_builds(cfg)
    for b in builds:
        v = b["ver"] if (b["current"] or b.get("complete")) else (b.get("expect_ver") or b["ver"])
        b["era"] = era_of(v, eras) or b.get("era_hint")
    replays = []
    for p in replay_paths(cfg):
        try:
            r = load_replay(p)
        except OSError:
            continue
        classify(r, builds, eras)
        r["played"] = versions.get(r["ver"], "")
        replays.append(r)
    era_info = []
    for e in eras:
        rs = [r for r in replays if r.get("era") == e["id"]]
        vers = sorted({to_int(r["ver"]) for r in rs if to_int(r["ver"]) is not None})
        bs = [b for b in builds if b["era"] == e["id"] and (b["current"] or b.get("complete"))]
        cat_vers = sorted((to_int(v) for v, c in catalog.items()
                           if (c.get("era") or era_of(v, eras)) == e["id"]), reverse=True)
        era_info.append(dict(e, count=len(rs), best=str(cat_vers[0]) if cat_vers else None, ready=sum(r["status"] in ("exact", "era") for r in rs),
                             vmin=vers[0] if vers else None, vmax=vers[-1] if vers else None,
                             builds=[b["label"] for b in bs],
                             catalog=[v for v in catalog if era_of(v, eras) == e["id"]]))
    return {"cfg": cfg, "catalog": catalog, "replays": replays, "builds": builds, "eras": era_info,
            "depots": DEPOTS, "game_running": game_running(), "dd": find_dd(cfg)}


# ---------------------------------------------------------------- запуск реплея

def play(cfg, replay_path, build_path):
    exe = find_exe(build_path)
    if not exe:
        raise RuntimeError(f"Не нашёл игру в {build_path}\\game\\bin\\win64")
    name = os.path.basename(replay_path)
    rep_dir = os.path.join(build_path, "game", "citadel", "replays")
    os.makedirs(rep_dir, exist_ok=True)
    dst = os.path.join(rep_dir, name)
    if os.path.normcase(os.path.realpath(dst)) != os.path.normcase(os.path.realpath(replay_path)):
        if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(replay_path):
            shutil.copy2(replay_path, dst)
    is_old = os.path.normcase(build_path) != os.path.normcase(cfg["deadlock_dir"])
    cmd = "playdemo replays/" + os.path.splitext(name)[0]
    args = [exe, "-novid", "-console", "+playdemo", "replays/" + os.path.splitext(name)[0]]
    if is_old:
        args.insert(1, "-insecure")
        appid = str(cfg.get("old_appid") or "480").strip()
        if not appid.isdigit():
            appid = "480"
        with open(os.path.join(os.path.dirname(exe), "steam_appid.txt"), "w") as f:
            f.write(appid)
    if IS_WIN:
        subprocess.Popen(args, cwd=os.path.dirname(exe))
    return {"cmd": cmd, "old": is_old}


def q(p):
    return f'"{p}"'


# ---------------------------------------------------------------- скачивание (команды — в jobs.py)

def light_regex(maps, langs):
    """Regex для DepotDownloader -filelist: всё, кроме лишних карт и чужих языков."""
    keep_maps = "|".join(re.escape(m) for m in sorted(set(maps) | set(ALWAYS_MAPS)))
    keep_langs = "|".join(re.escape(l) for l in sorted(set(langs) | {"lv"}))
    return (r"^(?!game[\\/]citadel[\\/]maps[\\/](?!(?:" + keep_maps + r")(?:[._\\/]|$)|ui[\\/]|scenes[\\/]))"
            r"(?!game[\\/]citadel_(?!(?:" + keep_langs + r")[\\/])).*$")


def seed_excludes(src, light, maps, langs):
    xd, xf = list(SEED_EXCLUDE_DIRS), list(SEED_EXCLUDE_FILES)
    if light:
        rx = re.compile(light_regex(maps, langs), re.I)
        game = os.path.join(src, "game")
        if os.path.isdir(game):
            for d in os.listdir(game):
                if d.startswith("citadel_") and not rx.match(f"game/{d}/x"):
                    xd.append(d)
        mdir = os.path.join(game, "citadel", "maps")
        if os.path.isdir(mdir):
            for f in os.listdir(mdir):
                if os.path.isfile(os.path.join(mdir, f)) and not rx.match(f"game/citadel/maps/{f}"):
                    xf.append(f)
    return xd, xf


def estimate(src, light, maps, langs):
    """Сколько займёт билд — по текущей установке как образцу."""
    if not src or not os.path.isdir(src):
        return None
    rx = re.compile(light_regex(maps, langs), re.I) if light else None
    xd = [re.compile(re.escape(p).replace(r"\*", ".*") + "$", re.I) for p in SEED_EXCLUDE_DIRS]
    xf = [re.compile(re.escape(p).replace(r"\*", ".*") + "$", re.I) for p in SEED_EXCLUDE_FILES]
    total, stack = 0, [(src, "")]
    while stack:
        p, rel = stack.pop()
        try:
            with os.scandir(p) as it:
                for e in it:
                    r = f"{rel}/{e.name}" if rel else e.name
                    try:
                        if e.is_symlink():
                            continue
                        if e.is_dir():
                            if not any(x.match(e.name) for x in xd):
                                stack.append((e.path, r))
                        elif not any(x.match(e.name) for x in xf) and (not rx or rx.match(r)):
                            total += e.stat().st_size
                    except OSError:
                        pass
        except OSError:
            pass
    return total


def delete_build(cfg, path):
    bd = os.path.realpath(cfg["builds_dir"])
    rp = os.path.realpath(path)
    if os.path.dirname(rp) != bd or os.path.basename(rp).startswith("_"):
        raise RuntimeError("Можно удалять только билды из папки билдов.")
    shutil.rmtree(rp, ignore_errors=True)
