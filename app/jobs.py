"""Фоновые операции: установка DepotDownloader, проверка манифеста, скачивание билда.

DepotDownloader запускается без окна; его вывод разбирается построчно:
QR-код для входа показывается в окне программы, проценты превращаются в прогресс-бар.
Пароль Steam программа никогда не спрашивает и не видит: вход только по QR через приложение Steam,
дальше DepotDownloader сам хранит токен входа (-remember-password).
"""

import collections
import os
import re
import shutil
import stat
import subprocess
import threading
import time
import traceback
import urllib.request
import zipfile

import core

ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
PCT = re.compile(r"^\s*(\d{1,3}\.\d\d)%\s+(.*)$")
QR_LINE = re.compile(r"^[█▀▄ ]+$")
ACCOUNT = re.compile(r"Logging '(.+?)' into Steam3|login with -username (\S+) -remember-password")
CONN_LOST = ("Disconnected from Steam", "Failed to poll status", "Lost connection to Steam", "Could not connect to Steam")
ERR_HINTS = ("Error", "Unable to", "Aborting", "is not available from this account", "No manifest request code",
             "Failed to authenticate", "Could not connect", "No valid depot key", "not completely downloaded")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SEED_MARK = ".oldreplays_seeded"
DD_LATEST = "https://github.com/SteamRE/DepotDownloader/releases/latest/download/"


class Cancelled(Exception):
    pass


def explain(lines):
    """Из лога DepotDownloader — понятная причина ошибки (а не общее «not completely downloaded»)."""
    txt = "\n".join(lines)
    if any(c in txt for c in CONN_LOST) and "Unable to download manifest" in txt:
        return ("Связь со Steam оборвалась во время загрузки (3 попытки подряд). "
                "Нажми «Докачать» чуть позже — вход в Steam уже запомнен.")
    m = re.search(r"Unable to download manifest (\d+) for depot (\d+)", txt)
    if m:
        man, dep = m.groups()
        if re.search(rf"No manifest request code was returned for depot {dep}\b", txt) or re.search(rf"Encountered 40[13] for depot manifest {dep}\b", txt):
            return (f"Steam не отдал манифест {man} депота {dep}. Скорее всего этот ID не от депота {dep} "
                    f"или не от того обновления — проверь, что число взято со страницы depot/{dep}. "
                    "Ещё вариант: Valve закрыла скачивание этой старой версии.")
        if re.search(rf"Encountered 404 for depot manifest {dep}\b", txt):
            return f"Манифест {man} для депота {dep} не найден — проверь ID."
        return f"Не удалось скачать манифест {man} депота {dep} — подробности в логе."
    m = re.search(r"Depot (\d+) is not available from this account", txt)
    if m:
        return f"У этого аккаунта Steam нет доступа к депоту {m.group(1)} (нужен доступ к Deadlock)."
    m = re.search(r"Encountered (\d+) for chunk", txt)
    if m:
        return f"Steam вернул ошибку {m.group(1)} при загрузке файлов — попробуй «Докачать» чуть позже."
    if "Could not connect to Steam" in txt:
        return "Не удалось подключиться к Steam — проверь интернет и попробуй снова."
    return None


class Job:
    def __init__(self, kind, title):
        self.id = int(time.time() * 1000)
        self.kind, self.title = kind, title
        self.status = "running"          # running | login | done | failed | cancelled
        self.phase, self.step, self.steps = "", 1, 1
        self.percent = None
        self.log = collections.deque(maxlen=300)
        self.qr = None
        self.error = self.result = None
        self.proc = None
        self.cancelled = False
        self.started, self.finished = time.time(), None

    def to_dict(self):
        return {"id": self.id, "kind": self.kind, "title": self.title, "status": self.status, "phase": self.phase,
                "step": self.step, "steps": self.steps, "percent": self.percent, "log": list(self.log)[-60:],
                "qr": self.qr, "error": self.error, "result": self.result,
                "elapsed": int((self.finished or time.time()) - self.started)}

    def say(self, text):
        self.log.append(text)

    def check(self):
        if self.cancelled:
            raise Cancelled()


_JOB = [None]


def current():
    return _JOB[0].to_dict() if _JOB[0] else None


def busy():
    j = _JOB[0]
    return bool(j and j.status in ("running", "login"))


