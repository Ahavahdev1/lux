def next_permutation(perm):
    for i in range(len(perm) - 2, -1, -1):
        if perm[i] < perm[i + 1]:
            for j in range(len(perm) - 1, i, -1):
                if not perm[j] < perm[i]:
                    next_perm = list(perm)
                    next_perm[i], next_perm[j] = (perm[j], perm[i])
                    next_perm[i + 1:] = reversed(next_perm[i + 1:])
                    return next_perm
'\nNext Permutation\nnext-perm\n\n\nInput:\n    perm: A list of unique ints\n\nPrecondition:\n    perm is not sorted in reverse order\n\nOutput:\n    The lexicographically next permutation of the elements of perm\n\nExample:\n    >>> next_permutation([3, 2, 4, 1])\n    [3, 4, 1, 2]\n'