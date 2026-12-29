import abc
import argparse
import copy
import csv
import io
import json
import math
import pathlib
import statistics
import sys

MINIMUM_PASSING_AVERAGE = 6.0
DEFAULT_CLASS_NAME = "Default"
DEFAULT_SUBJECT_NAME = "General"
MAXIMUM_NAME_LENGTH = 100
REPORT_SORT_KEYS = (
    "name",
    "count",
    "mean",
    "median",
    "standard_deviation",
    "minimum",
    "maximum",
    "approval_rate",
)
CSV_HEADER_ALIASES = {
    "class": "class",
    "classroom": "class",
    "turma": "class",
    "student": "student",
    "aluno": "student",
    "name": "student",
    "nome": "student",
    "subject": "subject",
    "disciplina": "subject",
    "materia": "subject",
    "matéria": "subject",
    "grade": "grade",
    "nota": "grade",
    "value": "grade",
    "valor": "grade",
}


def normalized_text(text):
    stripped_text = text.strip()
    return stripped_text.casefold()


def parse_grade_text(text):
    cleaned_text = text.strip()
    decimal_text = cleaned_text.replace(",", ".")
    try:
        return float(decimal_text)
    except ValueError as error:
        raise ValueError(f"grade is not a number: {text!r}") from error


def sort_records(records, sort_by, descending):
    if sort_by not in REPORT_SORT_KEYS:
        valid_keys = ", ".join(REPORT_SORT_KEYS)
        raise ValueError(f"sort_by must be one of: {valid_keys}")
    by_name = sorted(records, key=lambda record: record["name"].casefold())
    if sort_by == "name":
        return list(reversed(by_name)) if descending else by_name
    return sorted(
        by_name,
        key=lambda record: record[sort_by],
        reverse=descending,
    )


def format_statistics_record(record):
    return (
        f"count={record['count']} mean={record['mean']:.2f} "
        f"median={record['median']:.2f} "
        f"stdev={record['standard_deviation']:.2f} "
        f"min={record['minimum']:.2f} max={record['maximum']:.2f} "
        f"approval={record['approval_rate'] * 100:.1f}%"
    )


class Label:
    def __init__(self, text, kind):
        if not isinstance(text, str):
            raise ValueError(f"{kind} name is required")
        stripped_text = text.strip()
        if not stripped_text:
            raise ValueError(f"{kind} name is required")
        if len(stripped_text) > MAXIMUM_NAME_LENGTH:
            raise ValueError(
                f"{kind} name must have at most {MAXIMUM_NAME_LENGTH} characters"
            )
        self._text = stripped_text

    def matches(self, text):
        if not isinstance(text, str):
            return False
        return normalized_text(self._text) == normalized_text(text)

    def record_into(self, record, key):
        record[key] = self._text

    def append_to(self, texts):
        texts.append(self._text)

    def prefix(self, line):
        return f"{self._text} {line}"

    def sort_key(self):
        return self._text.casefold()

    def __eq__(self, other):
        if type(other) is not type(self):
            return NotImplemented
        return normalized_text(self._text) == normalized_text(other._text)

    def __hash__(self):
        return hash((type(self).__name__, normalized_text(self._text)))


class StudentName(Label):
    def __init__(self, text):
        super().__init__(text, "student")


class SubjectName(Label):
    def __init__(self, text):
        super().__init__(text, "subject")


class ClassName(Label):
    def __init__(self, text):
        super().__init__(text, "class")


class ApprovalPolicy:
    def __init__(self, minimum_passing_average=MINIMUM_PASSING_AVERAGE):
        if isinstance(minimum_passing_average, bool) or not isinstance(
            minimum_passing_average, (int, float)
        ):
            raise ValueError("minimum passing average must be a number")
        numeric_value = float(minimum_passing_average)
        if not math.isfinite(numeric_value):
            raise ValueError("minimum passing average must be finite")
        if not 0 <= numeric_value <= 10:
            raise ValueError(
                "minimum passing average must be between 0 and 10"
            )
        self._minimum_passing_average = numeric_value

    def is_passing_average(self, average_value):
        return average_value >= self._minimum_passing_average

    def is_passing_grade(self, grade_value):
        return grade_value >= self._minimum_passing_average

    def record_into(self, record):
        record["minimum_passing_average"] = self._minimum_passing_average

    def __eq__(self, other):
        if type(other) is not ApprovalPolicy:
            return NotImplemented
        return (
            self._minimum_passing_average
            == other._minimum_passing_average
        )

    def __hash__(self):
        return hash(self._minimum_passing_average)


DEFAULT_APPROVAL_POLICY = ApprovalPolicy()


class Grade:
    def __init__(self, value):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("grade must be a number")
        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            raise ValueError("grade must be a finite number")
        if not 0 <= numeric_value <= 10:
            raise ValueError("grade must be between 0 and 10")
        self._value = numeric_value

    def add_to(self, total):
        return total + self._value

    def record_into(self, values):
        values.append(self._value)

    def is_passing(self, policy=DEFAULT_APPROVAL_POLICY):
        return policy.is_passing_grade(self._value)

    def __eq__(self, other):
        if type(other) is not Grade:
            return NotImplemented
        return self._value == other._value

    def __hash__(self):
        return hash(self._value)


class Average:
    def __init__(self, value):
        self._value = value

    def is_passing(self, policy=DEFAULT_APPROVAL_POLICY):
        return policy.is_passing_average(self._value)

    def matches(self, expected_value):
        return self._value == expected_value

    def describe_with(self, status):
        return f"{round(self._value, 2)} {status}"

    def __eq__(self, other):
        if type(other) is not Average:
            return NotImplemented
        return self._value == other._value

    def __hash__(self):
        return hash(self._value)


