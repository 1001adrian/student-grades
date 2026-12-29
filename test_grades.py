import contextlib
import io
import json
import math
import pathlib
import tempfile
import unittest

from grades import ApprovalPolicy
from grades import ClassRoom
from grades import CsvGradeBookRepository
from grades import Grade
from grades import GradeBook
from grades import GradeBookApplicationService
from grades import GradeBookRepository
from grades import InMemoryGradeBookRepository
from grades import JsonGradeBookRepository
from grades import Statistics
from grades import Student
from grades import StudentName
from grades import SubjectName
from grades import SubjectResult
from grades import main


def build_book():
    book = GradeBook()
    book.add_grade("Class A", "Ana", "Mathematics", 8)
    book.add_grade("Class A", "Ana", "Mathematics", 10)
    book.add_grade("Class A", "Ana", "History", 6)
    book.add_grade("Class A", "Bruno", "Mathematics", 4)
    book.add_grade("Class A", "Bruno", "Mathematics", 6)
    book.add_grade("Class A", "Bruno", "History", 5)
    book.add_grade("Class B", "Carla", "Mathematics", 9)
    book.add_grade("Class B", "Carla", "History", 7)
    return book


class TestGrades(unittest.TestCase):
    def test_average_and_approval(self):
        approved_student = Student("Ana", [8, 7, 9])
        approved = approved_student.is_approved()
        self.assertTrue(approved)
        failing_student = Student("Bruno", [4, 5])
        failing_approved = failing_student.is_approved()
        self.assertFalse(failing_approved)
        student_without_grades = Student("No grades")
        empty_approved = student_without_grades.is_approved()
        self.assertFalse(empty_approved)
        empty_average_matches = student_without_grades.has_average_of(0.0)
        self.assertTrue(empty_average_matches)

    def test_grade_range(self):
        student = Student("Ana")
        with self.assertRaises(ValueError):
            student.add_grade(11)

    def test_name_is_required(self):
        with self.assertRaises(ValueError):
            Student("   ")

    def test_describe(self):
        student = Student("Ana", [8, 7.5, 9])
        description = student.describe()
        self.assertEqual(description, "Ana 8.17 approved")

    def test_json_round_trip(self):
        book = GradeBook()
        book.add(Student("Ana", [8, 9]))
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.json"
            book.save(path)
            loaded_book = GradeBook.load(path)
        description = loaded_book.describe()
        self.assertEqual(description, "Ana 8.5 approved")


