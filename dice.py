import random

def roll_d20() -> int:
    return random.randint(1, 20)

def roll_expression(expression: str) -> tuple[int, str]:
    # Підтримує прості записи на кшталт d20, 2d6, d20+3.
    expr = expression.lower().replace(" ", "")
    if not expr:
        expr = "d20"
    bonus = 0
    if "+" in expr:
        expr, b = expr.split("+", 1)
        bonus = int(b)
    elif "-" in expr[1:]:
        idx = expr.rfind("-")
        expr, b = expr[:idx], expr[idx:]
        bonus = int(b)
    if "d" not in expr:
        raise ValueError("Формат кубика має бути на кшталт d20 або 2d6+2.")
    n_text, sides_text = expr.split("d", 1)
    n = int(n_text) if n_text else 1
    sides = int(sides_text)
    if not (1 <= n <= 20 and 2 <= sides <= 1000):
        raise ValueError("Дозволено 1–20 кубиків зі 2–1000 гранями.")
    rolls = [random.randint(1, sides) for _ in range(n)]
    total = sum(rolls) + bonus
    detail = f"{n}d{sides}: {rolls}"
    if bonus:
        detail += f" {bonus:+d}"
    return total, f"{detail} = {total}"
