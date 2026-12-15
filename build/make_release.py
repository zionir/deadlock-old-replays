"""Собирает релизный архив для Windows: встроенный Python + программа. Ничего компилировать не нужно.

    python build/make_release.py --version v1.0.0

Результат: dist/DeadlockOldReplays-<версия>-win64.zip
"""

import argparse
import io
import os
import shutil
import urllib.request
import zipfile

PY_VER = "3.12.10"   # последний релиз 3.12 со сборкой embeddable для Windows
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
NAME = "DeadlockOldReplays"
INCLUDE = ["app", "data", "Start.bat", "README.md", "LICENSE", "THIRD_PARTY.md"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="dev")
    ap.add_argument("--python-zip", help="локальный python-*-embed-amd64.zip вместо скачивания")
    a = ap.parse_args()
    ver = a.version.lstrip("v")

    out = os.path.join(DIST, NAME)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)

    # 1. программа
    for item in INCLUDE:
        src = os.path.join(ROOT, item)
        dst = os.path.join(out, item)
        if os.path.isdir(src):
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        else:
            shutil.copy2(src, dst)
    with open(os.path.join(out, "app", "VERSION"), "w", encoding="utf-8") as f:
        f.write(ver)

    # 2. встроенный Python
    if a.python_zip:
        data = open(a.python_zip, "rb").read()
    else:
        url = f"https://www.python.org/ftp/python/{PY_VER}/python-{PY_VER}-embed-amd64.zip"
        print("download", url)
        data = urllib.request.urlopen(url, timeout=120).read()
    pydir = os.path.join(out, "python")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        z.extractall(pydir)
    # ._pth задаёт sys.path встроенного Python: добавляем папку программы
    pth = next(f for f in os.listdir(pydir) if f.endswith("._pth"))
    with open(os.path.join(pydir, pth), "a", encoding="utf-8") as f:
        f.write("\n../app\n")

    # 3. архив
    zpath = os.path.join(DIST, f"{NAME}-v{ver}-win64.zip")
    if os.path.exists(zpath):
        os.remove(zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for base, _, files in os.walk(out):
            for fn in files:
                full = os.path.join(base, fn)
                z.write(full, os.path.relpath(full, DIST))
    print("ok", zpath, os.path.getsize(zpath) // 1024, "KB")


if __name__ == "__main__":
    main()