def start(job, fn, *args):
    if busy():
        raise RuntimeError("Уже идёт другая операция — дождись её или отмени.")
    _JOB[0] = job

    def run():
        try:
            fn(job, *args)
            if job.status in ("running", "login"):
                job.status = "done"
                job.percent = 100
        except Cancelled:
            job.status = "cancelled"
        except Exception as e:  # noqa: BLE001
            job.status = "failed"
            job.error = job.error or str(e)
            job.say(traceback.format_exc().splitlines()[-1])
        finally:
            job.qr = None
            job.proc = None
            job.finished = time.time()
            try:
                os.makedirs(core.CACHE_DIR, exist_ok=True)
                with open(os.path.join(core.CACHE_DIR, "last_job.log"), "w", encoding="utf-8") as f:
                    f.write(f"{job.title} — {job.status}\n{job.error or ''}\n\n" + "\n".join(job.log))
                if job.result and job.result.get("path") and os.path.isdir(job.result["path"]):
                    with open(os.path.join(job.result["path"], "oldreplays_download.log"), "a", encoding="utf-8") as f:
                        f.write(time.strftime("\n=== %Y-%m-%d %H:%M:%S ") + job.status + "\n" + "\n".join(job.log) + "\n")
            except OSError:
                pass
            if job.status != "done" and getattr(job, "on_fail", None):
                try:
                    job.on_fail()
                except Exception:  # noqa: BLE001
                    pass
    threading.Thread(target=run, daemon=True).start()
    return job


def cancel():
    j = _JOB[0]
    if j and j.status in ("running", "login"):
        j.cancelled = True
        if j.proc and j.proc.poll() is None:
            try:
                j.proc.kill()
            except OSError:
                pass


def dismiss():
    if not busy():
        _JOB[0] = None


# ---------------------------------------------------------------- DepotDownloader

def _decode(b):
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp437", "replace")   # на Windows без консоли .NET может писать в OEM-кодировке


def _qr_matrix(lines):
    rows = []
    for ln in lines:
        rows.append([1 if "█" in ln[i:i + 2] else 0 for i in range(0, len(ln), 2)])
    return rows


def run_dd(job, cfg, extra, retry=True, attempt=1):
    dd = core.find_dd(cfg)
    if not dd:
        raise RuntimeError("DepotDownloader не установлен — нажми «Установить» на главной.")
    acc = cfg.get("steam_account") or ""
    auth = ["-username", acc, "-remember-password"] if acc else ["-qr", "-remember-password"]
    cmd = [dd, "-app", str(core.APP_ID)] + auth + extra
    run_start = len(job.log)
    job.say("> DepotDownloader " + " ".join(auth + extra))
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.PIPE,
                            creationflags=NO_WINDOW, cwd=os.path.dirname(dd))
    job.proc = proc
    buf, qr, in_qr = b"", [], False
    ok, need_login, errors, depot_i = False, False, [], 0
    n_depots = 1
    if "-depot" in extra:
        i = extra.index("-depot") + 1
        n_depots = 0
        while i < len(extra) and not str(extra[i]).startswith("-"):
            n_depots, i = n_depots + 1, i + 1

    def handle(line):
        nonlocal in_qr, qr, ok, depot_i
        if "sign in with this QR code" in line:
            in_qr, qr = True, []
            job.status, job.phase = "login", "Вход в Steam: отсканируй QR-код в приложении Steam"
            return
        if in_qr:
            if line and QR_LINE.match(line):
                qr.append(line)
                job.qr = _qr_matrix(qr)
                return
            in_qr = False
        if "The QR code has changed" in line:
            return
        m = ACCOUNT.search(line)
        if m:
            name = m.group(1) or m.group(2)
            if name != cfg.get("steam_account"):
                cfg["steam_account"] = name
                core.save_json(core.CONFIG_PATH, cfg)
            job.qr, job.status = None, "running"
            job.phase = f"Вошёл как {name}"
        m = PCT.match(line)
        if m:
            job.percent = float(m.group(1))
            job.phase = f"Депот {depot_i}/{n_depots} · " + os.path.basename(m.group(2).strip())
            return  # проценты в лог не пишем — их тысячи
        if line.startswith("Downloading depot ") or line.startswith("Processing depot "):
            if line.startswith("Processing depot "):
                depot_i += 1
                job.percent = 0
            job.phase = f"Депот {depot_i}/{n_depots} · подготовка"
        if line.startswith("Validating "):
            job.phase = f"Депот {depot_i}/{n_depots} · проверяю уже скопированные файлы"
        if line.startswith("Total downloaded"):
            ok = True
        if any(h in line for h in ERR_HINTS):
            errors.append(line)
        if line.strip():
            job.say(line)

    while True:
        data = proc.stdout.read1(65536) if hasattr(proc.stdout, "read1") else proc.stdout.read(4096)
        if not data:
            break
        buf += data
        *done, buf = buf.split(b"\n")
        for raw in done:
            handle(ANSI.sub("", _decode(raw)).rstrip("\r"))
        tail = _decode(buf)
        # запрос пароля/кода без перевода строки: значит, сохранённый вход протух
        if "Enter account password" in tail or "STEAM GUARD" in tail.upper() or "2 factor" in tail:
            need_login = True
            proc.kill()
            break
        if job.cancelled:
            proc.kill()
            break
    rc = proc.wait()
    job.check()
    if need_login:
        cfg["steam_account"] = ""
        core.save_json(core.CONFIG_PATH, cfg)
        if retry:
            job.say("Сохранённый вход больше не действует — нужен новый QR.")
            return run_dd(job, cfg, extra, retry=False)
        raise RuntimeError("Steam просит войти заново. Запусти ещё раз — появится QR-код.")
    if rc != 0 or not ok:
        this_run = list(job.log)[run_start:]
        # связь со Steam оборвалась (частый сбой сразу после входа по QR) — повторяем, вход уже запомнен
        if attempt < 3 and any(c in ln for ln in this_run for c in CONN_LOST):
            job.say(f"Связь со Steam оборвалась — пробую ещё раз ({attempt + 1}/3)…")
            job.phase = "Связь со Steam оборвалась — повторяю"
            time.sleep(5)
            job.check()
            return run_dd(job, cfg, extra, retry, attempt + 1)
        raise RuntimeError(explain(this_run) or (errors[0] if errors else f"DepotDownloader завершился с кодом {rc}"))


