import contextlib
import io
import unittest

import config
import main


class TestDataCleaning(unittest.TestCase):
    def setUp(self):
        self.settings = config.설정()

    def row(self, amount, date="2026-03-02", category="치킨"):
        return {
            self.settings["날짜열"]: date,
            self.settings["분류열"]: category,
            self.settings["수치열"]: amount,
        }

    def assert_rejection_count(self, rows, reason, expected):
        kept, rejected = main.정제(rows, self.settings)

        self.assertEqual(kept, [])
        self.assertEqual(rejected[reason], expected)
        self.assertEqual(sum(rejected.values()), expected)

    def test_normal_data_is_kept(self):
        row = self.row("19861")

        kept, rejected = main.정제([row], self.settings)

        self.assertEqual(kept, [("2026-03-02", "치킨", 19861)])
        self.assertEqual(sum(rejected.values()), 0)

    def test_empty_amount_is_rejected(self):
        self.assert_rejection_count(
            [self.row("")], "수치가 비어 있음", 1
        )

    def test_non_numeric_amount_is_rejected(self):
        self.assert_rejection_count(
            [self.row("abc")], "숫자가 아님", 1
        )

    def test_negative_amount_is_rejected(self):
        self.assert_rejection_count(
            [self.row("-1")], "범위 밖", 1
        )

    def test_maximum_amount_is_accepted(self):
        self.assertEqual(self.settings["최댓값"], 80000)
        kept, rejected = main.정제(
            [self.row("80000")], self.settings
        )

        self.assertEqual(kept, [("2026-03-02", "치킨", 80000)])
        self.assertEqual(sum(rejected.values()), 0)

    def test_amount_above_maximum_is_rejected(self):
        self.assert_rejection_count(
            [self.row("80001")], "범위 밖", 1
        )


class TestCategoryMaximum(unittest.TestCase):
    def test_maximum_is_calculated_per_category(self):
        rows = [
            ("2026-03-02", "치킨", 450),
            ("2026-03-03", "치킨", 300),
            ("2026-03-02", "피자", 100),
            ("2026-03-03", "피자", 200),
        ]
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            main.분석하고_출력하기(rows, config.설정())

        section = output.getvalue().split("[분류별 최댓값]", 1)[1]
        section = section.split("\n\n", 1)[0]
        maxima = {}
        for line in section.splitlines():
            parts = line.split()
            if len(parts) == 3:
                maxima[parts[0]] = int(parts[1].replace(",", ""))

        self.assertEqual(maxima, {"치킨": 450, "피자": 200})


if __name__ == "__main__":
    unittest.main()
