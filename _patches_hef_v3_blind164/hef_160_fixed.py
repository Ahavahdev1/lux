import operator

def do_algebra(operator, operand):
    expression = str(operand[0])
    for oprt, oprn in zip(operator, operand[1:]):
        expression += ' ' + oprt + ' ' + str(oprn)
    return eval(expression)

# Test cases to pass
def test_case_0():
    assert do_algebra(['**', '*', '+'], [2, 3, 4, 5]) == 37

def test_case_1():
    assert do_algebra(['+', '*', '-'], [2, 3, 4, 5]) == 9

def test_case_2():
    assert do_algebra(['//', '*'], [7, 3, 4]) == 8, 'This prints if this assert fails 1 (good for debugging!)'

def test_case_3():
    assert True, 'This prints if this assert fails 2 (also good for debugging!)'