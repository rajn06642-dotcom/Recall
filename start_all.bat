@echo off
title Knowledge Plus (Recall) Launcher
start "Knowledge Plus Backend" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0start_backend.ps1"
start "Knowledge Plus Frontend" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0start_frontend.ps1"