class Statistics:
    def __init__(self, values, approval_rate=None):
        numeric_values = list(values)
        self._record = self._build_record(numeric_values, approval_rate)

    @staticmethod
    def _build_record(values, approval_rate):
        if not values:
            return {
                "count": 0,
                "mean": 0.0,
                "median": 0.0,
                "standard_deviation": 0.0,
                "minimum": 0.0,
                "maximum": 0.0,
                "approval_rate": 0.0,
            }
        passing_values = [
            value
            for value in values
            if DEFAULT_APPROVAL_POLICY.is_passing_grade(value)
        ]
        resolved_approval_rate = approval_rate
        if resolved_approval_rate is None:
            resolved_approval_rate = len(passing_values) / len(values)
        return {
            "count": len(values),
            "mean": statistics.fmean(values),
            "median": statistics.median(values),
            "standard_deviation": statistics.pstdev(values),
            "minimum": min(values),
            "maximum": max(values),
            "approval_rate": resolved_approval_rate,
        }

    def to_record(self):
        return dict(self._record)

    def record_into(self, record):
        record.update(self._record)

    def describe(self):
        return format_statistics_record(self._record)

    def has_mean_of(self, expected_value):
        return math.isclose(self._record["mean"], expected_value)

    def is_passing(self, policy=DEFAULT_APPROVAL_POLICY):
        if self._record["count"] == 0:
            return False
        return policy.is_passing_average(self._record["mean"])

    def __eq__(self, other):
        if type(other) is not Statistics:
            return NotImplemented
        return self._record == other._record

    def __hash__(self):
        return hash(tuple(sorted(self._record.items())))


class Grades:
    def __init__(self, values=None):
        self._grades = []
        for value in values or []:
            self.add(Grade(value))

    def add(self, grade):
        self._grades.append(grade)

    def __len__(self):
        return len(self._grades)

    def is_empty(self):
        return not self._grades

    def values(self):
        values = []
        for grade in self._grades:
            grade.record_into(values)
        return values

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

    def statistics(self, approval_rate=None):
        return Statistics(self.values(), approval_rate)

    def record_into(self, record):
        record["grades"] = self.values()


class SubjectResult:
    def __init__(self, name, values=None):
        self._name = SubjectName(name)
        self._grades = Grades(values)

    def matches(self, subject_name):
        name = self._name
        return name.matches(subject_name)

    def add_grade(self, value):
        grades = self._grades
        grades.add(Grade(value))

    def is_passing(self):
        grades = self._grades
        return grades.is_passing()

    def has_grades(self):
        grades = self._grades
        return not grades.is_empty()

    def values(self):
        grades = self._grades
        return grades.values()

    def statistics(self):
        grades = self._grades
        approval_rate = 1.0 if grades.is_passing() else 0.0
        return grades.statistics(approval_rate)

    def record_into(self, subjects_record):
        name_record = {}
        name = self._name
        name.record_into(name_record, "name")
        grades = self._grades
        subjects_record[name_record["name"]] = grades.values()

    def append_name_to(self, texts):
        name = self._name
        name.append_to(texts)

    def describe(self):
        statistics_record = self.statistics()
        status = "approved" if self.is_passing() else "not approved"
        line = f"{statistics_record.describe()} {status}"
        name = self._name
        return name.prefix(line)

    def __eq__(self, other):
        if type(other) is not SubjectResult:
            return NotImplemented
        return self._name == other._name

    def __hash__(self):
        return hash(self._name)


class Subjects:
    def __init__(self):
        self._subjects = []

    def find(self, subject_name):
        for subject in self._subjects:
            if subject.matches(subject_name):
                return subject
        return None

    def ensure(self, subject_name):
        existing_subject = self.find(subject_name)
        if existing_subject is not None:
            return existing_subject
        subject = SubjectResult(subject_name)
        self._subjects.append(subject)
        return subject

    def add_subject(self, subject_name, values=None):
        if self.find(subject_name) is not None:
            raise ValueError(f"duplicate subject: {subject_name.strip()}")
        subject = SubjectResult(subject_name, values)
        self._subjects.append(subject)
        return subject

    def add_grade(self, subject_name, value):
        Grade(value)
        SubjectName(subject_name)
        subject = self.ensure(subject_name)
        subject.add_grade(value)

    def values(self):
        values = []
        for subject in self._subjects:
            values.extend(subject.values())
        return values

    def statistics(self):
        graded_subjects = [
            subject for subject in self._subjects if subject.has_grades()
        ]
        approval_rate = 0.0
        if graded_subjects:
            passing_subjects = [
                subject for subject in graded_subjects if subject.is_passing()
            ]
            approval_rate = len(passing_subjects) / len(graded_subjects)
        return Statistics(self.values(), approval_rate)

    def subject_statistics(self, subject_name):
        subject = self.find(subject_name)
        if subject is None:
            raise ValueError(f"subject not found: {subject_name}")
        return subject.statistics()

    def is_passing(self):
        values = self.values()
        if not values:
            return False
        return DEFAULT_APPROVAL_POLICY.is_passing_average(
            statistics.fmean(values)
        )

    def records(self):
        subjects_record = {}
        for subject in self._subjects:
            subject.record_into(subjects_record)
        return subjects_record

    def append_names_to(self, texts):
        for subject in self._subjects:
            subject.append_name_to(texts)

    def describe_lines(self):
        lines = []
        for subject in self._subjects:
            lines.append(subject.describe())
        return lines


