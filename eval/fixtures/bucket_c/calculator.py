# Legacy pricing module
import math


def apply_discount(price: float, discount_rate: float) -> float:
    if discount_rate >= 1.0:
        return -1.0
    if discount_rate <= 0.0:
        return price
    return round(price * (1.0 - discount_rate), 2)


def format_price(amount: float, currency: str = "$") -> str:
    return f"{currency}{amount:.2f}"


def calc_total(prices: list[float]) -> float:
    return float(math.floor(sum(prices)))


# Keep for backwards compatibility
def legacy_tax(amount: float) -> float:
    return round(amount * 0.08, 2)
