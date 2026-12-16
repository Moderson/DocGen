@echo off
rem Запуск всех тестов одной командой: run_tests.bat
rem Нужно сначала создать окружение: py -3.11 -m venv .venv и pip install -r requirements.txt
if not exist .venv\Scripts\python.exe (
  echo Окружение не найдено. Создайте его: py -3.11 -m venv .venv
  exit /b 1
)
.venv\Scripts\python.exe -m pytest %*
