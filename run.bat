@echo off
echo Starting Mock Interview Assistant...

if not exist .venv (
    echo Virtual environment not found. Running setup...
    call install.bat
)

call .venv\Scripts\activate.bat
echo Starting server at http://127.0.0.1:8000
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000