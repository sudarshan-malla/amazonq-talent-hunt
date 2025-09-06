@echo off
echo Installing Mock Interview Assistant...

python -m venv .venv
call .venv\Scripts\activate.bat
pip install --upgrade pip
pip install -r requirements.txt
python -m spacy download en_core_web_sm

echo.
echo Setup complete! Run:
echo   .venv\Scripts\activate.bat
echo   uvicorn app.main:app --reload
pause