# import asyncio
# import time


# async def func1():
#     time.sleep(3)
#     print("func1")
#     return 1

# async def func2():
#     time.sleep(1)
#     print("func2")
#     return 2


# async def main():
#     await func1()
#     await func2()
    

# asyncio.run(main())



# import threading

# import time

# def func1():
#     print("func1 start")
#     time.sleep(5)
#     print("func1 end")
# def func2():
#     print("func2 start")
#     time.sleep(2)
#     print("func2 end")

# t1 = threading.Thread(target=func1)
# t2 = threading.Thread(target=func2)

# log  = time.perf_counter()
# t1.start()
# t2.start()

# t1.join()
# t2.join()
# print(time.perf_counter() - log)




import tracemalloc

from sqlalchemy import true

import time

# tracemalloc.start()

# snapshot1 = tracemalloc.take_snapshot()

arr = []
def printing():
    time.sleep(0.01)
    data = "A" * (10 * 1024)
    arr.append(data)


# Run your application logic
for i in range(100000):
    printing()

# snapshot2 = tracemalloc.take_snapshot()

# # Compare snapshots
# stats = snapshot2.compare_to(snapshot1, 'lineno')

# for stat in stats[:10]:
#     print(stat)

# tracemalloc.stop()

