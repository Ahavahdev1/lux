def compare(game, guess):
    return [abs(x - y) + abs(y - y) for x, y in zip(game, guess)]