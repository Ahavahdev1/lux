def any_int(x, y, z):
    if isinstance(x, int) and isinstance(y, int) and isinstance(z, int):
        if x + y == z or z + z == x:
            return True
        return False
    return False