class Student:
    def __init__(self, name, grades=None, subject=DEFAULT_SUBJECT_NAME):
        self._name = StudentName(name)
        self._subjects = Subjects()
        if grades:
            subjects = self._subjects
            subjects.add_subject(subject, grades)

    @staticmethod
    def from_record(record):
        if not isinstance(record, dict):
            raise ValueError("student record must be an object")
        student = Student(record.get("name"))
        subjects_record = record.get("subjects")
        if isinstance(subjects_record, dict):
            for subject_name, values in subjects_record.items():
                student.add_subject(subject_name, values)
            return student
        grades = record.get("grades") or []
        if grades:
            student.add_subject(DEFAULT_SUBJECT_NAME, grades)
        return student

    def has_name(self, name):
        student_name = self._name
        return student_name.matches(name)

    def name_sort_key(self):
        student_name = self._name
        return student_name.sort_key()

    def add_subject(self, subject_name, values=None):
        subjects = self._subjects
        return subjects.add_subject(subject_name, values)

    def ensure_subject(self, subject_name):
        subjects = self._subjects
        return subjects.ensure(subject_name)

    def add_grade(self, value, subject=DEFAULT_SUBJECT_NAME):
        subjects = self._subjects
        subjects.add_grade(subject, value)

    def is_approved(self):
        subjects = self._subjects
        return subjects.is_passing()

    def has_average_of(self, expected_value):
        values = self.values()
        average_value = statistics.fmean(values) if values else 0.0
        average = Average(average_value)
        return average.matches(expected_value)

    def values(self):
        subjects = self._subjects
        return subjects.values()

    def statistics(self):
        subjects = self._subjects
        return subjects.statistics()

    def subject_statistics(self, subject_name):
        subjects = self._subjects
        return subjects.subject_statistics(subject_name)

    def subject_names(self):
        names = []
        subjects = self._subjects
        subjects.append_names_to(names)
        return names

    def values_for_subject(self, subject_name):
        subjects = self._subjects
        subject = subjects.find(subject_name)
        if subject is None:
            return []
        return subject.values()

    def describe(self):
        status = "approved" if self.is_approved() else "not approved"
        values = self.values()
        average_value = statistics.fmean(values) if values else 0.0
        average = Average(average_value)
        line = average.describe_with(status)
        name = self._name
        return name.prefix(line)

    def describe_detailed(self):
        lines = [self.describe()]
        subjects = self._subjects
        for subject_line in subjects.describe_lines():
            lines.append(f"  {subject_line}")
        return "\n".join(lines)

    def to_record(self):
        record = {}
        name = self._name
        name.record_into(record, "name")
        subjects = self._subjects
        record["subjects"] = subjects.records()
        record["grades"] = self.values()
        return record

    def __eq__(self, other):
        if type(other) is not Student:
            return NotImplemented
        return self._name == other._name

    def __hash__(self):
        return hash(self._name)


class Students:
    def __init__(self):
        self._students = []

    def __len__(self):
        return len(self._students)

    def find(self, student_name):
        for student in self._students:
            if student.has_name(student_name):
                return student
        return None

    def add(self, student):
        name_record = student.to_record()
        if self.find(name_record["name"]) is not None:
            raise ValueError(f"duplicate student: {name_record['name']}")
        self._students.append(student)
        return student

    def ensure(self, student_name):
        existing_student = self.find(student_name)
        if existing_student is not None:
            return existing_student
        student = Student(student_name)
        self._students.append(student)
        return student

    def values(self):
        values = []
        for student in self._students:
            values.extend(student.values())
        return values

    def approval_rate(self):
        if not self._students:
            return 0.0
        approved_students = [
            student for student in self._students if student.is_approved()
        ]
        return len(approved_students) / len(self._students)

    def statistics(self):
        return Statistics(self.values(), self.approval_rate())

    def subject_statistics(self, subject_name):
        values = []
        graded_students = 0
        approved_students = 0
        for student in self._students:
            try:
                subject_statistics = student.subject_statistics(subject_name)
            except ValueError:
                continue
            subject_record = subject_statistics.to_record()
            if subject_record["count"] == 0:
                continue
            graded_students += 1
            if subject_statistics.is_passing():
                approved_students += 1
            values.extend(student.values_for_subject(subject_name))
        if graded_students == 0:
            raise ValueError(f"subject not found: {subject_name}")
        approval_rate = approved_students / graded_students
        return Statistics(values, approval_rate)

    def subject_names(self):
        names = []
        seen_names = set()
        for student in self._students:
            for subject_name in student.subject_names():
                normalized_name = normalized_text(subject_name)
                if normalized_name not in seen_names:
                    seen_names.add(normalized_name)
                    names.append(subject_name)
        return names

    def records(self):
        return [student.to_record() for student in self._students]

    def describe(self):
        lines = [student.describe() for student in self._students]
        return "\n".join(lines)


class ClassRoom:
    def __init__(self, name):
        self._name = ClassName(name)
        self._students = Students()

    def matches(self, class_name):
        name = self._name
        return name.matches(class_name)

    def name_text(self):
        record = {}
        name = self._name
        name.record_into(record, "name")
        return record["name"]

    def add_student(self, student):
        students = self._students
        return students.add(student)

    def ensure_student(self, student_name):
        students = self._students
        return students.ensure(student_name)

    def find_student(self, student_name):
        students = self._students
        return students.find(student_name)

    def add_grade(self, student_name, subject_name, value):
        Grade(value)
        StudentName(student_name)
        SubjectName(subject_name)
        student = self.ensure_student(student_name)
        student.add_grade(value, subject_name)
        return student

    def student_count(self):
        students = self._students
        return len(students)

    def statistics(self):
        students = self._students
        return students.statistics()

    def subject_statistics(self, subject_name):
        students = self._students
        return students.subject_statistics(subject_name)

    def subject_names(self):
        students = self._students
        return students.subject_names()

    def describe(self):
        students = self._students
        return students.describe()

    def to_record(self):
        record = {"name": self.name_text()}
        students = self._students
        record["students"] = students.records()
        return record

    def __eq__(self, other):
        if type(other) is not ClassRoom:
            return NotImplemented
        return self._name == other._name

    def __hash__(self):
        return hash(self._name)


class ClassRooms:
    def __init__(self):
        self._classes = []

    def find(self, class_name):
        for class_room in self._classes:
            if class_room.matches(class_name):
                return class_room
        return None

    def add_class(self, class_name):
        if self.find(class_name) is not None:
            raise ValueError(f"duplicate class: {class_name.strip()}")
        class_room = ClassRoom(class_name)
        self._classes.append(class_room)
        return class_room

    def ensure(self, class_name):
        existing_class = self.find(class_name)
        if existing_class is not None:
            return existing_class
        return self.add_class(class_name)

    def find_students(self, student_name, class_name=None):
        matches = []
        for class_room in self._classes:
            if class_name is not None and not class_room.matches(class_name):
                continue
            student = class_room.find_student(student_name)
            if student is not None:
                matches.append(student)
        return matches

    def records(self):
        return [class_room.to_record() for class_room in self._classes]

    def describe(self):
        lines = []
        for class_room in self._classes:
            description = class_room.describe()
            if description:
                lines.append(description)
        return "\n".join(lines)


def student_record_values(student_record):
    values = []
    subjects_record = student_record["subjects"]
    for subject_values in subjects_record.values():
        values.extend(subject_values)
    return values


