@echo off
title SailabDesk website
cd /d "%~dp0"
echo Starting the website. Your browser will open in a few seconds.
echo Keep this window open while you use it. Close it to stop the website.
start "" /b cmd /c "curl -s -o nul --retry 60 --retry-delay 1 --retry-connrefused http://127.0.0.1:8000/ && start http://127.0.0.1:8000/"
uv run python scripts/run_all.py --serve
pause
