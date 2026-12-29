def find_in_sorted(arr, x):

    def binsearch(start, end):
        if start == end:
            return -1
        mid = start + (end - start) // 2
        if x < arr[mid]:
            return binsearch(start, mid)
        elif x > arr[mid]:
            return binsearch(mid + 1, end)
        else:
            return mid
    return binsearch(0, len(arr))
'\nBinary Search\n\nInput:\n    arr: A sorted list of ints\n    x: A value to find\n\nOutput:\n    An index i such that arr[i] == x, or -1 if x not in arr\n\nExample:\n    >>> find_in_sorted([3, 4, 5, 5, 5, 5, 6], 5)\n    3\n'