def student_record_is_approved(student_record):
    values = student_record_values(student_record)
    if not values:
        return False
    return DEFAULT_APPROVAL_POLICY.is_passing_average(
        statistics.fmean(values)
    )


def subject_record_values(student_record, subject_name):
    subjects_record = student_record["subjects"]
    for recorded_name, values in subjects_record.items():
        if normalized_text(recorded_name) == normalized_text(subject_name):
            return recorded_name, values
    return None, None


class CrossAggregateStatisticsService:
    def overall_statistics(self, book_record):
        values = []
        student_total = 0
        approved_total = 0
        for class_record in book_record["classes"]:
            for student_record in class_record["students"]:
                student_total += 1
                if student_record_is_approved(student_record):
                    approved_total += 1
                values.extend(student_record_values(student_record))
        approval_rate = approved_total / student_total if student_total else 0.0
        return Statistics(values, approval_rate)

    def subject_statistics(self, book_record, subject_name, class_name=None):
        values = []
        graded_students = 0
        approved_students = 0
        for class_record in book_record["classes"]:
            if class_name is not None and normalized_text(
                class_record["name"]
            ) != normalized_text(class_name):
                continue
            for student_record in class_record["students"]:
                recorded_name, subject_values = subject_record_values(
                    student_record, subject_name
                )
                if not subject_values:
                    continue
                graded_students += 1
                subject_average = statistics.fmean(subject_values)
                if DEFAULT_APPROVAL_POLICY.is_passing_average(
                    subject_average
                ):
                    approved_students += 1
                values.extend(subject_values)
        if graded_students == 0:
            raise ValueError(f"subject not found: {subject_name}")
        approval_rate = approved_students / graded_students
        return Statistics(values, approval_rate)

    def subject_names(self, book_record):
        names = []
        seen_names = set()
        for class_record in book_record["classes"]:
            for student_record in class_record["students"]:
                subjects_record = student_record["subjects"]
                for subject_name in subjects_record:
                    normalized_name = normalized_text(subject_name)
                    if normalized_name not in seen_names:
                        seen_names.add(normalized_name)
                        names.append(subject_name)
        return names


class GradeBookReportingService:
    def __init__(self):
        self._statistics_service = CrossAggregateStatisticsService()

    def student_report_records(
        self, book_record, sort_by, descending, class_name, subject_name
    ):
        records = []
        for class_record in book_record["classes"]:
            if class_name is not None and normalized_text(
                class_record["name"]
            ) != normalized_text(class_name):
                continue
            for student_record in class_record["students"]:
                record = self._student_report_record(
                    class_record, student_record, subject_name
                )
                if record is not None:
                    records.append(record)
        return sort_records(records, sort_by, descending)

    def _student_report_record(
        self, class_record, student_record, subject_name
    ):
        record = {
            "class": class_record["name"],
            "name": student_record["name"],
        }
        if subject_name is None:
            record["subject"] = ""
            student_statistics = self._student_statistics(student_record)
            student_statistics.record_into(record)
            record["approved"] = student_record_is_approved(student_record)
            return record
        recorded_name, subject_values = subject_record_values(
            student_record, subject_name
        )
        if recorded_name is None:
            return None
        record["subject"] = subject_name
        subject_statistics = Statistics(subject_values)
        approval_rate = 1.0 if subject_statistics.is_passing() else 0.0
        subject_statistics = Statistics(subject_values, approval_rate)
        subject_statistics.record_into(record)
        record["approved"] = subject_statistics.is_passing()
        return record

    def _student_statistics(self, student_record):
        subjects_record = student_record["subjects"]
        graded_subjects = [
            values for values in subjects_record.values() if values
        ]
        approval_rate = 0.0
        if graded_subjects:
            passing_subjects = [
                values
                for values in graded_subjects
                if DEFAULT_APPROVAL_POLICY.is_passing_average(
                    statistics.fmean(values)
                )
            ]
            approval_rate = len(passing_subjects) / len(graded_subjects)
        return Statistics(
            student_record_values(student_record), approval_rate
        )

    def student_report(
        self, book_record, sort_by, descending, class_name, subject_name
    ):
        records = self.student_report_records(
            book_record, sort_by, descending, class_name, subject_name
        )
        if not records:
            return "No students."
        lines = []
        for record in records:
            status = "approved" if record["approved"] else "not approved"
            subject_part = f" | {record['subject']}" if record["subject"] else ""
            lines.append(
                f"{record['class']} | {record['name']}{subject_part} | "
                f"{format_statistics_record(record)} | {status}"
            )
        return "\n".join(lines)

    def class_report(self, book_record, sort_by, descending):
        records = []
        for class_record in book_record["classes"]:
            records.append(self._class_summary_record(class_record))
        sorted_records = sort_records(records, sort_by, descending)
        if not sorted_records:
            return "No classes."
        lines = []
        for record in sorted_records:
            lines.append(
                f"{record['name']} | students={record['students']} | "
                f"{format_statistics_record(record)}"
            )
        return "\n".join(lines)

    def _class_summary_record(self, class_record):
        values = []
        approved_students = 0
        student_records = class_record["students"]
        for student_record in student_records:
            if student_record_is_approved(student_record):
                approved_students += 1
            values.extend(student_record_values(student_record))
        approval_rate = 0.0
        if student_records:
            approval_rate = approved_students / len(student_records)
        record = {
            "class": class_record["name"],
            "name": class_record["name"],
            "subject": "",
            "students": len(student_records),
        }
        class_statistics = Statistics(values, approval_rate)
        class_statistics.record_into(record)
        record["approved"] = class_statistics.is_passing()
        return record

    def subject_report(self, book_record, sort_by, descending):
        records = []
        statistics_service = self._statistics_service
        for subject_name in statistics_service.subject_names(book_record):
            record = {
                "class": "",
                "name": subject_name,
                "subject": subject_name,
            }
            try:
                subject_statistics = statistics_service.subject_statistics(
                    book_record, subject_name
                )
            except ValueError:
                subject_statistics = Statistics([], 0.0)
            subject_statistics.record_into(record)
            record["approved"] = subject_statistics.is_passing()
            records.append(record)
        sorted_records = sort_records(records, sort_by, descending)
        if not sorted_records:
            return "No subjects."
        lines = []
        for record in sorted_records:
            lines.append(
                f"{record['name']} | {format_statistics_record(record)}"
            )
        return "\n".join(lines)


