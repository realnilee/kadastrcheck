@echo off
rem Double-click to start everything. Arguments are passed through: start-all.cmd -Only new
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-all.ps1" %*
