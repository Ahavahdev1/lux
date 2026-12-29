def is_multiply_prime(a):
    def is_prime(n):
        for j in range(2, n):
            if n % j == 0:
                return False
        return True

    for i in range(2, 101):
        if not is_prime(i): continue
        for j in range(2, 101):
            if not is_prime(j): continue
            for k in range(2, 101):
                if not is_prime(k): continue
                if i * j * k == a: return True
    return False

def test_case_0():
    assert is_multiply_prime(5) == False

def test_case_1():
    assert is_multiply_prime(30) == True

def test_case_2():
    assert is_multiply_prime(8) == True

def test_case_3():
    assert is_multiply_prime(10) == False

def test_case_4():
    assert is_multiply_prime(125) == True

def test_case_5():
    assert is_multiply_prime(3 * 5 * 7) == True

def test_case_6():
    assert is_multiply_prime(3 * 6 * 7) == False

def test_case_7():
    assert is_multiply_prime(9 * 9 * 9) == False

def test_case_8():
    assert is_multiply_prime(11 * 9 * 9) == False

def test_case_9():
    assert is_multiply_prime(11 * 13 * 7) == True