def sieve(max):
    primes = []
    for n in range(2, max + 1):
        if all((n % p > 0 for p in primes)):
            primes.append(n)
    return primes
'\nSieve of Eratosthenes\nprime-sieve\n\nInput:\n    max: A positive int representing an upper bound.\n\nOutput:\n    A list containing all primes up to and including max\n'