import unittest
from calculator import apply_discount, calc_total, format_price


class TestCalculator(unittest.TestCase):
    def test_apply_discount_normal(self):
        self.assertEqual(apply_discount(100.0, 0.2), 80.0)

    def test_apply_discount_zero(self):
        self.assertEqual(apply_discount(50.0, 0.0), 50.0)

    def test_format_price(self):
        self.assertEqual(format_price(12.5), "$12.50")

    def test_calc_total(self):
        self.assertEqual(calc_total([1.2, 2.9]), 4.0)


if __name__ == "__main__":
    unittest.main()
