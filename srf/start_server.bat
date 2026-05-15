@echo off
cd C:\Users\Egamov_O\Desktop\srf
 
:: Virtual environment aktivlashtirish (agar bor bo'lsa)
:: call venv\Scripts\activate
 
:: Django serverni background da ishga tushirish
start "Django" cmd /k "python manage.py runserver 8000"
 
:: 3 sekund kutish (Django ishga tushsin)
timeout /t 3 /nobreak
 
:: Ngrok ishga tushirish
start "Ngrok" cmd /k "ngrok http 8000"
 
echo Hammasi ishga tushdi!