# ---------------------------------------------------------------- задачи

def install_dd(job, cfg):
    """Скачивает официальную сборку DepotDownloader с GitHub (SteamRE/DepotDownloader, GPL-2.0) в tools/."""
    name = "DepotDownloader-windows-x64.zip" if core.IS_WIN else "DepotDownloader-linux-x64.zip"
    url = DD_LATEST + name
    job.phase = "Скачиваю DepotDownloader с GitHub"
    os.makedirs(core.TOOLS_DIR, exist_ok=True)
    tmp = os.path.join(core.TOOLS_DIR, name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "deadlock-old-replays"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        tag = "последняя версия"
        total, got = int(r.headers.get("Content-Length") or 0), 0
        while True:
            job.check()
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            if total:
                job.percent = 100.0 * got / total
            job.phase = f"Скачиваю {tag} · {got / 1048576:.1f} МБ"
    job.say(f"{tag}: {name}, {got} байт")
    dst = os.path.join(core.TOOLS_DIR, "DepotDownloader")
    shutil.rmtree(dst, ignore_errors=True)
    with zipfile.ZipFile(tmp) as z:
        z.extractall(dst)
    os.remove(tmp)
    if not core.IS_WIN:
        for n in os.listdir(dst):
            if n.startswith("DepotDownloader"):
                pth = os.path.join(dst, n)
                os.chmod(pth, os.stat(pth).st_mode | stat.S_IEXEC)
    ver = tag
    try:
        exe = core.find_dd({"depotdownloader": ""})
        out = subprocess.run([exe, "-V"], capture_output=True, timeout=20, creationflags=NO_WINDOW).stdout
        ver = _decode(out).splitlines()[0].split("+")[0].replace("DepotDownloader ", "")
    except Exception:  # noqa: BLE001
        pass
    job.result = {"version": ver}
    job.phase = f"DepotDownloader {ver} установлен"


def check_dir(cfg):
    return os.path.join(cfg["builds_dir"], "_check")


def check_manifests(job, cfg, manifests):
    d = check_dir(cfg)
    os.makedirs(d, exist_ok=True)
    inf = os.path.join(d, "game", "citadel", "steam.inf")
    if os.path.exists(inf):
        os.remove(inf)
    fl = os.path.join(d, "filelist.txt")
    with open(fl, "w", encoding="utf-8") as f:
        f.write("regex:.*steam\\.inf$\n")
    deps = [k for k, v in manifests.items() if v]
    job.phase = "Скачиваю только steam.inf (пару КБ)"
    run_dd(job, cfg, ["-depot", *deps, "-manifest", *[manifests[k] for k in deps], "-filelist", fl, "-dir", d])
    if not os.path.isfile(inf):
        raise RuntimeError("steam.inf не найден в этих манифестах")
    info = core.read_steam_inf(inf)
    job.result = {"ver": info.get("ClientVersion", ""), "date": info.get("VersionDate", "")}
    job.phase = f"Это версия v{job.result['ver']} от {job.result['date']}"


def download_build(job, cfg, p):
    manifests = {k: str(v).strip() for k, v in p["manifests"].items() if str(v).strip()}
    if len(manifests) != len(core.DEPOTS) or not all(v.isdigit() for v in manifests.values()):
        raise RuntimeError("Нужны ID всех трёх депотов (только цифры).")
    name = re.sub(r"[^\w.-]", "_", p.get("name") or "build_old")
    dst = os.path.join(cfg["builds_dir"], name)
    light, maps, langs = bool(p.get("light", True)), p.get("maps") or [], cfg.get("langs") or ["russian"]
    src = cfg["deadlock_dir"]
    # основа копируется, пока не скопирована целиком (при докачке — только недостающие файлы)
    seed = bool(p.get("seed", True)) and src and os.path.isdir(src) and not os.path.exists(os.path.join(dst, SEED_MARK))
    if seed and core.game_running():
        raise RuntimeError("Закрой Deadlock — иначе копирование упрётся в занятые файлы.")
    os.makedirs(dst, exist_ok=True)
    for m in (core.DONE_MARK, core.FAIL_MARK):
        if os.path.exists(os.path.join(dst, m)):
            os.remove(os.path.join(dst, m))
    core.save_json(os.path.join(dst, "oldreplays_manifests.json"),
                   {"manifests": manifests, "mode": "light" if light else "full", "maps": maps if light else [],
                    "langs": langs if light else [], "started": time.time(), "era": p.get("era"),
                    "expect_ver": p.get("ver")})

    def fail_mark():
        with open(os.path.join(dst, core.FAIL_MARK), "w", encoding="utf-8") as f:
            f.write(job.error or ("Отменено" if job.status == "cancelled" else "Ошибка"))
    job.on_fail = fail_mark
    job.steps = 2 if seed else 1
    job.result = {"name": name, "path": dst}

    if seed:
        job.step, job.percent = 1, 0
        job.phase = "Копирую основу из текущей игры (без модов, реплеев и дампов)"
        est = core.estimate(src, light, maps, langs) or 1
        xd, xf = core.seed_excludes(src, light, maps, langs)
        # /XC /XN /XO — не трогать уже лежащие файлы (их мог обновить DepotDownloader): докопировать только недостающее
        cmd = ["robocopy", src, dst, "/E", "/XJ", "/XC", "/XN", "/XO", "/MT:16", "/R:2", "/W:2", "/NP", "/NFL", "/NDL",
               "/NJH", "/NJS", "/XD", *xd, "/XF", *xf]
        if core.IS_WIN:
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        else:  # для тестов вне Windows
            proc = subprocess.Popen(["cp", "-r", "--no-dereference", src + "/.", dst])
        job.proc = proc
        while proc.poll() is None:
            job.check()
            size = core.folder_size(dst)
            job.percent = min(99.0, 100.0 * size / est)
            job.phase = f"Копирую основу · {size / 1073741824:.1f} из ~{est / 1073741824:.1f} ГБ"
            time.sleep(2)
        job.check()
        if core.IS_WIN and proc.returncode >= 8:
            raise RuntimeError(f"robocopy завершился с ошибкой {proc.returncode}")
        with open(os.path.join(dst, SEED_MARK), "w") as f:
            f.write("ok")
        job.say("Основа скопирована.")

    job.step, job.percent = job.steps, 0
    job.phase = "Подключаюсь к Steam"
    extra = ["-depot", *manifests.keys(), "-manifest", *manifests.values(), "-dir", dst]
    if light:
        fl = os.path.join(dst, "oldreplays_filelist.txt")
        with open(fl, "w", encoding="utf-8") as f:
            f.write("regex:" + core.light_regex(maps, langs) + "\n")
        extra += ["-filelist", fl]
    run_dd(job, cfg, extra)

    with open(os.path.join(dst, core.DONE_MARK), "w") as f:
        f.write("ok")
    ver = core.game_version(dst).get("ClientVersion", "")
    job.result["ver"] = ver
    if ver and ver not in core.load_catalog():
        core.save_user_catalog_entry(ver, {"name": "добавлен тобой", "date": time.strftime("%d.%m.%Y"),
                                           "era": p.get("era"), "manifests": manifests})
    want = str(p.get("ver") or "")
    if want and ver and ver != want:
        job.result["warn"] = f"Ожидалась версия v{want}, а скачалась v{ver} — проверь ID манифестов в каталоге."
        job.say(job.result["warn"])
    job.phase = f"Готово: {name} · v{ver or '?'}"
