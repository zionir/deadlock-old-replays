<div align="center">

# Deadlock · Old Replays

**Смотри старые реплеи Deadlock, которые игра больше не открывает.**<br>
**Watch old Deadlock replays the current game can't open anymore.**

**🇷🇺 Русский** · [🇬🇧 English](#english)

### [⬇️ СКАЧАТЬ ПРОГРАММУ / DOWNLOAD](../../releases/latest)

Нужен файл **`DeadlockOldReplays-vX.Y.Z-win64.zip`** из раздела *Assets*.<br>
⚠️ Не нажимай зелёную кнопку **Code → Download ZIP** — там исходный код, а не программа.

Windows 10 / 11 · ничего устанавливать не нужно · неофициальная программа

![Архив реплеев](docs/screenshot-archive.png)

</div>

---

## Что это и зачем

После каждого крупного обновления Deadlock перестаёт открывать реплеи, записанные до него. Посмотреть их можно только в той версии игры, на которой они были сыграны.

Программа делает это за тебя:

1. Находит твои реплеи и определяет, на какой версии игры каждый сыгран.
2. Сама подбирает нужную старую версию игры и скачивает её **с официального Steam под твоим аккаунтом**.
3. Запускает реплей в этой версии одной кнопкой.

Старые версии хранятся отдельно — твоя основная игра в Steam не меняется.

## Что понадобится

| | |
|---|---|
| **Windows 10 или 11** | На Windows 7/8 не работает |
| **Аккаунт Steam с доступом к Deadlock** | Тот же, на котором ты играешь |
| **Приложение Steam на телефоне** | Для входа по QR-коду — пароль вводить не нужно |
| **~37 ГБ свободного места** | На каждую старую версию игры (одна версия открывает целую «эпоху» реплеев) |
| **Установленный Deadlock** | Из него копируется основа, чтобы не качать всё заново |

Python, .NET и прочее ставить **не нужно** — всё уже внутри архива.

## Как начать — по шагам

**1. Скачай и распакуй**
- Открой [страницу последнего релиза](../../releases/latest) и скачай `DeadlockOldReplays-vX.Y.Z-win64.zip`.
- Распакуй архив в любую папку (правой кнопкой → «Извлечь всё»). Не запускай программу прямо из архива.

**2. Запусти**
- Открой папку и дважды кликни **`Start.bat`**. Откроется окно программы.
- Если Windows покажет предупреждение («Windows защитила ваш компьютер» или «Не удаётся проверить издателя») — нажми **«Подробнее» → «Выполнить в любом случае»** или **«Запустить»**. Так Windows реагирует на любые файлы из интернета без цифровой подписи.

**3. Установи DepotDownloader**
- В программе нажми **«Установить»** на жёлтой плашке. Программа сама скачает [DepotDownloader](https://github.com/SteamRE/DepotDownloader) — открытую утилиту, которая качает файлы игр со Steam.

**4. Скачай нужную версию игры**
- Во вкладке **«Архив»** вверху — карточки эпох. На эпохе с пометкой «нет билда» нажми **«↓ Скачать»**.
- Или открой вкладку **«Загрузка»** — там раздел **«Автоподбор»** сам покажет, чего не хватает твоим реплеям.

**5. Войди в Steam по QR-коду** (только в первый раз)
- Появится QR-код. Открой **приложение Steam на телефоне** → внизу значок **щита (Steam Guard)** → значок **QR** → наведи камеру и подтверди.
- Пароль нигде не вводится. Вход запоминается — в следующий раз QR не понадобится.

**6. Дождись загрузки**
- Прогресс — в окошке справа внизу. Это может занять 15–40 минут — зависит от интернета и диска.
- Окно можно свернуть: загрузка продолжится.

**7. Смотри**
- Выбери матч → **▶ Смотреть**. Игра запустится сразу с реплеем.
- Если реплей не начался сам — в игре нажми **`F7`**, затем **`Ctrl+V`** и **Enter** (нужная команда уже скопирована).

![Вход по QR](docs/screenshot-qr.png)

## Эпохи

Реплей открывается любой версией игры **своей эпохи** — поэтому на эпоху хватает одной загрузки.

| Эпоха | Период | Версии игры |
|---|---|---|
| 4 линии · ранний доступ | до 25.02.2025 | до 5495 |
| 3 линии | 25.02.2025 – 22.01.2026 | 5496–6126 |
| Old Gods, New Blood | 22.01.2026 – 29.09.2026 | 6127–6710 |
| City Never Sleeps | с 29.09.2026 | 6711+ (обычно открывается текущей игрой) |

## Безопасность

- 🔒 **Пароль Steam программа не спрашивает и не видит.** Вход — только по QR-коду, подтверждаешь его ты в своём телефоне.
- **Файлы игры не раздаются.** Каждый скачивает их сам с официальных серверов Steam под своим аккаунтом.
- **Открытый код.** Готовый архив собирается скриптом `build/make_release.py` прямо из этого репозитория. Контрольная сумма SHA-256 архива показана на странице релиза.
- Программа работает только на твоём компьютере (адрес `127.0.0.1`) и защищена случайным ключом — сайты в браузере до неё не достучатся.
- Старая версия игры запускается с `-insecure` — **из неё только смотри реплеи, в матчмейкинг не заходи.**

## Если что-то пошло не так

| Проблема | Что делать |
|---|---|
| Двойной клик по `Start.bat` пишет, что Python не найден | Ты скачал исходный код (зелёная кнопка Code). Скачай архив из [Releases](../../releases/latest). |
| «Программа не отвечает» | Закрой окно и снова запусти `Start.bat`. Скачанное никуда не денется. |
| Загрузка оборвалась / «не докачан» | Вкладка **«Билды»** → **«Докачать»**. Игра заново не копируется — докачиваются только недостающие файлы. |
| «Связь со Steam оборвалась» | Подожди пару минут и нажми **«Докачать»** — вход уже запомнен. |
| Реплей не запускается в старой версии | **Настройки → «Запуск старых билдов» → «Как Deadlock»**. |
| Steam вылетает при запуске реплея | Проверь, что в настройках стоит **«Отдельно от Deadlock»** (по умолчанию). |
| Не хватает места на диске | **Настройки → «Папка билдов»** — выбери диск, где есть место. Лучше тот же, где стоит игра. |
| Антивирус (например, Dr.Web) блокирует запись | Добавь папку программы и папку билдов в исключения антивируса. |
| Нужно удалить старую версию игры | Вкладка **«Билды»** → **«Удалить»**. |

Окно с подробным логом последней загрузки — кнопка **«Лог»** в окошке загрузки. Файл лога — `cache/last_job.log` в папке программы. Если пишешь об ошибке в [Issues](../../issues) — приложи его.

## Важно знать

- Программа **неофициальная** и с Valve не связана. Deadlock — товарный знак Valve Corporation. Используешь на свой риск.
- Valve может в любой момент запретить скачивание старых версий игры — тогда загрузка перестанет работать.
- Границы эпох примерные. Если реплей не открылся в своей эпохе — напиши в [Issues](../../issues), разделим эпоху точнее.

---

<a id="english"></a>

## 🇬🇧 English

[🇷🇺 Русский — наверх](#deadlock--old-replays)

### What is this

After every major Deadlock update, the game stops opening replays recorded before it. They can only be watched in the game version they were played on.

This app does it for you:

1. Finds your replays and detects which game version each one was played on.
2. Picks the matching old game version and downloads it **from official Steam servers using your own account**.
3. Launches the replay in that version with one click.

Old versions are stored separately — your main Deadlock install in Steam is not touched.

### What you need

| | |
|---|---|
| **Windows 10 or 11** | Windows 7/8 are not supported |
| **A Steam account that owns Deadlock** | The one you play on |
| **Steam app on your phone** | For QR login — no password is ever typed |
| **~37 GB of free space** | Per old game version (one version opens a whole replay "era") |
| **Deadlock installed** | The app copies the base files from it so you don't download everything again |

You **don't** need to install Python, .NET or anything else — everything is inside the archive.

### Getting started

**1. Download and unzip**
- Open the [latest release](../../releases/latest) and download `DeadlockOldReplays-vX.Y.Z-win64.zip` from *Assets*.
- ⚠️ Don't use the green **Code → Download ZIP** button — that's the source code, not the app.
- Unzip it into any folder (right-click → "Extract All"). Don't run the app from inside the zip.

**2. Run it**
- Double-click **`Start.bat`** in the folder. The app window opens.
- If Windows shows a warning ("Windows protected your PC" or "Unknown publisher"), click **"More info" → "Run anyway"**. Windows does this for any unsigned file downloaded from the internet.

**3. Install DepotDownloader**
- Click **"Install"** («Установить») on the yellow banner. The app downloads [DepotDownloader](https://github.com/SteamRE/DepotDownloader), an open-source tool that downloads game files from Steam.

**4. Download the game version you need**
- The **Archive** («Архив») tab shows era cards at the top. On an era marked "no build", click **"↓ Download"** («↓ Скачать»).
- Or open the **Download** («Загрузка») tab — the **Auto-pick** («Автоподбор») section shows what your replays are missing.

**5. Log in to Steam with a QR code** (first time only)
- A QR code appears. Open the **Steam app on your phone** → the **shield icon (Steam Guard)** at the bottom → the **QR icon** → point the camera and confirm.
- No password is entered anywhere. The login is remembered, so next time you won't need the QR code.

**6. Wait for the download**
- Progress is shown in the panel at the bottom right. It can take 15–40 minutes depending on your internet and disk.
- You can minimize the window — the download keeps going.

**7. Watch**
- Pick a match → **▶ Watch** («▶ Смотреть»). The game starts straight into the replay.
- If the replay doesn't start by itself, press **`F7`** in the game, then **`Ctrl+V`** and **Enter** (the command is already copied).

> The app's interface is currently in Russian. Button names above are translated, with the Russian label in brackets so you can find them.

### Eras

A replay opens in any game version **from its era**, so one download per era is enough.

| Era | Period | Game versions |
|---|---|---|
| 4 lanes · early access | before 25 Feb 2025 | up to 5495 |
| 3 lanes | 25 Feb 2025 – 22 Jan 2026 | 5496–6126 |
| Old Gods, New Blood | 22 Jan 2026 – 29 Sep 2026 | 6127–6710 |
| City Never Sleeps | from 29 Sep 2026 | 6711+ (usually opens in the current game) |

### Safety

- 🔒 **The app never asks for or sees your Steam password.** Login is by QR code only, and you confirm it on your own phone.
- **No game files are distributed.** Everyone downloads them from official Steam servers with their own account.
- **Open source.** The release archive is built by `build/make_release.py` straight from this repository. Its SHA-256 checksum is shown on the release page.
- The app only runs on your computer (`127.0.0.1`) and is protected by a random key, so websites in your browser can't reach it.
- Old game versions run with `-insecure` — **use them only to watch replays, don't join matchmaking.**

### Troubleshooting

| Problem | What to do |
|---|---|
| `Start.bat` says Python was not found | You downloaded the source code (green Code button). Download the archive from [Releases](../../releases/latest). |
| "The app is not responding" | Close the window and run `Start.bat` again. Your downloads are kept. |
| Download stopped / "not finished" | **Builds** («Билды») tab → **"Resume"** («Докачать»). The game isn't copied again — only missing files are downloaded. |
| "Connection to Steam was lost" | Wait a couple of minutes and click **"Resume"** — your login is remembered. |
| The replay doesn't start in the old version | **Settings → "Launch old builds" → "As Deadlock"** («Настройки → Запуск старых билдов → Как Deadlock»). |
| Steam crashes when a replay starts | Make sure Settings has **"Separate from Deadlock"** («Отдельно от Deadlock») selected (the default). |
| Not enough disk space | **Settings → "Builds folder"** («Настройки → Папка билдов») — pick a drive with free space, ideally the one where the game is installed. |
| Antivirus (e.g. Dr.Web) blocks writing | Add the app folder and the builds folder to your antivirus exclusions. |
| You want to delete an old game version | **Builds** tab → **"Delete"** («Удалить»). |

The **"Log"** («Лог») button in the download panel shows a detailed log of the last download. The log file is `cache/last_job.log` in the app folder — attach it if you report a bug in [Issues](../../issues).

### Good to know

- This app is **unofficial** and not affiliated with Valve. Deadlock is a trademark of Valve Corporation. Use at your own risk.
- Valve may stop allowing downloads of old game versions at any time — then downloading will stop working.
- Era boundaries are approximate. If a replay doesn't open in its era, open an [Issue](../../issues) and we'll split the era more precisely.

---

<details>
<summary><b>Для разработчиков / For developers</b></summary>

```
app/server.py           локальный сервер + окно (Edge/Chrome --app)
app/core.py             реплеи, билды, эпохи, запуск
app/jobs.py             DepotDownloader без окна: QR, прогресс, установка
app/demheader.py        чтение заголовка .dem (PBDEMS2) без зависимостей
app/ui.html             интерфейс
data/catalog.json       версия → ID манифестов трёх депотов (генерируется)
data/catalog.manual.json ручные записи для версий раньше октября 2026
data/versions.json      версия → дата выхода (генерируется)
data/eras.json          эпохи
build/update_catalog.py пересборка каталога из SteamTracking/GameTracking-Deadlock
build/make_release.py   сборка архива со встроенным Python
```

- **Каталог обновляется сам:** workflow `update-catalog.yml` раз в 6 часов берёт новые версии и ID манифестов из [SteamTracking/GameTracking-Deadlock](https://github.com/SteamTracking/GameTracking-Deadlock). Трекер хранит манифесты только с октября 2026 — более старые билды добавляются вручную в `data/catalog.manual.json` (Pull Request приветствуются).
- **Релиз:** `git tag vX.Y.Z && git push origin vX.Y.Z` — GitHub Actions соберёт архив со встроенным Python и опубликует релиз. Вручную: `python build/make_release.py`, архив появится в `dist/`.
- **Запуск из исходников:** `python app/server.py` (Python 3.10+, без внешних пакетов).

**EN:** the catalog of builds updates itself every 6 hours from [SteamTracking/GameTracking-Deadlock](https://github.com/SteamTracking/GameTracking-Deadlock) (manifests are only tracked since October 2026; older builds go into `data/catalog.manual.json` — PRs welcome). Release: push a `vX.Y.Z` tag, or run `python build/make_release.py` locally. Run from source: `python app/server.py` (Python 3.10+, no external packages).

Лицензия — MIT / License: MIT. Сторонние компоненты / Third-party components — [THIRD_PARTY.md](THIRD_PARTY.md).

</details>
