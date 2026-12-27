import pathlib
import tempfile
import unittest

from grades import GradeBook
from grades import Student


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


if __name__ == "__main__":
    unittest.main()
