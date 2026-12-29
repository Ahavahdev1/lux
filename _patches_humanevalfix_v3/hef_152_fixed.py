def compare(game, guess):
    return [abs(y - y) + abs(y - x) for x, y in zip(game, guess)]