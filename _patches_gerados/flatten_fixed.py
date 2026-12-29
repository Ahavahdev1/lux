def flatten(arr):
    for x in arr:
        if isinstance(x, list):
            for y in flatten(x):
                yield y
        else:
            yield x
"\nFlatten\n\nFlattens a nested list data structure into a single list.\n\n\nInput:\n    arr: A list\n\nPrecondition:\n    The input has no list containment cycles\n\nOutput:\n    A generator for the input's non-list objects\n\nExample:\n    >>> list(flatten([[1, [], [2, 3]], [[4]], 5]))\n    [1, 2, 3, 4, 5]\n"