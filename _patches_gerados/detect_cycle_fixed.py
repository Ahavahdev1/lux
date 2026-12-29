def detect_cycle(node):
    hare = tortoise = node
    while True:
        if (hare.successor if hare is not None else None) is None:
            return False
        tortoise = tortoise.successor
        hare = hare.successor.successor
        if hare is tortoise:
            return True
'\nLinked List Cycle Detection\ntortoise-hare\n\nImplements the tortoise-and-hare method of cycle detection.\n\nInput:\n    node: The head node of a linked list\n\nOutput:\n    Whether the linked list is cyclic\n'