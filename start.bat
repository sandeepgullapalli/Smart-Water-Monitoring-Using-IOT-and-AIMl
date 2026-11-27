@echo off
title AquaSense AI - Industrial Water Monitoring System
echo ========================================================
echo Starting AquaSense AI Server on http://localhost:8000...
echo ========================================================
py -3.13 -m uvicorn app:app --host 0.0.0.0 --port 8000
pause
