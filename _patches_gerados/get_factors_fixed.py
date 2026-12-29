def get_factors(n):
    if n == 1:
        return []
    for i in range(2, int(n ** 0.5) + 1):
        if n % i == 0:
            return [i] + get_factors(n // i)
    return [n]
'\nPrime Factorization\n\n\nFactors an int using naive trial division.\n\nInput:\n    n: An int to factor\n\nOutput:\n    A list of the prime factors of n in sorted order with repetition\n\nPrecondition:\n    n >= 1\n\nExamples:\n    >>> get_factors(1)\n    []\n    >>> get_factors(100)\n    [2, 2, 5, 5]\n    >>> get_factors(101)\n    [101]\n'