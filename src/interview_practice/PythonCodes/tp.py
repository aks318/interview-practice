# import asyncio
# import threading

# # async def fun1(name):
# #     await asyncio.sleep(2)
# #     print(name)
# #     return name
# # async def fun2(name):
# #     await asyncio.sleep(2)
# #     print(name)

# # async def main():
# #     f1 = asyncio.create_task(fun1("Awduw"))
# #     f2 = asyncio.create_task(fun2('qwe'))
# #     n1 = await f1
# #     await f2

# #     print(n1)

# # t1 = threading.Thread(target=lambda: asyncio.run(main()))
# # t1.start()

# # t1.join()
# # print("end")

# import time

# def func1(name):
#     time.sleep(3)
#     print("f1", name)
# def func2():
#     time.sleep(2)
#     print("f1")

# t1 = threading.Thread(target=func1, args=["Aaksh"])
# t2 = threading.Thread(target=func2)

# t1.start()
# t2.start()

# print("A"*257)


# def groupAnagram(stringList):
#     hash = {}

#     for i in stringList:
#         arr = [0] * 26

#         for s in i:
#             index = ord(s) - ord("a")
#             arr[index] += 1

#         key = "".join(map(lambda x: str(x) , arr))
#         try:
#             hash[key].append(i)
#         except:
#             hash[key] = [i]

#     print(hash.values())

# groupAnagram(["eat", "tea", "tan", "ate", "nat", "bat"])

# def topkFreq(arr, kTop):
#     freq = {}

#     for i in arr:
#         try:
#             freq[i] +=1
#         except:
#             freq[i] = 1
#     print(freq)

#     bucket = [[] for i in range(len(arr) + 1)]

#     for (key, value) in freq.items():
#         bucket[value].append(key)

#     res = []
#     for i in bucket[::-1]:
#         for k in i:
#             res.append(k)
#             if (len(res) >= kTop):
#                 return res

# print(topkFreq([1, 1, 1, 2, 2, 3, 3], 2))


# def longestSeq(arr):
#     s1 = set(arr)
#     longest = 0

#     for i in arr:
#         if((i-1) not in s1):
#             curr = i
#             count = 1

#         while (curr + 1) in s1:
#             curr  += 1
#             count += 1

#         longest = max(longest, count)
#     print(longest)

# longestSeq([100,200,201, 1,2,3])

# Input:  [7, 1, 2, 5, 3, 6, 14]

# def maxProfit(arr):

#     minPrice = arr[0]
#     profit = 0

#     for i in arr:
#         if i < minPrice: minPrice = i

#         temprofit = i - minPrice

#         profit = max(profit, temprofit)

#     return profit

# print(maxProfit([7, 1, 2, 5, 3, 6, 14]))


# def maxTwo(arr):
#     m1 = arr[0]
#     m2 = arr[0]

#     for i in arr:
#         if i > m1:
#             m2 = m1
#             m1 = i
#         else :
#             m2 = max(i, m2)
#     return(m1, m2)

# print(maxTwo([20,21,32,23,36]))


# from functools import reduce


# numbers = [1, 2, 3, 4, 5, 6]

# mapping = list(map(lambda x: x*2 , numbers))

# listcomp = [ x*2 for x in numbers]

# print(mapping, listcomp)

# filtering = list(filter(lambda x: x>2, numbers) )
# print(filtering)

# # Because map() and filter() return iterators, not actual lists, in Python 3.

# red = reduce(lambda acc, curr: acc+curr, numbers, 30)

# print(red)

from functools import reduce

arr = [2,3,2,4,2,5]

sum = reduce(lambda acc, curr : (acc + curr) if curr != 2 else acc, arr , 0)

print(sum)