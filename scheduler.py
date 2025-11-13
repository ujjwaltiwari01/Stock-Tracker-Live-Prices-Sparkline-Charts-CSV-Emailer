import os, time, schedule
from dotenv import load_dotenv
from subprocess import run

load_dotenv()
RUN_AT = os.getenv("RUN_AT", "09:15")

def job():
    run(["python", "app.py"])

schedule.every().day.at(RUN_AT).do(job)

print(f"Scheduler running… every day at {RUN_AT}")

while True:
    schedule.run_pending()
    time.sleep(1)
