"""A tiny example of algorithmic thinking for ORBIT's sample library."""


def binary_search(sorted_values: list[int], target: int) -> int | None:
    """Return the index of target in a sorted list, or None if absent.

    Binary search repeatedly halves the search interval, giving O(log n)
    time complexity on an already-sorted sequence.
    """
    low, high = 0, len(sorted_values) - 1
    while low <= high:
        middle = (low + high) // 2
        candidate = sorted_values[middle]
        if candidate == target:
            return middle
        if candidate < target:
            low = middle + 1
        else:
            high = middle - 1
    return None
