<div align="center">

# 🎓 Student Grades

### Classes, subjects, statistics and reports — over a domain model, not a spreadsheet script.

[![CI](https://github.com/1001adrian/student-grades/actions/workflows/ci.yml/badge.svg)](https://github.com/1001adrian/student-grades/actions/workflows/ci.yml) ![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white) ![66 tests](https://img.shields.io/badge/tests-66%20passing-brightgreen) ![Zero dependencies](https://img.shields.io/badge/dependencies-none%20(stdlib%20only)-blue) ![DDD + Object Calisthenics](https://img.shields.io/badge/design-DDD%20%2B%20Object%20Calisthenics-purple)

</div>

Grades look simple until you need statistics per student, per subject, per
class and across classes — sortable every way, importable from the messy
CSVs real schools produce, and validated so a `NaN` or a grade of 11 can
never slip in. This grade book does all of that with **zero dependencies**,
a **DDD core** (aggregates, value objects, repositories, reporting services)
shaped by **Object Calisthenics**, and **66 tests** with CI on every push.
The code has no comments; names and this README carry the explanation.

**✨ Highlights**

- 📊 **Statistics at every level** — count, mean, median, population standard
  deviation, min, max and approval rate, per student/class/subject/overall
- 🔀 **Sortable, filterable reports** — by any metric, either direction,
  narrowed by class and/or subject
- 🇧🇷 **Imports that survive reality** — English or Portuguese headers,
  comma/semicolon/tab delimiters, comma decimals (`8,5`), per-line errors
  with valid rows still imported (or `--strict` rolls everything back)
- 🛡️ **Validation with teeth** — booleans, strings, `NaN` and infinities are
  not grades; duplicates are rejected case-insensitively
- 🔁 **Backward compatible** — the original `Student("Ana", [8, 7.5, 9])` API
  and legacy JSON files still work

## 🏗️ Architecture

```mermaid
flowchart TD
    CLI["Interface — argparse CLI<br/>report · stats · add · import · export"] --> App["Application<br/>GradeBookApplicationService"]
    App --> Domain["Domain — GradeBook · ClassRoom aggregates<br/>Student · SubjectResult · Grade · Statistics"]
    App --> Services["Domain services<br/>reporting · cross-aggregate statistics"]
    App --> Port["Port — GradeBookRepository"]
    Port --> Infra["Infrastructure<br/>JSON · CSV · in-memory repositories"]
```

## ⚡ Try it in 30 seconds

```bash
python3 grades.py demo
python3 grades.py report --sort mean --descending
python3 grades.py stats --subject Mathematics
python3 -m unittest discover -v
```

> **📌 About this project — proudly, and honestly.** Built in **December
> 2026** as a teaching/study project and portfolio piece, drawing on subjects
> I teach (web programming, REST APIs, relational databases, C# for
> beginners). It is not production software, has no clients, and was not
> developed over months — the evolution described below happened in study
> sessions in that same month. The point is the engineering on display: read
> the code and judge the design, the tests and the trade-offs for yourself.

---

## Features

- Multiple classes and subjects, with grades grouped by subject per student.
- Statistics per student, per student+subject, per class, per subject
  (inside one class or across all classes) and overall: count, mean,
  median, population standard deviation, minimum, maximum and approval rate.
- Sortable reports (students, classes, subjects) by name, count, mean,
  median, standard deviation, minimum, maximum or approval rate, ascending
  or descending, optionally filtered by class and/or subject.
- CSV export (re-importable grade rows) and CSV report export (one summary
  row per student). CSV import accepts English or Portuguese headers,
  comma/semicolon/tab delimiters and comma decimals (`8,5`).
- JSON persistence and import, including the original legacy format
  (`[{"name": "Ana", "grades": [8, 9]}]`).
- Import validation with per-line (CSV) or per-location (JSON) errors:
  valid rows are imported and invalid rows are reported, or `--strict`
  rolls the whole import back.
- Complete validation: grades must be finite numbers between 0 and 10
  (booleans, strings, `NaN` and infinities are rejected), class/student/
  subject names must be non-empty, and duplicate classes, duplicate
  students inside a class and duplicate subjects for a student are
  rejected (case-insensitively). The same student name in different
  classes is allowed.
- Backward-compatible core API: `Student("Ana", [8, 7.5, 9]).describe()`
  still returns `"Ana 8.17 approved"`, and old JSON files still load.

## Quick start

Requires Python 3.10+; no third-party dependencies.

```bash
python3 grades.py demo
python3 -m unittest -v
```

`demo` prints student, class and subject reports for built-in sample data:

```text
Class B | Carla | count=2 mean=9.50 median=9.50 stdev=0.50 min=9.00 max=10.00 approval=100.0% | approved
Class A | Ana | count=5 mean=8.30 median=8.00 stdev=0.60 min=7.50 max=9.00 approval=100.0% | approved
Class B | Diego | count=2 mean=6.00 median=6.00 stdev=1.00 min=5.00 max=7.00 approval=100.0% | approved
Class A | Bruno | count=3 mean=5.00 median=5.00 stdev=0.82 min=4.00 max=6.00 approval=50.0% | not approved

Class B | students=2 | count=4 mean=7.75 median=8.00 stdev=1.92 min=5.00 max=10.00 approval=100.0%
Class A | students=2 | count=8 mean=7.06 median=7.75 stdev=1.74 min=4.00 max=9.00 approval=50.0%

Mathematics | count=7 mean=7.50 median=8.00 stdev=2.05 min=4.00 max=10.00 approval=66.7%
History | count=5 mean=7.00 median=7.00 stdev=1.41 min=5.00 max=9.00 approval=100.0%
```

## Command line

```bash
# Reports (without --input, the demo data is used)
python3 grades.py report --sort mean --descending
python3 grades.py report --summary classes --sort mean --descending
python3 grades.py report --summary subjects --sort approval_rate
python3 grades.py report --input book.json --class "Class A" --subject Mathematics

# Statistics
python3 grades.py stats
python3 grades.py stats --subject Mathematics
python3 grades.py stats --input book.json --student Ana --class "Class A"

# Add grades and save a JSON grade book
python3 grades.py add --output book.json --class "Class A" \
  --student Ana --subject Mathematics --grade 8 --grade 10

# Import CSV/JSON into a JSON grade book (partial import reports bad lines)
python3 grades.py import --input notas.csv --output book.json
python3 grades.py import --input notas.csv --output book.json --strict

# Export grade rows, or a sorted summary report
python3 grades.py export --input book.json --output grades.csv
python3 grades.py export --input book.json --output report.csv \
  --report --sort mean --descending
```

Exit codes: `0` success; `1` import finished with row errors (the valid
rows were saved, unless `--strict`, in which case nothing is saved);
`2` invalid arguments, unreadable file or a domain error such as an
unknown class/subject/student.

Example with a Brazilian-style CSV (`notas.csv`):

```csv
turma;aluno;disciplina;nota
Turma A;Ana;Matemática;8,5
Turma A;Ana;Matemática;9,5
Turma A;Bruno;Matemática;4,0
Turma A;Bruno;História;11
```

```bash
$ python3 grades.py import --input notas.csv --output book.json
Imported 3 grade(s).
Error: line 5: grade must be between 0 and 10
$ python3 grades.py report --input book.json --sort mean --descending
Turma A | Ana | count=2 mean=9.00 median=9.00 stdev=0.50 min=8.50 max=9.50 approval=100.0% | approved
Turma A | Bruno | count=1 mean=4.00 median=4.00 stdev=0.00 min=4.00 max=4.00 approval=0.0% | not approved
```

## Python API

```python
from grades import GradeBook, Student

book = GradeBook()
book.add_grade("Class A", "Ana", "Mathematics", 8)
book.add_grade("Class A", "Ana", "Mathematics", 10)
book.add_grade("Class A", "Bruno", "Mathematics", 5)

print(book.report(sort_by="mean", descending=True))
print(book.subject_statistics("Mathematics").describe())
print(Student("Ana", [8, 7.5, 9]).describe())
```

```text
Class A | Ana | count=2 mean=9.00 median=9.00 stdev=1.00 min=8.00 max=10.00 approval=100.0% | approved
Class A | Bruno | count=1 mean=5.00 median=5.00 stdev=0.00 min=5.00 max=5.00 approval=0.0% | not approved
count=3 mean=7.67 median=8.00 stdev=2.05 min=5.00 max=10.00 approval=50.0%
Ana 8.17 approved
```

Other useful entry points: `book.class_statistics(name)`,
`book.student_statistics(name, class_name=None, subject_name=None)`,
`book.statistics()`, `book.class_report(...)`, `book.subject_report(...)`,
`book.save(path)`, `GradeBook.load(path)` (JSON or CSV by extension),
`book.import_csv(path, strict=False)`, `book.import_json(path, strict=False)`,
`book.export_csv(path)` and `book.export_report_csv(path, ...)`.
Import methods return an `ImportResult` with `imported_count()`,
`errors()`, `has_errors()` and `describe()`.

## Data formats

CSV grade rows (export preserves insertion order, so a CSV round trip
keeps the same records; a row with empty subject and grade registers a
student with no grades yet):

```csv
class,student,subject,grade
Class A,Ana,Mathematics,8.0
Class A,Ana,Mathematics,10.0
```

Portuguese headers `turma,aluno,disciplina,nota` are accepted on import,
as are `;`/tab delimiters and comma decimals. Repeated identical CSV rows
are separate assessments, so they are not treated as duplicates.

JSON (the `grades` list per student is a flat copy kept for readers of the
original format; `subjects` is authoritative when both are present):

```json
{
  "classes": [
    {
      "name": "Class A",
      "students": [
        {
          "name": "Ana",
          "subjects": {"Mathematics": [8.0, 10.0]},
          "grades": [8.0, 10.0]
        }
      ]
    }
  ]
}
```

JSON import also accepts `{"students": [...]}` and the legacy top-level
list; those students land in a class named `Default` and legacy grades in
a subject named `General`. Subjects may also be a list of
`{"name": ..., "grades": [...]}` objects, which is where duplicate-subject
errors are detected. Importing merges into the current book: existing
classes/students/subjects are reused and grades are appended, while
duplicates *inside the imported file* are reported as errors.

## Statistics definitions

- Approval threshold: mean of at least **6.0** (`ApprovalPolicy`, default
  `MINIMUM_PASSING_AVERAGE`). A student with no grades is not approved.
- Standard deviation is the **population** standard deviation
  (`statistics.pstdev`): the grades at hand are the whole set being
  described, not a sample. A single grade has deviation `0.0`.
- Approval rate depends on the level being described:

  | Level | Approval rate meaning |
  |---|---|
  | Student | share of graded subjects whose subject mean passes |
  | Student + subject | `100%` if that subject mean passes, else `0%` |
  | Class / overall | share of students approved overall |
  | Subject (class or overall) | share of students with grades in that subject who pass it |
  | Raw grade list (`Statistics`) | share of grades at or above 6.0 |

- Empty statistics are all zeros with `count=0`, instead of raising.

## Domain-Driven Design

### Bounded context

**Academic Assessment** (*avaliação acadêmica*): recording grades for
students in classes and subjects, deciding approval, and reporting
statistics. Out of scope: enrolment/identity management, attendance,
timetables, authentication, weighted assessments and academic calendars.
Names are the identity inside each aggregate (see Limitations), which is
acceptable for a classroom grade book but not for a school system.

### Ubiquitous language

The code uses these terms with exactly these meanings; the Portuguese
column is how the same concept is talked about in class.

| Term in code | Português | Meaning |
|---|---|---|
| `GradeBook` | caderneta / diário de notas | The whole set of classes being managed |
| `ClassRoom` | turma | A group of students taught together; aggregate root |
| `Student` | aluno | A learner inside one class |
| `SubjectResult` | resultado na disciplina | One student's grades in one subject |
| `Grade` | nota | A single assessment value from 0 to 10 |
| `Average` | média | Mean of a set of grades |
| `ApprovalPolicy` | regra de aprovação | Minimum passing average (default 6.0) |
| `Statistics` | estatísticas | Count/mean/median/deviation/min/max/approval summary |
| `report` | relatório | Sorted, human-readable summary lines |
| `repository` | repositório | Persistence boundary for the grade book |
| `import` / `export` | importação / exportação | CSV/JSON exchange with validation |

### Aggregates, entities and value objects

- **Aggregate root: `ClassRoom`.** It owns its `Student` entities and is
  the entry point for changes (`add_student`, `add_grade`). Invariant:
  student names are unique inside the class (trimmed, case-insensitive).
- **Entity: `Student`** (identity = normalized name inside its class).
  It owns `SubjectResult` entities. Invariant: subject names are unique
  per student. `add_grade(value, subject)` appends to the existing
  subject or creates it; `add_subject` refuses duplicates explicitly.
- **Entity: `SubjectResult`** (identity = normalized subject name inside
  the student), owning a first-class `Grades` collection.
- **Value objects** (immutable, compared and hashed by value, validated
  on construction): `StudentName`, `SubjectName`, `ClassName` (all
  `Label`s), `Grade`, `Average`, `ApprovalPolicy`, `Statistics`.
- **`GradeBook`** coordinates several `ClassRoom` aggregates
  (`ClassRooms` first-class collection, invariant: class names unique)
  and is the facade the CLI/API talk to. Cross-aggregate questions
  (subject statistics across classes, overall statistics, reports) are
  answered by services over a read model, not by reaching into aggregates.
- **Tell, don't ask:** callers say `student.is_approved()`,
  `class_room.add_grade(...)`, `statistics.describe()` instead of pulling
  lists out and computing outside. Internal collections are never handed
  out; `records()`/`values()` return copies at the boundary (DTOs), and
  mutating a returned record does not affect the book (tested).
- Validation happens **before** mutation in `add_grade` paths, so a
  rejected grade/name never leaves a half-created class, student or
  subject behind (tested through the CSV importer).

### Repositories and services

- `GradeBookRepository` is the persistence interface (`save`/`load`).
  Implementations: `JsonGradeBookRepository`, `CsvGradeBookRepository`
  and `InMemoryGradeBookRepository` (deep-copy snapshot, useful in tests).
  The domain model knows nothing about files; only repositories and the
  importers (`JsonBookImporter`, CSV row handling) touch `json`/`csv`.
  `JsonGradeBookStorage`/`CsvGradeBookStorage` remain as aliases of the
  repository classes from the earlier naming.
- **Domain service:** `CrossAggregateStatisticsService` computes overall
  and cross-class subject statistics from the read model, because no
  single aggregate owns that answer.
- **Reporting service:** `GradeBookReportingService` builds and sorts
  student/class/subject report records from the read model.
- **Application service:** `GradeBookApplicationService` coordinates the
  use cases (`add_grade`, `report`, `statistics_for`, `import_from`,
  `export_to`, `save`, `open_book`); the CLI is a thin adapter over it.

## Object Calisthenics

The December 2026 refactor applied Jeff Bay's nine rules, and the DDD
evolution kept them wherever they do not fight the domain model:

1. One level of indentation per method — nested work is extracted into
   small methods (for example `Statistics._build_record`,
   `GradeBookReportingService._student_report_record`).
2. Never use `else` — there are no `else` blocks; early returns and
   default values are used instead. Conditional expressions
   (`x if cond else y`) remain for one-line status/label choices.
3. Wrap all primitives and strings — `StudentName`, `SubjectName`,
   `ClassName`, `Grade`, `Average`, `ApprovalPolicy` and `Statistics`
   wrap and validate the domain primitives.
4. First-class collections — `Grades`, `Subjects`, `Students` and
   `ClassRooms` own their lists and the behaviour over them.
5. One dot per line — chained access is split into named steps in the
   domain model; the standard-library boundary (`argparse`, `csv`,
   `json`, `pathlib`) and DTO dictionaries are the pragmatic exception.
6. Don't abbreviate — names are written in full
   (`MINIMUM_PASSING_AVERAGE`, `CrossAggregateStatisticsService`,
   `student_without_grades`).
7. Keep entities small — domain entities and value objects stay small;
   see the relaxation note below for facades and importers.
8. No class has more than two instance variables — entities have exactly
   two (`Student`: name + subjects; `ClassRoom`: name + students;
   `SubjectResult`: name + grades), value objects and collections have
   one, `GradeBook` has one. See the relaxation note below.
9. No getters, setters or public properties — state is private and
   objects are told what to do (`is_approved()`, `describe()`,
   `record_into(...)`, `add_grade(...)`).

Deliberate relaxations, where DDD or the file boundary won over purism:

- **Aggregate/facade size (rule 7):** `GradeBook` (facade over the
  aggregates), `JsonBookImporter`, `CsvGradeBookRepository`,
  `GradeBookReportingService` and `GradeBookApplicationService` are
  larger than 50 lines because each coordinates one boundary/use-case
  area. Splitting them further would scatter one import/report flow
  across many tiny classes with no domain gain. The domain entities and
  value objects still obey the small-entity spirit.
- **Importer state (rule 8):** `JsonBookImporter` holds four instance
  variables (input data, book being built, collected errors, imported
  count). It is a short-lived application-boundary object, not a domain
  entity, and bundling that state into another object would only rename
  the same fields. No domain class exceeds two instance variables, so
  the aggregate design did not need the relaxation the task anticipated.
- **Boundary DTOs (rules 3, 5, 9):** JSON/CSV data and report records are
  plain dictionaries, strings and floats, because that is the file/read
  format; wrapping happens immediately inside the model. `ImportResult`
  accessors (`imported_count()`, `errors()`), `Statistics.to_record()`,
  `Label.sort_key()` and repository `load()` return values because they
  are the explicit boundary contract.
- **Constructors** still accept plain values (`Student("Ana", [8, 9])`,
  `book.add_grade("Class A", "Ana", "Mathematics", 8)`) and wrap them
  internally, keeping the teaching example easy to call. The value
  objects are still the only way state is stored.
- **Boolean questions** such as `is_approved()` and `has_average_of(...)`
  remain, since approval is behaviour the caller legitimately needs.
- `describe()` returns a formatted string instead of printing from
  inside the model.

## Architecture

Single module `grades.py`, standard library only, layered by role:

```text
CLI (argparse) ──> GradeBookApplicationService ──> GradeBook (facade)
                                                        │
                              ┌─────────────────────────┼──────────────────┐
                              ▼                         ▼                  ▼
                    ClassRoom aggregates     domain/reporting      repositories
                    (Student, SubjectResult,  services over the    (JSON / CSV /
                     Grades, value objects)   records read model    in-memory)
```

- Rules (grade range, approval, uniqueness) live in the model, not in
  printing or CLI code.
- Persistence is replaceable behind `GradeBookRepository`; a database
  repository is the natural next lesson.
- `test_grades.py` covers validation, statistics, reports, CSV/JSON
  import/export, the CLI end to end, and the DDD properties (value-object
  equality, entity identity, aggregate invariants, repository isolation).

## Evolution in December 2026

Honest timeline, all inside December 2026 study sessions:

1. Initial version: one implicit class/subject, average and approval,
   JSON persistence, 5 unit tests.
2. Object Calisthenics refactor: value objects, first-class collections,
   no `else`, no getters, behaviour on the model.
3. Robustness evolution: multiple classes/subjects, statistics, sortable
   reports, CSV/JSON import/export with per-line errors and strict mode,
   complete validation, CLI subcommands.
4. DDD pass: bounded context and ubiquitous language (this README),
   `ClassRoom` as aggregate root with protected invariants, explicit
   entity identity and value-object equality, `ApprovalPolicy`,
   repositories separating domain from persistence, domain/reporting/
   application services, and removal of internal-collection leaks.

## Tests

```bash
python3 -m unittest -v
```

66 tests, all passing, covering the original grading rules plus
validation, statistics definitions, report sorting/filtering, CSV and
JSON round trips and error reporting, strict-import rollback, CLI exit
codes, and the DDD properties listed above.

## Limitations

- Identity is the normalized name inside the parent aggregate: there are
  no surrogate IDs, so two different students with the same name cannot
  share a class, and renaming a student/class/subject is not supported.
- Single-module design: `grades.py` is intentionally one file for
  teaching; a larger system would split domain, application and
  infrastructure into packages.
- In-memory model with whole-file JSON/CSV persistence: no database, no
  concurrent editing, no partial/lazy loading.
- No weighted grades, assessment categories, attendance, authentication
  or web interface.
- Import merges by name; there is no conflict resolution beyond
  appending grades and reporting duplicates inside the imported file.
- Approval uses a single global policy (6.0) for every subject/class;
  `ApprovalPolicy` can be instantiated with another threshold, but the
  grade book does not yet configure it per class or subject.
