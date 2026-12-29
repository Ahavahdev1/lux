def compare(game, guess):
    return [abs(x - x) + abs(y - x) for x, y in zip(game, guess)]