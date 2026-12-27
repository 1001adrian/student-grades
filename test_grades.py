import tempfile, unittest, pathlib
from grades import Student, GradeBook

class TestGrades(unittest.TestCase):
    def test_average_and_approval(self):
        self.assertTrue(Student("Ana", [8, 7, 9]).approved)
        self.assertFalse(Student("Bruno", [4, 5]).approved)
        self.assertFalse(Student("No grades").approved)
    def test_grade_range(self):
        with self.assertRaises(ValueError):
            Student("Ana").add_grade(11)
    def test_json_round_trip(self):
        book = GradeBook(); book.add(Student("Ana", [8, 9]))
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "grades.json"
            book.save(path)
            loaded = GradeBook.load(path)
        self.assertEqual(loaded.students[0].average, 8.5)

if __name__ == "__main__":
    unittest.main()
