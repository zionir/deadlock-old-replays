"""Deadlock Old Replays — локальный сервер + окно (Edge/Chrome в режиме приложения).

Сервер слушает только 127.0.0.1, каждый запрос к API должен нести секретный токен из адреса окна,
а заголовок Host проверяется — посторонние сайты не могут ничего запустить, скачать или удалить.
"""

import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import core
import jobs

def _version():
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "dev"


VERSION = _version()
TOKEN = secrets.token_urlsafe(24)
UI_PATH = os.path.join(core.HERE, "ui.html")
LOG_PATH = os.path.join(core.ROOT, "oldreplays.log")
LOCK = threading.Lock()
CFG = core.load_config()
CATALOG = [core.load_catalog(CFG)]
SIZES, ESTIMATES = {}, {}
LAST_PING = [time.time()]
BYE = [0.0]          # когда окно сообщило, что закрывается
IDLE_LIMIT = 15 * 60  # без сигналов от окна столько секунд — выключаемся (свёрнутое окно шлёт их редко)


def log(msg):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def background():
    # свежий каталог манифестов с GitHub (если репозиторий доступен)
    try:
        CATALOG[0] = core.load_catalog(CFG, remote=True)
        core.fetch_remote(CFG, "eras.json")
        core.fetch_remote(CFG, "versions.json")
    except Exception:  # noqa: BLE001
        log(traceback.format_exc())
    while True:
        try:
            for b in core.scan_builds(CFG):
                if not b["current"] and (b.get("downloading") or b["path"] not in SIZES):
                    SIZES[b["path"]] = core.folder_size(b["path"])
        except Exception:  # noqa: BLE001
            log(traceback.format_exc())
        time.sleep(4)


PS_PICK = {
    "dir": "Add-Type -AssemblyName System.Windows.Forms;$d=New-Object System.Windows.Forms.FolderBrowserDialog;"
           "if($d.ShowDialog() -eq 'OK'){$d.SelectedPath}",
    "exe": "Add-Type -AssemblyName System.Windows.Forms;$d=New-Object System.Windows.Forms.OpenFileDialog;"
           "$d.Filter='exe|*.exe';if($d.ShowDialog() -eq 'OK'){$d.FileName}",
    "dem": "Add-Type -AssemblyName System.Windows.Forms;$d=New-Object System.Windows.Forms.OpenFileDialog;"
           "$d.Filter='Deadlock replay|*.dem';$d.Multiselect=$true;if($d.ShowDialog() -eq 'OK'){$d.FileNames -join \"`n\"}",
}


def pick(kind):
    """Системный диалог Windows через PowerShell (во встроенном Python нет tkinter)."""
    if not core.IS_WIN:
        return []
    out = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command",
                          "[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + PS_PICK[kind]],
                         capture_output=True, creationflags=jobs.NO_WINDOW).stdout.decode("utf-8", "replace")
    return [os.path.normpath(p.strip()) for p in out.splitlines() if p.strip()]


def known_build(path):
    return next((b for b in core.scan_builds(CFG) if os.path.normcase(b["path"]) == os.path.normcase(path)), None)


def known_replay(path):
    return any(os.path.normcase(p) == os.path.normcase(path) for p in core.replay_paths(CFG))


def full_state():
    st = core.state(CFG, CATALOG[0])
    job = jobs.current()
    active = job and job["status"] in ("running", "login") and job["kind"] == "download" and (job.get("result") or {}).get("path")
    for b in st["builds"]:
        b["size"] = SIZES.get(b["path"])
        # «качается», но никакая загрузка не идёт — значит, программу закрывали посреди скачивания
        if b.get("downloading") and not (active and os.path.normcase(active) == os.path.normcase(b["path"])):
            b["downloading"], b["interrupted"] = False, True
        if b.get("failed"):
            b["interrupted"] = True
    st["job"] = job
    st["version"] = VERSION
    st["account"] = CFG.get("steam_account") or ""
    return st


