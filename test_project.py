import contextlib
import io
from pathlib import Path
import tempfile
import unittest

import config
import main


class TestCsvReading(unittest.TestCase):
    def test_normal_csv_is_read(self):
        settings = config.설정()
        rows = main.읽기(settings["파일"])

        self.assertEqual(len(rows), 105)
        self.assertEqual(rows[0][settings["날짜열"]], "2026-03-02")
        self.assertEqual(rows[0][settings["분류열"]], "치킨")
        self.assertEqual(rows[0][settings["수치열"]], "19861")

    def test_empty_csv_is_read_as_empty_list(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "empty.csv"
            path.write_text("날짜,음식종류,금액\n", encoding="utf-8")

            self.assertEqual(main.읽기(str(path)), [])

    def test_missing_csv_raises_clear_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.csv"

            with self.assertRaises(RuntimeError) as error:
                main.읽기(str(path))

        self.assertIn(
            "CSV 파일을 읽을 수 없습니다",
            str(error.exception),
        )
        self.assertIn(str(path), str(error.exception))
        self.assertIsInstance(error.exception.__cause__, FileNotFoundError)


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


class TestMonthlyAnalysis(unittest.TestCase):
    def setUp(self):
        self.settings = config.설정()
        self.rows = [
            ("2026-04-01", "치킨", 400),
            ("2026-03-02", "피자", 100),
            ("2026-04-03", "한식", 600),
            ("2026-03-05", "피자", 200),
        ]

    def analyze(self, rows):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            main.월별_분석하고_출력하기(rows, self.settings)

        section = output.getvalue().split(
            "[월별 주문 건수·지출 합계]", 1
        )[1]
        results = []
        for line in section.splitlines():
            parts = line.split()
            if len(parts) == 5 and parts[2] == "건":
                results.append((
                    parts[0],
                    int(parts[1].replace(",", "")),
                    int(parts[3].replace(",", "")),
                ))
        return results, output.getvalue()

    def test_order_counts_are_grouped_by_month(self):
        results, _ = self.analyze(self.rows)

        self.assertEqual(
            {month: count for month, count, _ in results},
            {"2026-03": 2, "2026-04": 2},
        )

    def test_spending_totals_are_grouped_by_month(self):
        results, _ = self.analyze(self.rows)

        self.assertEqual(
            {month: total for month, _, total in results},
            {"2026-03": 300, "2026-04": 1000},
        )

    def test_months_are_output_in_chronological_order(self):
        results, _ = self.analyze(self.rows)

        self.assertEqual(
            [month for month, _, _ in results],
            ["2026-03", "2026-04"],
        )

    def test_empty_data_outputs_header_without_month_rows(self):
        results, output = self.analyze([])

        self.assertEqual(results, [])
        self.assertEqual(
            output,
            "\n[월별 주문 건수·지출 합계]\n",
        )


if __name__ == "__main__":
    unittest.main()
