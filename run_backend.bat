@echo off
echo Starting Backend Server...
"C:\Users\vande\AppData\Local\Programs\Python\Python312\python.exe" -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
pause