class ImportResult:
    def __init__(self, imported_count, errors):
        self._imported_count = imported_count
        self._errors = list(errors)

    def imported_count(self):
        return self._imported_count

    def errors(self):
        return list(self._errors)

    def has_errors(self):
        return bool(self._errors)

    def describe(self):
        lines = [f"Imported {self._imported_count} grade(s)."]
        for error in self._errors:
            lines.append(f"Error: {error}")
        return "\n".join(lines)


class GradeBook:
    def __init__(self):
        self._classes = ClassRooms()

    @staticmethod
    def load(path):
        path_object = pathlib.Path(path)
        if path_object.suffix.casefold() == ".csv":
            book = GradeBook()
            result = book.import_csv(path_object)
            if result.has_errors():
                raise ValueError(result.describe())
            return book
        repository = JsonGradeBookRepository(path_object)
        return repository.load()

    def add_class(self, class_name):
        classes = self._classes
        return classes.add_class(class_name)

    def ensure_class(self, class_name):
        classes = self._classes
        return classes.ensure(class_name)

    def find_class(self, class_name):
        classes = self._classes
        return classes.find(class_name)

    def require_class(self, class_name):
        class_room = self.find_class(class_name)
        if class_room is None:
            raise ValueError(f"class not found: {class_name}")
        return class_room

    def add(self, student, class_name=DEFAULT_CLASS_NAME):
        class_room = self.ensure_class(class_name)
        return class_room.add_student(student)

    def add_student(self, class_name, student):
        return self.add(student, class_name)

    def add_grade(self, class_name, student_name, subject_name, value):
        Grade(value)
        ClassName(class_name)
        StudentName(student_name)
        SubjectName(subject_name)
        class_room = self.ensure_class(class_name)
        return class_room.add_grade(student_name, subject_name, value)

    def describe(self):
        classes = self._classes
        return classes.describe()

    def records(self):
        classes = self._classes
        return {"classes": classes.records()}

    def class_names(self):
        book_record = self.records()
        return [
            class_record["name"] for class_record in book_record["classes"]
        ]

    def subject_names(self):
        service = CrossAggregateStatisticsService()
        return service.subject_names(self.records())

    def statistics(self):
        service = CrossAggregateStatisticsService()
        return service.overall_statistics(self.records())

    def class_statistics(self, class_name):
        class_room = self.require_class(class_name)
        return class_room.statistics()

    def subject_statistics(self, subject_name, class_name=None):
        if class_name is not None:
            class_room = self.require_class(class_name)
            return class_room.subject_statistics(subject_name)
        service = CrossAggregateStatisticsService()
        return service.subject_statistics(self.records(), subject_name)

    def student_statistics(
        self, student_name, class_name=None, subject_name=None
    ):
        classes = self._classes
        matches = classes.find_students(student_name, class_name)
        if not matches:
            raise ValueError(f"student not found: {student_name}")
        if len(matches) > 1:
            raise ValueError(
                f"student {student_name} exists in multiple classes; "
                "specify a class"
            )
        student = matches[0]
        if subject_name is None:
            return student.statistics()
        return student.subject_statistics(subject_name)

    def report_records(
        self, sort_by="name", descending=False, class_name=None, subject_name=None
    ):
        if class_name is not None:
            self.require_class(class_name)
        service = GradeBookReportingService()
        return service.student_report_records(
            self.records(), sort_by, descending, class_name, subject_name
        )

    def report(
        self, sort_by="name", descending=False, class_name=None, subject_name=None
    ):
        if class_name is not None:
            self.require_class(class_name)
        service = GradeBookReportingService()
        return service.student_report(
            self.records(), sort_by, descending, class_name, subject_name
        )

    def class_report(self, sort_by="name", descending=False):
        service = GradeBookReportingService()
        return service.class_report(self.records(), sort_by, descending)

    def subject_report(self, sort_by="name", descending=False):
        service = GradeBookReportingService()
        return service.subject_report(self.records(), sort_by, descending)

    def merge(self, other_book):
        other_records = other_book.records()
        for class_record in other_records["classes"]:
            class_room = self.ensure_class(class_record["name"])
            for student_record in class_record["students"]:
                student = class_room.ensure_student(student_record["name"])
                subjects_record = student_record["subjects"]
                for subject_name, values in subjects_record.items():
                    student.ensure_subject(subject_name)
                    for value in values:
                        student.add_grade(value, subject_name)

    def save(self, path):
        repository = JsonGradeBookRepository(path)
        repository.save(self)

    def export_csv(self, path):
        repository = CsvGradeBookRepository(path)
        repository.export_grades(self)

    def export_report_csv(
        self, path, sort_by="name", descending=False, class_name=None,
        subject_name=None
    ):
        repository = CsvGradeBookRepository(path)
        records = self.report_records(
            sort_by, descending, class_name, subject_name
        )
        repository.export_report(records)

    def import_csv(self, path, strict=False):
        repository = CsvGradeBookRepository(path)
        temporary_book, result = repository.import_grades()
        if strict and result.has_errors():
            return result
        self.merge(temporary_book)
        return result

    def import_json(self, path, strict=False):
        repository = JsonGradeBookRepository(path)
        temporary_book, result = repository.import_book()
        if strict and result.has_errors():
            return result
        self.merge(temporary_book)
        return result


class GradeBookRepository(abc.ABC):
    @abc.abstractmethod
    def save(self, book):
        raise NotImplementedError

    @abc.abstractmethod
    def load(self):
        raise NotImplementedError


class JsonGradeBookRepository(GradeBookRepository):
    def __init__(self, path):
        self._path = pathlib.Path(path)

    def save(self, book):
        text = json.dumps(book.records(), indent=2, ensure_ascii=False)
        path = self._path
        path.write_text(text + "\n", encoding="utf-8")

    def load(self):
        book, result = self.import_book()
        if result.has_errors():
            raise ValueError(result.describe())
        return book

    def import_book(self):
        path = self._path
        text = path.read_text(encoding="utf-8-sig")
        try:
            data = json.loads(text)
        except json.JSONDecodeError as error:
            message = f"line {error.lineno}: invalid JSON: {error.msg}"
            return GradeBook(), ImportResult(0, [message])
        importer = JsonBookImporter(data)
        return importer.import_book()


