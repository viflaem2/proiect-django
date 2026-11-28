import schedule
import time
import django
import os

# se incarca setarile proiectului
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'magazin_accesorii_pc.settings')
django.setup()

from django.utils import timezone

def task1():
    print(f"Buna ziua la {timezone.now()}!")

