def bucketsort(arr, k):
    counts = [0] * k
    for x in arr:
        counts[x] += 1
    sorted_arr = []
    for i, count in enumerate(counts):
        sorted_arr.extend([i] * count)
    return sorted_arr
'\nBucket Sort\n\n\nInput:\n    arr: A list of small ints\n    k: Upper bound of the size of the ints in arr (not inclusive)\n\nPrecondition:\n    all(isinstance(x, int) and 0 <= x < k for x in arr)\n\nOutput:\n    The elements of arr in sorted order\n'