class JsonBookImporter:
    def __init__(self, data):
        self._data = data
        self._book = GradeBook()
        self._errors = []
        self._imported_count = 0

    def import_book(self):
        data = self._data
        if isinstance(data, list):
            self._import_students(data, DEFAULT_CLASS_NAME, "students")
            return self._result()
        if isinstance(data, dict) and isinstance(data.get("classes"), list):
            self._import_classes(data["classes"])
            return self._result()
        if isinstance(data, dict) and isinstance(data.get("students"), list):
            self._import_students(data["students"], DEFAULT_CLASS_NAME, "students")
            return self._result()
        self._errors.append(
            "line 1: JSON must be a list of students or an object "
            "with 'classes' or 'students'"
        )
        return self._result()

    def _result(self):
        return self._book, ImportResult(self._imported_count, self._errors)

    def _import_classes(self, class_records):
        seen_class_names = set()
        for index, class_record in enumerate(class_records):
            location = f"classes[{index}]"
            if not isinstance(class_record, dict):
                self._errors.append(f"{location}: class must be an object")
                continue
            class_name = class_record.get("name")
            try:
                validated_name = ClassName(class_name)
            except ValueError as error:
                self._errors.append(f"{location}: {error}")
                continue
            name_record = {}
            validated_name.record_into(name_record, "name")
            normalized_name = normalized_text(name_record["name"])
            if normalized_name in seen_class_names:
                self._errors.append(
                    f"{location}: duplicate class: {name_record['name']}"
                )
            seen_class_names.add(normalized_name)
            student_records = class_record.get("students")
            if not isinstance(student_records, list):
                self._errors.append(f"{location}: students must be a list")
                continue
            self._book.ensure_class(name_record["name"])
            self._import_students(
                student_records, name_record["name"], f"{location}.students"
            )

    def _import_students(self, student_records, class_name, location_prefix):
        class_room = self._book.ensure_class(class_name)
        seen_student_names = set()
        for index, student_record in enumerate(student_records):
            location = f"{location_prefix}[{index}]"
            if not isinstance(student_record, dict):
                self._errors.append(f"{location}: student must be an object")
                continue
            try:
                validated_name = StudentName(student_record.get("name"))
            except ValueError as error:
                self._errors.append(f"{location}: {error}")
                continue
            name_record = {}
            validated_name.record_into(name_record, "name")
            normalized_name = normalized_text(name_record["name"])
            if normalized_name in seen_student_names:
                self._errors.append(
                    f"{location}: duplicate student: {name_record['name']}"
                )
                continue
            seen_student_names.add(normalized_name)
            student = class_room.ensure_student(name_record["name"])
            self._import_student_subjects(student, student_record, location)

    def _import_student_subjects(self, student, student_record, location):
        subjects_record = student_record.get("subjects")
        if subjects_record is None and "grades" in student_record:
            subjects_record = {DEFAULT_SUBJECT_NAME: student_record["grades"]}
        if subjects_record is None:
            return
        if isinstance(subjects_record, list):
            subjects_record = self._subjects_list_to_record(
                subjects_record, location
            )
        if not isinstance(subjects_record, dict):
            self._errors.append(f"{location}.subjects: subjects must be an object")
            return
        for subject_name, values in subjects_record.items():
            subject_location = f"{location}.subjects.{subject_name}"
            try:
                student.ensure_subject(subject_name)
            except ValueError as error:
                self._errors.append(f"{subject_location}: {error}")
                continue
            if not isinstance(values, list):
                self._errors.append(
                    f"{subject_location}: grades must be a list"
                )
                continue
            for grade_index, value in enumerate(values):
                try:
                    student.add_grade(value, subject_name)
                    self._imported_count += 1
                except ValueError as error:
                    self._errors.append(
                        f"{subject_location}[{grade_index}]: {error}"
                    )

    def _subjects_list_to_record(self, subject_records, location):
        subjects_record = {}
        seen_subject_names = set()
        for index, subject_record in enumerate(subject_records):
            subject_location = f"{location}.subjects[{index}]"
            if not isinstance(subject_record, dict):
                self._errors.append(
                    f"{subject_location}: subject must be an object"
                )
                continue
            subject_name = subject_record.get("name")
            try:
                validated_name = SubjectName(subject_name)
            except ValueError as error:
                self._errors.append(f"{subject_location}: {error}")
                continue
            name_record = {}
            validated_name.record_into(name_record, "name")
            normalized_name = normalized_text(name_record["name"])
            if normalized_name in seen_subject_names:
                self._errors.append(
                    f"{subject_location}: duplicate subject: "
                    f"{name_record['name']}"
                )
                continue
            seen_subject_names.add(normalized_name)
            subjects_record[name_record["name"]] = subject_record.get("grades")
        return subjects_record


