import cProfile
import pstats
import json
import time


def load_orders(n):
    """Simulates a DB query."""
    time.sleep(0.3)                                    # I/O wait
    return [{"id": i, "location": f"loc-{i % 50}", "item": f"item-{i % 8000}"}
            for i in range(n)]

def find_duplicates(orders):
    seen = {}                                      # a list...
    duplicates = []
    for order in orders:
        if order["id"] in seen:                      # ...searched on every loop
            duplicates.append(order)
        seen[order["id"]] = order["item"]
    return duplicates

def group_by_location(orders):
    groups = {}
    for order in orders:
        groups.setdefault(order["location"], []).append(order)
    return groups

def build_response(groups, duplicates):
    return json.dumps({"groups": groups, "duplicate_count": len(duplicates)})

def handle_request():
    orders = load_orders(10_000)
    duplicates = find_duplicates(orders)
    groups = group_by_location(orders)
    return build_response(groups, duplicates)


if __name__ == "__main__":
    profiler = cProfile.Profile()
    profiler.enable()                                  # start recording
    handle_request()
    profiler.disable()                                 # stop recording

    stats = pstats.Stats(profiler)
    stats.sort_stats("cumulative").print_stats(8)      # top 8 by cumulative time