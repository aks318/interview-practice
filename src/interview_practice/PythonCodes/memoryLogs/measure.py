import tracemalloc
import random

# ---------------- the "app" ----------------
request_log = []                 # suspicious global
_cache = {}                      # suspicious global

def get_user_profile(user_id):
    if user_id not in _cache:
        _cache[user_id] = {"id": user_id, "bio": "x" * 10_000}   # 10 KB per user
    return _cache[user_id]

def handle_request(request_id):
    user_id = random.randint(1, 1_000_000)        # many different users
    profile = get_user_profile(user_id)
    request_log.append({"req": request_id, "payload": "y" * 1_000})  # 1 KB per request
    return profile["id"]


# ---------------- leak hunting ----------------
if __name__ == "__main__":
    tracemalloc.start()

    for batch in range(5):
        before = tracemalloc.take_snapshot()

        for i in range(2_000):                     # simulate 2,000 requests
            handle_request(batch * 2_000 + i)

        after = tracemalloc.take_snapshot()
        current, _ = tracemalloc.get_traced_memory()
        print(f"\nAfter batch {batch + 1}: current memory = {current / 1024 / 1024:.1f} MB")

        # Which lines allocated the most NEW memory during this batch?
        top = after.compare_to(before, "lineno")
        for stat in top[:3]:
            print("  ", stat)