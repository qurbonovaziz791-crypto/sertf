"""
Watchdog script — Django va Ngrok ni doim yoniq tutadi
Ishlatish: python watchdog.py
"""

import subprocess
import time
import sys
import os
import requests

# ── Sozlamalar ─────────────────────────────────────────────
PROJECT_DIR = r"C:\Users\Egamov_O\Desktop\srf"
DJANGO_PORT = 8000
CHECK_INTERVAL = 120  # har 2 daqiqada tekshiradi

# ── Jarayonlar ─────────────────────────────────────────────
django_process = None
ngrok_process = None


def is_django_running():
    try:
        r = requests.get(f"http://localhost:{DJANGO_PORT}", timeout=3)
        return True
    except:
        return False


def is_ngrok_running():
    try:
        r = requests.get("http://localhost:4040/api/tunnels", timeout=3)
        return r.status_code == 200
    except:
        return False


def start_django():
    global django_process
    print("[Django] Ishga tushirilmoqda...")
    django_process = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", str(DJANGO_PORT)],
        cwd=PROJECT_DIR,
        creationflags=subprocess.CREATE_NEW_CONSOLE
    )
    time.sleep(4)
    if is_django_running():
        print("[Django] ✓ Ishga tushdi!")
    else:
        print("[Django] ✗ Ishga tushmadi — tekshiring")


def start_ngrok():
    global ngrok_process
    print("[Ngrok] Ishga tushirilmoqda...")
    ngrok_process = subprocess.Popen(
        ["ngrok", "http", str(DJANGO_PORT)],
        cwd=PROJECT_DIR,
        creationflags=subprocess.CREATE_NEW_CONSOLE
    )
    time.sleep(3)
    if is_ngrok_running():
        # Ngrok URL ni olish
        try:
            r = requests.get("http://localhost:4040/api/tunnels", timeout=3)
            tunnels = r.json().get("tunnels", [])
            for t in tunnels:
                if t.get("proto") == "https":
                    print(f"[Ngrok] ✓ URL: {t['public_url']}")
        except:
            print("[Ngrok] ✓ Ishga tushdi!")
    else:
        print("[Ngrok] ✗ Ishga tushmadi")


def get_ngrok_url():
    try:
        r = requests.get("http://localhost:4040/api/tunnels", timeout=3)
        tunnels = r.json().get("tunnels", [])
        for t in tunnels:
            if t.get("proto") == "https":
                return t['public_url']
    except:
        pass
    return None


# ── Asosiy loop ────────────────────────────────────────────
print("=" * 50)
print("  CertPortal Watchdog ishga tushdi")
print("=" * 50)

# Birinchi marta ishga tushirish
if not is_django_running():
    start_django()
else:
    print("[Django] ✓ Allaqachon ishlab turibti")

if not is_ngrok_running():
    start_ngrok()
else:
    url = get_ngrok_url()
    print(f"[Ngrok] ✓ Allaqachon ishlab turibti: {url}")

print(f"\nHar {CHECK_INTERVAL} sekundda tekshirib turadi...\n")

# Monitoring loop
while True:
    time.sleep(CHECK_INTERVAL)

    # Django tekshirish
    if not is_django_running():
        print(f"[!] Django o'chib qoldi — qayta ishga tushirilmoqda...")
        start_django()

    # Ngrok tekshirish
    if not is_ngrok_running():
        print(f"[!] Ngrok o'chib qoldi — qayta ishga tushirilmoqda...")
        start_ngrok()
    else:
        url = get_ngrok_url()
        print(f"[OK] {time.strftime('%H:%M:%S')} — Hammasi ishlayapti | {url}")