def api(path, body):
    if path == "/api/ping":
        LAST_PING[0] = time.time()
        BYE[0] = 0.0
        return {"ok": True}
    if path == "/api/state":
        return full_state()
    if path == "/api/job":
        return {"job": jobs.current()}
    if path == "/api/job/cancel":
        jobs.cancel()
        return {"job": jobs.current()}
    if path == "/api/job/dismiss":
        jobs.dismiss()
        return full_state()
    if path == "/api/config":
        for k in ("deadlock_dir", "builds_dir", "depotdownloader", "langs", "repo", "old_appid"):
            if k in body:
                CFG[k] = body[k].strip() if isinstance(body[k], str) else body[k]
        if body.get("forget_account"):
            CFG["steam_account"] = ""
        core.save_json(core.CONFIG_PATH, CFG)
        ESTIMATES.clear()
        return full_state()
    if path == "/api/pick":
        paths = pick(body.get("kind", "dir"))
        if body.get("kind") == "dem" and paths:
            CFG["extra_replays"] = list(dict.fromkeys(CFG.get("extra_replays", []) + paths))
            core.save_json(core.CONFIG_PATH, CFG)
        return {"paths": paths}
    if path == "/api/play":
        rp = body.get("replay", "")
        if not known_replay(rp):
            raise RuntimeError("Неизвестный реплей.")
        b = known_build(body.get("build", ""))
        if not b or b.get("downloading"):
            raise RuntimeError("Этот билд ещё не готов.")
        return core.play(CFG, rp, b["path"])
    if path == "/api/open_url":
        url = str(body.get("url", ""))
        if not url.startswith(("https://steamdb.info/", "https://github.com/", "https://store.steampowered.com/")):
            raise RuntimeError("Эту ссылку открыть нельзя.")
        if core.IS_WIN:
            os.startfile(url)          # браузер по умолчанию
        else:
            import webbrowser
            webbrowser.open(url)
        return {"ok": True}
    if path == "/api/open":
        b = known_build(body.get("path", ""))
        if b and core.IS_WIN:
            os.startfile(b["path"])
        return {"ok": bool(b)}
    if path == "/api/delete":
        if jobs.busy():
            raise RuntimeError("Сначала дождись окончания текущей операции.")
        core.delete_build(CFG, body.get("path", ""))
        SIZES.pop(body.get("path", ""), None)
        return full_state()
    if path == "/api/install_dd":
        jobs.start(jobs.Job("install", "Установка DepotDownloader"), jobs.install_dd, CFG)
        return full_state()
    if path == "/api/check":
        jobs.start(jobs.Job("check", "Проверка манифеста"), jobs.check_manifests, CFG,
                   {k: str(v).strip() for k, v in body.get("manifests", {}).items() if str(v).strip().isdigit()})
        return full_state()
    if path == "/api/download":
        ver = str(body.get("ver") or "")
        same = [b for b in core.scan_builds(CFG) if not b["current"] and (
            b["label"] == (body.get("name") or "") or (ver and (b.get("expect_ver") == ver or b["ver"] == ver)))]
        for b in same:
            if b.get("complete") and (not ver or b["ver"] == ver):
                raise RuntimeError(f"Билд v{b['ver']} уже скачан: «{b['label']}». Вторая копия не нужна.")
        if same:   # есть недокачанный — продолжаем его (с актуальными ID), а не копируем игру заново
            return api("/api/resume", {"path": same[0]["path"], "manifests": body.get("manifests")})
        if not os.path.isdir(os.path.dirname(os.path.abspath(CFG["builds_dir"]))):
            raise RuntimeError("Папка для билдов недоступна — проверь настройки.")
        os.makedirs(CFG["builds_dir"], exist_ok=True)
        title = f"Скачивание {body.get('name') or 'билда'}"
        jobs.start(jobs.Job("download", title), jobs.download_build, CFG, body)
        return full_state()
    if path == "/api/resume":
        b = known_build(body.get("path", ""))
        if not b:
            raise RuntimeError("Неизвестный билд.")
        meta = core.load_json(os.path.join(b["path"], "oldreplays_manifests.json"), {})
        p = {"manifests": body.get("manifests") or meta.get("manifests", {}), "name": b["label"],
             "light": meta.get("mode") != "full",
             "maps": meta.get("maps"), "era": meta.get("era"), "ver": meta.get("expect_ver"), "resume": True}
        jobs.start(jobs.Job("download", f"Докачка {b['label']}"), jobs.download_build, CFG, p)
        return full_state()
    if path == "/api/estimate":
        key = (bool(body.get("light")), tuple(sorted(body.get("maps") or [])))
        if key not in ESTIMATES:
            ESTIMATES[key] = core.estimate(CFG["deadlock_dir"], key[0], list(key[1]), CFG.get("langs") or ["russian"])
        free = None
        try:
            bd = CFG["builds_dir"] if os.path.isdir(CFG["builds_dir"]) else os.path.dirname(CFG["builds_dir"])
            free = shutil.disk_usage(bd).free
        except OSError:
            pass
        return {"bytes": ESTIMATES[key], "free": free}
    raise RuntimeError("Нет такого метода")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, data, ctype="application/json; charset=utf-8"):
        raw = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def _host_ok(self):
        return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden"})
        if self.path.split("?")[0] in ("/", "/index.html"):
            with open(UI_PATH, "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8")
        if self.path.startswith("/api/"):
            return self._api()
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden"})
        if self.path.startswith("/api/bye?"):
            if secrets.compare_digest(self.path.split("t=", 1)[-1], TOKEN):
                BYE[0] = time.time()
            return self._send(200, {"ok": True})
        self._api()

    def _api(self):
        if not secrets.compare_digest(self.headers.get("X-Token") or "", TOKEN):
            return self._send(403, {"error": "bad token"})
        body = {}
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            try:
                body = json.loads(self.rfile.read(n).decode("utf-8"))
            except ValueError:
                return self._send(400, {"error": "bad json"})
        path = self.path.split("?")[0]
        try:
            if path == "/api/pick":       # диалог может висеть долго — без общей блокировки
                res = api(path, body)
            else:
                with LOCK:
                    res = api(path, body)
            self._send(200, res)
        except RuntimeError as e:
            self._send(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            log(traceback.format_exc())
            self._send(500, {"error": f"{type(e).__name__}: {e}"})


def find_browser():
    cands = []
    for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""),
                 os.environ.get("LOCALAPPDATA", "")):
        if base:
            cands += [os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                      os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")]
    cands += [shutil.which(n) or "" for n in ("msedge", "chrome", "google-chrome", "chromium")]
    return next((c for c in cands if c and os.path.isfile(c)), None)


INSTANCE = os.path.join(core.ROOT, "cache", "instance.json")


def existing_instance():
    """Если программа уже запущена — вернуть её адрес, чтобы открыть окно, а не второй сервер."""
    import urllib.request
    inst = core.load_json(INSTANCE, None)
    if not inst:
        return None
    try:
        req = urllib.request.Request(inst["api"] + "/api/ping", data=b"{}", method="POST",
                                     headers={"X-Token": inst["token"], "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=2) as r:
            return inst["url"] if r.status == 200 else None
    except Exception:  # noqa: BLE001
        return None


def open_window(url):
    browser = find_browser()
    if browser:
        prof = os.path.join(core.ROOT, "cache", "window")
        return subprocess.Popen([browser, f"--app={url}", "--window-size=1480,920", f"--user-data-dir={prof}",
                                 "--no-first-run", "--no-default-browser-check", "--disable-features=Translate"])
    import webbrowser
    webbrowser.open(url)
    return None


def main():
    if "--no-window" not in sys.argv:
        url = existing_instance()
        if url:
            open_window(url)
            return
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    api_base = f"http://127.0.0.1:{srv.server_address[1]}"
    url = f"{api_base}/#t={TOKEN}"
    os.makedirs(os.path.dirname(INSTANCE), exist_ok=True)
    core.save_json(INSTANCE, {"url": url, "api": api_base, "token": TOKEN})
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=background, daemon=True).start()
    if "--no-window" in sys.argv:
        print(url, flush=True)
        while True:
            time.sleep(1)
    proc = open_window(url)
    if proc:
        proc.wait()
    # Edge иногда сразу отдаёт окно своему фоновому процессу, поэтому по процессу судить нельзя.
    # Выключаемся, только если окно само сказало «закрываюсь» (и не вернулось за 10 с)
    # или очень долго молчит. Пока идёт загрузка — не выключаемся никогда.
    LAST_PING[0] = max(LAST_PING[0], time.time())
    while True:
        time.sleep(3)
        if jobs.busy():
            continue
        if BYE[0] and time.time() - BYE[0] > 10 and LAST_PING[0] < BYE[0]:
            break
        if time.time() - LAST_PING[0] > IDLE_LIMIT:
            break


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        log(traceback.format_exc())
        raise