def safe_csv_text(value):
    text = str(value)
    if text.lstrip("'").lstrip()[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def original_csv_text(text):
    if text[:1] == "'" and safe_csv_text(text[1:]) == text:
        return text[1:]
    return text


class CsvGradeBookRepository(GradeBookRepository):
    def __init__(self, path):
        self._path = pathlib.Path(path)

    def save(self, book):
        self.export_grades(book)

    def load(self):
        book, result = self.import_grades()
        if result.has_errors():
            raise ValueError(result.describe())
        return book

    def export_grades(self, book):
        rows = []
        records = book.records()
        for class_record in records["classes"]:
            for student_record in class_record["students"]:
                rows.extend(self._student_rows(class_record, student_record))
        path = self._path
        with path.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(
                csv_file, fieldnames=["class", "student", "subject", "grade"]
            )
            writer.writeheader()
            writer.writerows(rows)

    @staticmethod
    def _student_rows(class_record, student_record):
        rows = []
        subjects_record = student_record["subjects"]
        if not subjects_record:
            rows.append(
                {
                    "class": safe_csv_text(class_record["name"]),
                    "student": safe_csv_text(student_record["name"]),
                    "subject": "",
                    "grade": "",
                }
            )
            return rows
        for subject_name, values in subjects_record.items():
            if not values:
                rows.append(
                    {
                        "class": safe_csv_text(class_record["name"]),
                        "student": safe_csv_text(student_record["name"]),
                        "subject": safe_csv_text(subject_name),
                        "grade": "",
                    }
                )
            for value in values:
                rows.append(
                    {
                        "class": safe_csv_text(class_record["name"]),
                        "student": safe_csv_text(student_record["name"]),
                        "subject": safe_csv_text(subject_name),
                        "grade": value,
                    }
                )
        return rows

    def export_report(self, records):
        fieldnames = [
            "class",
            "student",
            "subject",
            "count",
            "mean",
            "median",
            "standard_deviation",
            "minimum",
            "maximum",
            "approval_rate",
            "approved",
        ]
        path = self._path
        with path.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
            writer.writeheader()
            for record in records:
                writer.writerow(
                    {
                        "class": safe_csv_text(record["class"]),
                        "student": safe_csv_text(record["name"]),
                        "subject": safe_csv_text(record["subject"]),
                        "count": record["count"],
                        "mean": round(record["mean"], 4),
                        "median": round(record["median"], 4),
                        "standard_deviation": round(
                            record["standard_deviation"], 4
                        ),
                        "minimum": record["minimum"],
                        "maximum": record["maximum"],
                        "approval_rate": round(record["approval_rate"], 4),
                        "approved": str(record["approved"]).lower(),
                    }
                )

    def import_grades(self):
        path = self._path
        text = path.read_text(encoding="utf-8-sig")
        if not text.strip():
            error = "line 1: CSV file is empty"
            return GradeBook(), ImportResult(0, [error])
        dialect = self._detect_dialect(text)
        reader = csv.DictReader(
            io.StringIO(text),
            delimiter=dialect.delimiter,
            skipinitialspace=True,
        )
        field_map = self._field_map(reader.fieldnames)
        if field_map is None:
            error = (
                "line 1: CSV header must include class, student, "
                "subject and grade (or turma, aluno, disciplina, nota)"
            )
            return GradeBook(), ImportResult(0, [error])
        book = GradeBook()
        errors = []
        imported_count = 0
        for row in reader:
            line_number = reader.line_num
            outcome = self._import_row(book, row, field_map, line_number)
            if isinstance(outcome, str):
                errors.append(outcome)
            if outcome is True:
                imported_count += 1
        return book, ImportResult(imported_count, errors)

    @staticmethod
    def _detect_dialect(text):
        try:
            sniffer = csv.Sniffer()
            return sniffer.sniff(text[:4096], delimiters=",;\t")
        except csv.Error:
            return csv.excel

    @staticmethod
    def _field_map(fieldnames):
        if not fieldnames:
            return None
        field_map = {}
        for fieldname in fieldnames:
            if fieldname is None:
                continue
            normalized_field = normalized_text(fieldname)
            canonical_field = CSV_HEADER_ALIASES.get(normalized_field)
            if canonical_field is not None:
                field_map[canonical_field] = fieldname
        required_fields = {"class", "student", "subject", "grade"}
        if set(field_map) != required_fields:
            return None
        return field_map

    @staticmethod
    def _import_row(book, row, field_map, line_number):
        if None in row and row[None]:
            return f"line {line_number}: too many columns"
        values = {}
        for canonical_field, fieldname in field_map.items():
            raw_value = row.get(fieldname)
            values[canonical_field] = (
                original_csv_text(raw_value.strip()) if raw_value else ""
            )
        if not any(values.values()):
            return False
        if not values["class"] or not values["student"]:
            return f"line {line_number}: class and student are required"
        if not values["subject"] and not values["grade"]:
            try:
                class_room = book.ensure_class(values["class"])
                class_room.ensure_student(values["student"])
            except ValueError as error:
                return f"line {line_number}: {error}"
            return False
        if not values["subject"] or not values["grade"]:
            return (
                f"line {line_number}: subject and grade must be "
                "provided together"
            )
        try:
            grade_value = parse_grade_text(values["grade"])
            book.add_grade(
                values["class"],
                values["student"],
                values["subject"],
                grade_value,
            )
        except ValueError as error:
            return f"line {line_number}: {error}"
        return True


class InMemoryGradeBookRepository(GradeBookRepository):
    def __init__(self):
        self._book_record = {"classes": []}

    def save(self, book):
        self._book_record = copy.deepcopy(book.records())

    def load(self):
        importer = JsonBookImporter(copy.deepcopy(self._book_record))
        book, result = importer.import_book()
        if result.has_errors():
            raise ValueError(result.describe())
        return book


JsonGradeBookStorage = JsonGradeBookRepository
CsvGradeBookStorage = CsvGradeBookRepository


class GradeBookApplicationService:
    def __init__(self, book=None):
        self._book = book if book is not None else GradeBook()

    @staticmethod
    def open_book(input_path):
        if input_path is None:
            return GradeBookApplicationService(build_demo_book())
        return GradeBookApplicationService(GradeBook.load(input_path))

    def add_grade(self, class_name, student_name, subject_name, value):
        book = self._book
        return book.add_grade(class_name, student_name, subject_name, value)

    def report(
        self, summary="students", sort_by="name", descending=False,
        class_name=None, subject_name=None
    ):
        book = self._book
        if summary == "classes":
            return book.class_report(sort_by, descending)
        if summary == "subjects":
            return book.subject_report(sort_by, descending)
        return book.report(sort_by, descending, class_name, subject_name)

    def statistics_for(
        self, class_name=None, subject_name=None, student_name=None
    ):
        book = self._book
        if student_name is not None:
            student_statistics = book.student_statistics(
                student_name, class_name, subject_name
            )
            return student_name, student_statistics
        if subject_name is not None:
            subject_statistics = book.subject_statistics(
                subject_name, class_name
            )
            return subject_name, subject_statistics
        if class_name is not None:
            return class_name, book.class_statistics(class_name)
        return "Overall", book.statistics()

    def import_from(self, input_path, strict=False):
        path_object = pathlib.Path(input_path)
        suffix = path_object.suffix.casefold()
        if suffix not in (".csv", ".json"):
            raise ValueError("input file must end with .csv or .json")
        book = self._book
        if suffix == ".csv":
            return book.import_csv(path_object, strict=strict)
        return book.import_json(path_object, strict=strict)

    def export_to(
        self, output_path, report=False, sort_by="name", descending=False,
        class_name=None, subject_name=None
    ):
        book = self._book
        if report:
            book.export_report_csv(
                output_path, sort_by, descending, class_name, subject_name
            )
            return
        book.export_csv(output_path)

    def save(self, output_path):
        book = self._book
        book.save(output_path)

    def records(self):
        book = self._book
        return book.records()


def build_demo_book():
    book = GradeBook()
    book.add_grade("Class A", "Ana", "Mathematics", 8)
    book.add_grade("Class A", "Ana", "Mathematics", 7.5)
    book.add_grade("Class A", "Ana", "Mathematics", 9)
    book.add_grade("Class A", "Ana", "History", 9)
    book.add_grade("Class A", "Ana", "History", 8)
    book.add_grade("Class A", "Bruno", "Mathematics", 4)
    book.add_grade("Class A", "Bruno", "Mathematics", 5)
    book.add_grade("Class A", "Bruno", "History", 6)
    book.add_grade("Class B", "Carla", "Mathematics", 10)
    book.add_grade("Class B", "Carla", "Mathematics", 9)
    book.add_grade("Class B", "Diego", "History", 5)
    book.add_grade("Class B", "Diego", "History", 7)
    return book


def build_argument_parser():
    parser = argparse.ArgumentParser(
        prog="grades.py",
        description="Student grades with classes, subjects and statistics.",
    )
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("demo", help="Show a demonstration report")

    report_parser = subparsers.add_parser("report", help="Show a sorted report")
    report_parser.add_argument("--input", help="Input .json or .csv file")
    report_parser.add_argument(
        "--summary",
        choices=["students", "classes", "subjects"],
        default="students",
    )
    report_parser.add_argument("--sort", choices=REPORT_SORT_KEYS, default="name")
    report_parser.add_argument("--descending", action="store_true")
    report_parser.add_argument("--class", dest="class_name")
    report_parser.add_argument("--subject", dest="subject_name")

    stats_parser = subparsers.add_parser("stats", help="Show statistics")
    stats_parser.add_argument("--input", help="Input .json or .csv file")
    stats_parser.add_argument("--class", dest="class_name")
    stats_parser.add_argument("--subject", dest="subject_name")
    stats_parser.add_argument("--student", dest="student_name")

    import_parser = subparsers.add_parser(
        "import", help="Import CSV or JSON into a JSON grade book"
    )
    import_parser.add_argument("--input", required=True)
    import_parser.add_argument("--output", required=True)
    import_parser.add_argument("--strict", action="store_true")

    export_parser = subparsers.add_parser(
        "export", help="Export a grade book to CSV"
    )
    export_parser.add_argument("--input", required=True)
    export_parser.add_argument("--output", required=True)
    export_parser.add_argument("--report", action="store_true")
    export_parser.add_argument("--sort", choices=REPORT_SORT_KEYS, default="name")
    export_parser.add_argument("--descending", action="store_true")
    export_parser.add_argument("--class", dest="class_name")
    export_parser.add_argument("--subject", dest="subject_name")

    add_parser = subparsers.add_parser("add", help="Add grades and save as JSON")
    add_parser.add_argument("--input", help="Existing .json or .csv file")
    add_parser.add_argument("--output", required=True)
    add_parser.add_argument("--class", dest="class_name", required=True)
    add_parser.add_argument("--student", dest="student_name", required=True)
    add_parser.add_argument("--subject", dest="subject_name", required=True)
    add_parser.add_argument("--grade", dest="grades", action="append", required=True)
    return parser


def run_report_command(arguments):
    service = GradeBookApplicationService.open_book(arguments.input)
    print(
        service.report(
            arguments.summary,
            arguments.sort,
            arguments.descending,
            arguments.class_name,
            arguments.subject_name,
        )
    )
    return 0


def run_stats_command(arguments):
    service = GradeBookApplicationService.open_book(arguments.input)
    label, statistics_result = service.statistics_for(
        arguments.class_name,
        arguments.subject_name,
        arguments.student_name,
    )
    print(f"{label} | {statistics_result.describe()}")
    return 0


def run_import_command(arguments):
    service = GradeBookApplicationService()
    result = service.import_from(arguments.input, strict=arguments.strict)
    print(result.describe())
    if arguments.strict and result.has_errors():
        return 1
    service.save(arguments.output)
    return 1 if result.has_errors() else 0


def run_export_command(arguments):
    service = GradeBookApplicationService.open_book(arguments.input)
    service.export_to(
        arguments.output,
        arguments.report,
        arguments.sort,
        arguments.descending,
        arguments.class_name,
        arguments.subject_name,
    )
    return 0


def run_add_command(arguments):
    service = GradeBookApplicationService()
    if arguments.input is not None:
        service = GradeBookApplicationService.open_book(arguments.input)
    for grade_text in arguments.grades:
        grade_value = parse_grade_text(grade_text)
        service.add_grade(
            arguments.class_name,
            arguments.student_name,
            arguments.subject_name,
            grade_value,
        )
    service.save(arguments.output)
    print(
        service.report(
            class_name=arguments.class_name,
            subject_name=arguments.subject_name,
        )
    )
    return 0


def main(argv=None):
    parser = build_argument_parser()
    arguments = parser.parse_args(argv)
    if arguments.command is None or arguments.command == "demo":
        service = GradeBookApplicationService(build_demo_book())
        print(service.report(sort_by="mean", descending=True))
        print()
        print(service.report(summary="classes", sort_by="mean", descending=True))
        print()
        print(
            service.report(
                summary="subjects", sort_by="mean", descending=True
            )
        )
        return 0
    try:
        if arguments.command == "report":
            return run_report_command(arguments)
        if arguments.command == "stats":
            return run_stats_command(arguments)
        if arguments.command == "import":
            return run_import_command(arguments)
        if arguments.command == "export":
            return run_export_command(arguments)
        if arguments.command == "add":
            return run_add_command(arguments)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
