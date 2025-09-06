@echo off
echo Mock Interview Assistant - Quick Start
echo =====================================

REM Install minimal requirements
pip install fastapi uvicorn httpx pydantic python-multipart

REM Try to install PDF support (optional)
pip install pdfminer.six python-docx 2>nul

echo.
echo Starting server...
echo Open: http://127.0.0.1:8000
echo.

python -m uvicorn app.complete:app --reload --host 127.0.0.1 --port 8000