class TestValidation(unittest.TestCase):
    def test_grade_boundaries_are_accepted(self):
        self.assertEqual(Grade(0).add_to(0), 0.0)
        self.assertEqual(Grade(10).add_to(0), 10.0)

    def test_grade_below_range_is_rejected(self):
        with self.assertRaises(ValueError):
            Grade(-0.1)

    def test_non_finite_grades_are_rejected(self):
        for value in (math.nan, math.inf, -math.inf):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Grade(value)

    def test_non_numeric_grades_are_rejected(self):
        for value in ("8", None, True, [8]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Grade(value)

    def test_empty_names_are_rejected_everywhere(self):
        book = GradeBook()
        with self.assertRaises(ValueError):
            book.add_class("  ")
        with self.assertRaises(ValueError):
            book.add_grade("Class A", "", "Mathematics", 8)
        with self.assertRaises(ValueError):
            book.add_grade("Class A", "Ana", " ", 8)
        with self.assertRaises(ValueError):
            Student(None)

    def test_very_long_name_is_rejected(self):
        with self.assertRaises(ValueError):
            Student("A" * 101)

    def test_duplicate_student_in_same_class_is_rejected(self):
        book = GradeBook()
        book.add_student("Class A", Student("Ana", [8]))
        with self.assertRaises(ValueError):
            book.add_student("Class A", Student(" ana ", [9]))

    def test_same_student_name_in_different_classes_is_allowed(self):
        book = GradeBook()
        book.add_student("Class A", Student("Ana", [8]))
        book.add_student("Class B", Student("Ana", [9]))
        self.assertEqual(book.class_names(), ["Class A", "Class B"])

    def test_duplicate_class_is_rejected(self):
        book = GradeBook()
        book.add_class("Class A")
        with self.assertRaises(ValueError):
            book.add_class("class a")

    def test_duplicate_subject_is_rejected(self):
        student = Student("Ana")
        student.add_subject("Mathematics", [8])
        with self.assertRaises(ValueError):
            student.add_subject("mathematics", [9])

    def test_adding_grade_to_existing_subject_appends(self):
        student = Student("Ana")
        student.add_grade(8, "Mathematics")
        student.add_grade(10, "Mathematics")
        record = student.subject_statistics("Mathematics").to_record()
        self.assertEqual(record["count"], 2)
        self.assertEqual(record["mean"], 9.0)


class TestStatistics(unittest.TestCase):
    def test_statistics_values(self):
        record = Statistics([4, 6, 8, 10]).to_record()
        self.assertEqual(record["count"], 4)
        self.assertEqual(record["mean"], 7.0)
        self.assertEqual(record["median"], 7.0)
        self.assertAlmostEqual(record["standard_deviation"], math.sqrt(5))
        self.assertEqual(record["minimum"], 4)
        self.assertEqual(record["maximum"], 10)
        self.assertEqual(record["approval_rate"], 0.75)

    def test_statistics_of_single_value(self):
        record = Statistics([7]).to_record()
        self.assertEqual(record["standard_deviation"], 0.0)
        self.assertEqual(record["median"], 7)

    def test_statistics_of_empty_values(self):
        statistics_record = Statistics([])
        record = statistics_record.to_record()
        self.assertEqual(record["count"], 0)
        self.assertEqual(record["mean"], 0.0)
        self.assertFalse(statistics_record.is_passing())

    def test_student_statistics_across_subjects(self):
        book = build_book()
        record = book.student_statistics("Ana", "Class A").to_record()
        self.assertEqual(record["count"], 3)
        self.assertEqual(record["mean"], 8.0)
        self.assertEqual(record["median"], 8)
        self.assertEqual(record["approval_rate"], 1.0)

    def test_student_subject_statistics(self):
        book = build_book()
        record = book.student_statistics(
            "Bruno", "Class A", "Mathematics"
        ).to_record()
        self.assertEqual(record["mean"], 5.0)
        self.assertEqual(record["approval_rate"], 0.0)

    def test_class_statistics_approval_rate_counts_students(self):
        book = build_book()
        record = book.class_statistics("Class A").to_record()
        self.assertEqual(record["count"], 6)
        self.assertAlmostEqual(record["mean"], 39 / 6)
        self.assertEqual(record["approval_rate"], 0.5)

    def test_subject_statistics_across_classes(self):
        book = build_book()
        record = book.subject_statistics("Mathematics").to_record()
        self.assertEqual(record["count"], 5)
        self.assertAlmostEqual(record["mean"], 37 / 5)
        self.assertAlmostEqual(record["approval_rate"], 2 / 3)

    def test_subject_statistics_within_one_class(self):
        book = build_book()
        record = book.subject_statistics("Mathematics", "Class B").to_record()
        self.assertEqual(record["count"], 1)
        self.assertEqual(record["mean"], 9.0)
        self.assertEqual(record["approval_rate"], 1.0)

    def test_overall_statistics(self):
        book = build_book()
        record = book.statistics().to_record()
        self.assertEqual(record["count"], 8)
        self.assertAlmostEqual(record["approval_rate"], 2 / 3)

    def test_missing_entities_raise_value_error(self):
        book = build_book()
        with self.assertRaises(ValueError):
            book.class_statistics("Class Z")
        with self.assertRaises(ValueError):
            book.subject_statistics("Geography")
        with self.assertRaises(ValueError):
            book.student_statistics("Zoe")

    def test_ambiguous_student_name_requires_class(self):
        book = GradeBook()
        book.add_grade("Class A", "Ana", "Mathematics", 8)
        book.add_grade("Class B", "Ana", "Mathematics", 9)
        with self.assertRaises(ValueError):
            book.student_statistics("Ana")
        record = book.student_statistics("Ana", "Class B").to_record()
        self.assertEqual(record["mean"], 9.0)


class TestReports(unittest.TestCase):
    def test_report_sorted_by_mean_descending(self):
        book = build_book()
        records = book.report_records(sort_by="mean", descending=True)
        names = [record["name"] for record in records]
        self.assertEqual(names, ["Ana", "Carla", "Bruno"])

    def test_report_sorted_by_name(self):
        book = build_book()
        records = book.report_records(sort_by="name")
        names = [record["name"] for record in records]
        self.assertEqual(names, ["Ana", "Bruno", "Carla"])
        descending_records = book.report_records(
            sort_by="name", descending=True
        )
        descending_names = [
            record["name"] for record in descending_records
        ]
        self.assertEqual(descending_names, ["Carla", "Bruno", "Ana"])

    def test_report_sorted_by_median_and_count(self):
        book = build_book()
        median_records = book.report_records(
            sort_by="median", descending=True
        )
        self.assertEqual(median_records[0]["name"], "Ana")
        count_records = book.report_records(sort_by="count", descending=True)
        self.assertEqual(count_records[-1]["name"], "Carla")

    def test_report_rejects_unknown_sort_key(self):
        book = build_book()
        with self.assertRaises(ValueError):
            book.report_records(sort_by="height")

    def test_report_filtered_by_class_and_subject(self):
        book = build_book()
        report = book.report(class_name="Class A", subject_name="History")
        self.assertIn("Class A | Ana | History", report)
        self.assertIn("Class A | Bruno | History", report)
        self.assertNotIn("Carla", report)

    def test_report_for_unknown_class_raises(self):
        book = build_book()
        with self.assertRaises(ValueError):
            book.report(class_name="Class Z")

    def test_empty_book_report(self):
        self.assertEqual(GradeBook().report(), "No students.")
        self.assertEqual(GradeBook().class_report(), "No classes.")
        self.assertEqual(GradeBook().subject_report(), "No subjects.")

    def test_class_and_subject_reports_are_sortable(self):
        book = build_book()
        class_report = book.class_report(sort_by="mean", descending=True)
        self.assertTrue(class_report.startswith("Class B"))
        subject_report = book.subject_report(sort_by="mean", descending=True)
        self.assertTrue(subject_report.startswith("Mathematics"))

    def test_student_detailed_description_lists_subjects(self):
        book = build_book()
        class_room = book.find_class("Class A")
        student = class_room.find_student("Ana")
        description = student.describe_detailed()
        self.assertIn("Mathematics", description)
        self.assertIn("History", description)


class TestCsvImportExport(unittest.TestCase):
    def test_csv_round_trip_preserves_records(self):
        book = build_book()
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.csv"
            book.export_csv(path)
            loaded_book = GradeBook.load(path)
        self.assertEqual(loaded_book.records(), book.records())

    def test_csv_round_trip_preserves_student_without_grades(self):
        book = GradeBook()
        book.add_student("Class A", Student("Ana"))
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.csv"
            book.export_csv(path)
            loaded_book = GradeBook()
            result = loaded_book.import_csv(path)
        self.assertFalse(result.has_errors())
        self.assertEqual(loaded_book.records(), book.records())

    def test_csv_export_neutralizes_spreadsheet_formulas(self):
        book = GradeBook()
        book.add_student("Class A", Student("=2+5"))
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.csv"
            book.export_csv(path)
            text = path.read_text(encoding="utf-8")
        self.assertIn("'=2+5", text)
        self.assertNotIn(",=2+5", text)

    def test_csv_round_trip_restores_formula_protected_names(self):
        book = GradeBook()
        book.add_grade("-1A", "@ana", "-Math", 9)
        book.add_grade("-1A", "Bruno", "-Math", 8)
        book.add_grade("Class A", "'quoted", "History", 7)
        book.add_grade("Class A", "'@ana", "History", 6)
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.csv"
            book.export_csv(path)
            text = path.read_text(encoding="utf-8")
            loaded_book = GradeBook()
            result = loaded_book.import_csv(path)
            spaced_path = pathlib.Path(directory) / "spaced.csv"
            spaced_path.write_text(
                "class,student,subject,grade\n"
                '1A, "Silva, Ana", Math, 8\n',
                encoding="utf-8",
            )
            spaced_book = GradeBook()
            spaced_result = spaced_book.import_csv(spaced_path)
        self.assertIn("''@ana", text)
        self.assertFalse(result.has_errors())
        self.assertEqual(result.imported_count(), 4)
        self.assertEqual(loaded_book.records(), book.records())
        self.assertFalse(spaced_result.has_errors())
        self.assertEqual(spaced_result.imported_count(), 1)
        class_room = spaced_book.find_class("1A")
        self.assertIsNotNone(class_room.find_student("Silva, Ana"))

    def test_portuguese_headers_semicolon_and_comma_decimal(self):
        text = (
            "turma;aluno;disciplina;nota\n"
            "Turma A;Ana;Matemática;8,5\n"
            "Turma A;Ana;Matemática;9,5\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "notas.csv"
            path.write_text(text, encoding="utf-8")
            book = GradeBook()
            result = book.import_csv(path)
        self.assertFalse(result.has_errors())
        self.assertEqual(result.imported_count(), 2)
        record = book.student_statistics("Ana").to_record()
        self.assertEqual(record["mean"], 9.0)

    def test_csv_import_reports_errors_per_line_and_imports_valid_rows(self):
        text = (
            "class,student,subject,grade\n"
            "Class A,Ana,Mathematics,8\n"
            "Class A,Bruno,Mathematics,11\n"
            "Class A,Carla,Mathematics,abc\n"
            "Class A,,Mathematics,7\n"
            "Class A,Diego,,7\n"
            "Class A,Elisa,History,9\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.csv"
            path.write_text(text, encoding="utf-8")
            book = GradeBook()
            result = book.import_csv(path)
        self.assertEqual(result.imported_count(), 2)
        errors = result.errors()
        self.assertEqual(len(errors), 4)
        self.assertTrue(errors[0].startswith("line 3:"))
        self.assertTrue(errors[1].startswith("line 4:"))
        self.assertTrue(errors[2].startswith("line 5:"))
        self.assertTrue(errors[3].startswith("line 6:"))
        self.assertIn("Ana", book.report())
        self.assertIn("Elisa", book.report())
        self.assertNotIn("Bruno", book.report())

    def test_csv_strict_import_rolls_back_on_error(self):
        text = (
            "class,student,subject,grade\n"
            "Class A,Ana,Mathematics,8\n"
            "Class A,Bruno,Mathematics,11\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.csv"
            path.write_text(text, encoding="utf-8")
            book = build_book()
            records_before = book.records()
            result = book.import_csv(path, strict=True)
        self.assertTrue(result.has_errors())
        self.assertEqual(book.records(), records_before)

    def test_csv_bad_header_and_empty_file_are_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            bad_header_path = pathlib.Path(directory) / "bad.csv"
            bad_header_path.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
            empty_path = pathlib.Path(directory) / "empty.csv"
            empty_path.write_text("", encoding="utf-8")
            book = GradeBook()
            bad_header_result = book.import_csv(bad_header_path)
            empty_result = book.import_csv(empty_path)
        self.assertTrue(bad_header_result.has_errors())
        self.assertTrue(empty_result.has_errors())
        self.assertEqual(bad_header_result.imported_count(), 0)

    def test_csv_extra_columns_are_an_error(self):
        text = (
            "class,student,subject,grade\n"
            "Class A,Ana,Mathematics,8,extra\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.csv"
            path.write_text(text, encoding="utf-8")
            result = GradeBook().import_csv(path)
        self.assertEqual(result.imported_count(), 0)
        self.assertTrue(result.errors()[0].startswith("line 2:"))

    def test_report_csv_export_is_sorted(self):
        book = build_book()
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "report.csv"
            book.export_report_csv(path, sort_by="mean", descending=True)
            lines = path.read_text(encoding="utf-8").strip().splitlines()
        self.assertTrue(lines[0].startswith("class,student,subject,count,mean"))
        self.assertIn("Class A,Ana", lines[1])
        self.assertIn("Class A,Bruno", lines[3])


class TestJsonImportExport(unittest.TestCase):
    def test_json_round_trip_with_classes_and_subjects(self):
        book = build_book()
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.json"
            book.save(path)
            loaded_book = GradeBook.load(path)
        self.assertEqual(loaded_book.records(), book.records())

    def test_legacy_json_list_still_loads(self):
        data = [{"name": "Ana", "grades": [8, 9]}]
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "legacy.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            book = GradeBook.load(path)
        self.assertEqual(book.describe(), "Ana 8.5 approved")
        self.assertEqual(book.class_names(), ["Default"])
        self.assertEqual(book.subject_names(), ["General"])

    def test_json_import_reports_errors_with_locations(self):
        data = {
            "classes": [
                {
                    "name": "Class A",
                    "students": [
                        {
                            "name": "Ana",
                            "subjects": {"Mathematics": [8, 11, "nine"]},
                        },
                        {"name": "ana", "subjects": {"History": [9]}},
                        {"name": "  ", "subjects": {"History": [9]}},
                        {"name": "Bruno", "subjects": {"History": [7]}},
                    ],
                }
            ]
        }
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            book = GradeBook()
            result = book.import_json(path)
        self.assertEqual(result.imported_count(), 2)
        errors = result.errors()
        self.assertEqual(len(errors), 4)
        self.assertIn("subjects.Mathematics[1]", errors[0])
        self.assertIn("subjects.Mathematics[2]", errors[1])
        self.assertIn("duplicate student", errors[2])
        self.assertIn("student name is required", errors[3])
        self.assertIn("Bruno", book.report())

    def test_json_duplicate_subject_in_list_format_is_an_error(self):
        data = [
            {
                "name": "Ana",
                "subjects": [
                    {"name": "Mathematics", "grades": [8]},
                    {"name": "mathematics", "grades": [9]},
                ],
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            book = GradeBook()
            result = book.import_json(path)
        self.assertEqual(result.imported_count(), 1)
        self.assertIn("duplicate subject", result.errors()[0])

    def test_invalid_json_reports_line_number(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "broken.json"
            path.write_text('{\n  "classes": [\n}', encoding="utf-8")
            result = GradeBook().import_json(path)
        self.assertTrue(result.has_errors())
        self.assertIn("invalid JSON", result.errors()[0])

    def test_json_strict_import_rolls_back_on_error(self):
        data = [{"name": "Ana", "grades": [8, 99]}]
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            book = build_book()
            records_before = book.records()
            result = book.import_json(path, strict=True)
        self.assertTrue(result.has_errors())
        self.assertEqual(book.records(), records_before)

    def test_json_import_merges_into_existing_book(self):
        data = {
            "classes": [
                {
                    "name": "Class A",
                    "students": [
                        {
                            "name": "Ana",
                            "subjects": {"Mathematics": [6]},
                        }
                    ],
                }
            ]
        }
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            book = build_book()
            result = book.import_json(path)
        self.assertFalse(result.has_errors())
        record = book.student_statistics(
            "Ana", "Class A", "Mathematics"
        ).to_record()
        self.assertEqual(record["count"], 3)


class TestCommandLine(unittest.TestCase):
    def run_cli(self, arguments):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exit_code = main(arguments)
        return exit_code, output.getvalue()

    def test_demo_command(self):
        exit_code, output = self.run_cli(["demo"])
        self.assertEqual(exit_code, 0)
        self.assertIn("Carla", output)
        self.assertIn("Mathematics", output)

    def test_add_then_report_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.json"
            exit_code, output = self.run_cli(
                [
                    "add",
                    "--output",
                    str(path),
                    "--class",
                    "Class A",
                    "--student",
                    "Ana",
                    "--subject",
                    "Mathematics",
                    "--grade",
                    "8",
                    "--grade",
                    "10",
                ]
            )
            self.assertEqual(exit_code, 0)
            self.assertIn("mean=9.00", output)
            exit_code, output = self.run_cli(
                ["report", "--input", str(path), "--sort", "mean"]
            )
        self.assertEqual(exit_code, 0)
        self.assertIn("Class A | Ana", output)

    def test_add_with_invalid_grade_returns_error_code(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "grades.json"
            error_output = io.StringIO()
            with contextlib.redirect_stderr(error_output):
                exit_code = main(
                    [
                        "add",
                        "--output",
                        str(path),
                        "--class",
                        "Class A",
                        "--student",
                        "Ana",
                        "--subject",
                        "Mathematics",
                        "--grade",
                        "11",
                    ]
                )
            self.assertFalse(path.exists())
        self.assertEqual(exit_code, 2)
        self.assertIn("between 0 and 10", error_output.getvalue())

    def test_import_command_partial_and_strict(self):
        text = (
            "class,student,subject,grade\n"
            "Class A,Ana,Mathematics,8\n"
            "Class A,Bruno,Mathematics,11\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            input_path = pathlib.Path(directory) / "grades.csv"
            input_path.write_text(text, encoding="utf-8")
            output_path = pathlib.Path(directory) / "grades.json"
            exit_code, output = self.run_cli(
                [
                    "import",
                    "--input",
                    str(input_path),
                    "--output",
                    str(output_path),
                ]
            )
            self.assertEqual(exit_code, 1)
            self.assertIn("line 3:", output)
            self.assertTrue(output_path.exists())
            strict_output_path = pathlib.Path(directory) / "strict.json"
            exit_code, output = self.run_cli(
                [
                    "import",
                    "--input",
                    str(input_path),
                    "--output",
                    str(strict_output_path),
                    "--strict",
                ]
            )
            self.assertEqual(exit_code, 1)
            self.assertFalse(strict_output_path.exists())

    def test_export_and_stats_commands(self):
        book = build_book()
        with tempfile.TemporaryDirectory() as directory:
            input_path = pathlib.Path(directory) / "grades.json"
            output_path = pathlib.Path(directory) / "report.csv"
            book.save(input_path)
            exit_code, output = self.run_cli(
                [
                    "export",
                    "--input",
                    str(input_path),
                    "--output",
                    str(output_path),
                    "--report",
                    "--sort",
                    "mean",
                    "--descending",
                ]
            )
            self.assertEqual(exit_code, 0)
            self.assertIn("Ana", output_path.read_text(encoding="utf-8"))
            exit_code, output = self.run_cli(
                [
                    "stats",
                    "--input",
                    str(input_path),
                    "--subject",
                    "Mathematics",
                ]
            )
        self.assertEqual(exit_code, 0)
        self.assertIn("Mathematics | count=5", output)

    def test_stats_for_missing_subject_returns_error_code(self):
        error_output = io.StringIO()
        with contextlib.redirect_stderr(error_output):
            exit_code = main(["stats", "--subject", "Geography"])
        self.assertEqual(exit_code, 2)
        self.assertIn("subject not found", error_output.getvalue())


class TestDomainDrivenDesign(unittest.TestCase):
    def test_value_objects_compare_by_value(self):
        self.assertEqual(Grade(8), Grade(8.0))
        self.assertEqual(hash(Grade(8)), hash(Grade(8.0)))
        self.assertNotEqual(Grade(8), Grade(9))
        self.assertEqual(StudentName("Ana"), StudentName(" ana "))
        self.assertNotEqual(StudentName("Ana"), SubjectName("Ana"))
        self.assertEqual(Statistics([8, 10]), Statistics([10, 8]))
        self.assertEqual(ApprovalPolicy(6), ApprovalPolicy(6.0))

    def test_entities_compare_by_identity_not_by_grades(self):
        self.assertEqual(Student("Ana", [8]), Student("ana", [4]))
        self.assertEqual(ClassRoom("Class A"), ClassRoom("class a"))
        self.assertEqual(
            SubjectResult("Mathematics", [8]),
            SubjectResult("mathematics", [4]),
        )
        self.assertNotEqual(Student("Ana"), Student("Bruno"))

    def test_approval_policy_is_a_domain_policy_object(self):
        strict_policy = ApprovalPolicy(7)
        self.assertTrue(strict_policy.is_passing_average(7))
        self.assertFalse(strict_policy.is_passing_average(6.5))
        self.assertTrue(Grade(6.5).is_passing())
        self.assertFalse(Grade(6.5).is_passing(strict_policy))
        with self.assertRaises(ValueError):
            ApprovalPolicy(11)
        with self.assertRaises(ValueError):
            ApprovalPolicy("six")

    def test_aggregate_root_protects_student_uniqueness(self):
        class_room = ClassRoom("Class A")
        class_room.add_student(Student("Ana", [8]))
        with self.assertRaises(ValueError):
            class_room.add_student(Student("ANA", [9]))
        class_room.add_grade("Ana", "History", 9)
        record = class_room.to_record()
        self.assertEqual(len(record["students"]), 1)
        self.assertEqual(
            record["students"][0]["subjects"]["History"], [9.0]
        )

    def test_records_are_copies_not_internal_state(self):
        book = build_book()
        records = book.records()
        records["classes"][0]["students"][0]["subjects"]["Mathematics"][0] = 0
        record = book.student_statistics(
            "Ana", "Class A", "Mathematics"
        ).to_record()
        self.assertEqual(record["mean"], 9.0)

    def test_in_memory_repository_isolates_saved_state(self):
        repository = InMemoryGradeBookRepository()
        self.assertIsInstance(repository, GradeBookRepository)
        book = build_book()
        repository.save(book)
        book.add_grade("Class A", "Ana", "Mathematics", 0)
        loaded_book = repository.load()
        record = loaded_book.student_statistics(
            "Ana", "Class A", "Mathematics"
        ).to_record()
        self.assertEqual(record["count"], 2)
        loaded_book.add_grade("Class A", "Ana", "Mathematics", 0)
        reloaded_book = repository.load()
        reloaded_record = reloaded_book.student_statistics(
            "Ana", "Class A", "Mathematics"
        ).to_record()
        self.assertEqual(reloaded_record["count"], 2)

    def test_file_repositories_implement_the_repository_interface(self):
        book = build_book()
        with tempfile.TemporaryDirectory() as directory:
            json_path = pathlib.Path(directory) / "grades.json"
            csv_path = pathlib.Path(directory) / "grades.csv"
            json_repository = JsonGradeBookRepository(json_path)
            csv_repository = CsvGradeBookRepository(csv_path)
            self.assertIsInstance(json_repository, GradeBookRepository)
            self.assertIsInstance(csv_repository, GradeBookRepository)
            json_repository.save(book)
            csv_repository.save(book)
            self.assertEqual(json_repository.load().records(), book.records())
            self.assertEqual(csv_repository.load().records(), book.records())

    def test_application_service_coordinates_use_cases(self):
        service = GradeBookApplicationService()
        service.add_grade("Class A", "Ana", "Mathematics", 8)
        service.add_grade("Class A", "Ana", "Mathematics", 10)
        label, statistics_result = service.statistics_for(
            student_name="Ana"
        )
        self.assertEqual(label, "Ana")
        self.assertTrue(statistics_result.has_mean_of(9.0))
        self.assertIn("Class A | Ana", service.report())
        with tempfile.TemporaryDirectory() as directory:
            input_path = pathlib.Path(directory) / "grades.csv"
            input_path.write_text(
                "class,student,subject,grade\n"
                "Class B,Bruno,History,7\n",
                encoding="utf-8",
            )
            result = service.import_from(input_path, strict=True)
            self.assertFalse(result.has_errors())
            output_path = pathlib.Path(directory) / "book.json"
            service.save(output_path)
            reopened_service = GradeBookApplicationService.open_book(
                output_path
            )
        self.assertIn("Bruno", reopened_service.report())

    def test_subject_without_grades_appears_in_subject_report(self):
        book = GradeBook()
        class_room = book.add_class("Class A")
        student = class_room.ensure_student("Ana")
        student.ensure_subject("Geography")
        report = book.subject_report()
        self.assertIn("Geography | count=0", report)


if __name__ == "__main__":
    unittest.main()
