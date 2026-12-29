def digitSum(s):
    if s == '':
        return 0
    return sum((ord(char) if char.istitle() else 0 for char in s))