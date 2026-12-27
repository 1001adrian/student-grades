import json
import pathlib
import sys

MINIMUM_PASSING_AVERAGE = 6.0


class StudentName:
    def __init__(self, text):
        stripped_text = text.strip()
        if not stripped_text:
            raise ValueError("name is required")
        self._text = stripped_text

    def record_into(self, record):
        record["name"] = self._text

    def prefix(self, line):
        return f"{self._text} {line}"


class Grade:
    def __init__(self, value):
        if not 0 <= value <= 10:
            raise ValueError("grade must be between 0 and 10")
        self._value = float(value)

    def add_to(self, total):
        return total + self._value

    def record_into(self, values):
        value = self._value
        values.append(value)


class Average:
    def __init__(self, value):
        self._value = value

    def is_passing(self):
        return self._value >= MINIMUM_PASSING_AVERAGE

    def matches(self, expected_value):
        return self._value == expected_value

    def describe_with(self, status):
        return f"{round(self._value, 2)} {status}"


class Grades:
    def __init__(self, values=None):
        self._grades = []
        for value in values or []:
            self.add(Grade(value))

    def add(self, grade):
        collection = self._grades
        collection.append(grade)

    def average(self):
        if not self._grades:
            return Average(0.0)
        total = 0.0
        for grade in self._grades:
            total = grade.add_to(total)
        return Average(total / len(self._grades))

    def is_passing(self):
        if not self._grades:
            return False
        average = self.average()
        return average.is_passing()

    def record_into(self, record):
        values = []
        for grade in self._grades:
            grade.record_into(values)
        record["grades"] = values


class Student:
    def __init__(self, name, grades=None):
        self._name = StudentName(name)
        self._grades = Grades(grades)

    @staticmethod
    def from_record(record):
        return Student(record["name"], record["grades"])

    def add_grade(self, value):
        grades = self._grades
        grades.add(Grade(value))

    def is_approved(self):
        grades = self._grades
        return grades.is_passing()

    def has_average_of(self, expected_value):
        grades = self._grades
        average = grades.average()
        return average.matches(expected_value)

    def describe(self):
        status = "not approved"
        if self.is_approved():
            status = "approved"
        grades = self._grades
        average = grades.average()
        line = average.describe_with(status)
        name = self._name
        return name.prefix(line)

    def to_record(self):
        record = {}
        name = self._name
        name.record_into(record)
        grades = self._grades
        grades.record_into(record)
        return record


class Students:
    def __init__(self):
        self._students = []

    def add(self, student):
        collection = self._students
        collection.append(student)

    def records(self):
        records = []
        for student in self._students:
            record = student.to_record()
            records.append(record)
        return records

    def describe(self):
        lines = []
        for student in self._students:
            line = student.describe()
            lines.append(line)
        return "\n".join(lines)


class GradeBook:
    def __init__(self):
        self._students = Students()

    @staticmethod
    def load(path):
        storage = JsonGradeBookStorage(path)
        return storage.load()

    def add(self, student):
        students = self._students
        students.add(student)

    def describe(self):
        students = self._students
        return students.describe()

    def records(self):
        students = self._students
        return students.records()

    def save(self, path):
        storage = JsonGradeBookStorage(path)
        storage.save(self)


class JsonGradeBookStorage:
    def __init__(self, path):
        path_object = pathlib.Path(path)
        self._path = path_object

    def save(self, book):
        records = book.records()
        text = json.dumps(records, indent=2)
        path = self._path
        path.write_text(text)

    def load(self):
        path = self._path
        text = path.read_text()
        records = json.loads(text)
        book = GradeBook()
        for record in records:
            student = Student.from_record(record)
            book.add(student)
        return book


def main():
    arguments = sys.argv
    if len(arguments) < 2:
        return
    if arguments[1] != "demo":
        return
    book = GradeBook()
    book.add(Student("Ana", [8, 7.5, 9]))
    book.add(Student("Bruno", [4, 5, 6]))
    print(book.describe())


if __name__ == "__main__":
    main()
