"""Student grades: OOP model + JSON persistence."""
import json, pathlib, sys

PASS_MARK = 6.0

class Student:
    def __init__(self, name, grades=None):
        if not name.strip():
            raise ValueError("name is required")
        self.name = name.strip()
        self.grades = []
        for g in grades or []:
            self.add_grade(g)
    def add_grade(self, grade):
        if not 0 <= grade <= 10:
            raise ValueError("grade must be between 0 and 10")
        self.grades.append(float(grade))
    @property
    def average(self):
        return sum(self.grades) / len(self.grades) if self.grades else 0.0
    @property
    def approved(self):
        return bool(self.grades) and self.average >= PASS_MARK
    def to_dict(self):
        return {"name": self.name, "grades": self.grades}

class GradeBook:
    def __init__(self):
        self.students = []
    def add(self, student):
        self.students.append(student)
    def save(self, path):
        pathlib.Path(path).write_text(json.dumps([s.to_dict() for s in self.students], indent=2))
    @classmethod
    def load(cls, path):
        book = cls()
        for data in json.loads(pathlib.Path(path).read_text()):
            book.add(Student(data["name"], data["grades"]))
        return book

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "demo":
    book = GradeBook()
    book.add(Student("Ana", [8, 7.5, 9]))
    book.add(Student("Bruno", [4, 5, 6]))
    for s in book.students:
        print(s.name, round(s.average, 2), "approved" if s.approved else "not approved")
