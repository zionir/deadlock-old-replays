@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "python\pythonw.exe" (
  start "" "python\pythonw.exe" "app\server.py"
  exit /b
)
where pyw >nul 2>nul && (start "" pyw -3 "app\server.py" & exit /b)
where pythonw >nul 2>nul && (start "" pythonw "app\server.py" & exit /b)
echo.
echo   Не найден Python, а в этой папке нет встроенного (папки python).
echo.
echo   Похоже, ты скачал исходный код (зелёная кнопка Code -^> Download ZIP),
echo   а не саму программу. Скачай архив DeadlockOldReplays-...-win64.zip
echo   со страницы Releases — там всё уже внутри, ставить ничего не нужно.
echo.
echo   Сейчас откроется эта страница.
echo.
start "" "https://github.com/zionir/deadlock-old-replays/releases/latest"
pause
