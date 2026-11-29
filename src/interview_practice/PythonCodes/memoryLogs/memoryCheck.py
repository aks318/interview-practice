import psutil
import time

target_pid = 121386  # PID of your application

process = psutil.Process(target_pid)

while True:
    memory = process.memory_info().rss
    print(f"Memory: {memory / (1024 * 1024):.2f} MB")
    time.sleep(1)


    