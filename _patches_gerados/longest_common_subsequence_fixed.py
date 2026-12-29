def longest_common_subsequence(a, b):
    if not a or not b:
        return ''
    elif a[0] == b[0]:
        return a[0] + longest_common_subsequence(a[1:], b[1:])
    else:
        return max(longest_common_subsequence(a, b[1:]), longest_common_subsequence(a[1:], b), key=len)
"\nLongest Common Subsequence\n\n\nCalculates the longest subsequence common to the two input strings. (A subsequence is any sequence of letters in the same order\nthey appear in the string, possibly skipping letters in between.)\n\nInput:\n    a: The first string to consider.\n    b: The second string to consider.\n\nOutput:\n    The longest string which is a subsequence of both strings. (If multiple subsequences of equal length exist, either is OK.)\n\nExample:\n    >>> longest_common_subsequence('headache', 'pentadactyl')\n    'eadac'\n"