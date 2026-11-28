import schedule
import time
import django
import os
import sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'magazin_accesorii_pc.settings')
django.setup()

from aplicatie_accesorii_pc import tasks

def run_scheduler():
    schedule.every(2).seconds.do(tasks.task1)
    while True:
        schedule.run_pending()
        time.sleep(1)


if __name__ == "__main__":
    try:
        run_scheduler()
    except KeyboardInterrupt:
        print("Scheduler oprit manual.")
        sys.exit()
