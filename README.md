# Student Grades System
> **About this project:** This is a teaching/study project created in December 2026
> as portfolio material. It is based on topics commonly taught in Brazilian
> programming courses and on subjects I teach (web programming, REST APIs,
> relational databases and C# for beginners). It is not production software,
> has no clients, and was not developed over months.

## What it demonstrates
- OOP modelling (`Student`, `GradeBook`) with average/approval rules
- JSON file persistence with the standard library
- Unit tests for the grading rules
## How to run
```bash
python3 grades.py demo
python3 -m unittest -v
```
## Architecture decisions
- Rules (average, pass mark 6.0) live in the model, not in printing code.
- JSON keeps persistence readable for students; a database is the next lesson.

## Object Calisthenics refactor (December 2026)
In December 2026 this study project was refactored to follow Jeff Bay's
Object Calisthenics rules, as an exercise in object-oriented design:

1. One level of indentation per method — nested blocks were extracted
   into small methods (for example, `Grades.average` and `Student.describe`).
2. Never use `else` — early returns and a default status value replace it.
3. Wrap all primitives and strings — `StudentName`, `Grade` and `Average`
   wrap the name, each grade and the computed average, and validate
   themselves on construction.
4. First-class collections — `Grades` and `Students` own their lists and
   the behaviour over them (average, approval, records, description).
5. One dot per line — chained access was split into named steps, which
   also keeps each object talking only to its immediate collaborators.
6. Don't abbreviate — names are written in full (`MINIMUM_PASSING_AVERAGE`,
   `student_without_grades`, `JsonGradeBookStorage`).
7. Keep entities small — every class is under 50 lines.
8. No class has more than two instance variables — `Student` has exactly
   two (name and grades); every other class has one.
9. No getters, setters or public properties — state is private and objects
   are told what to do (`is_approved()`, `describe()`, `record_into(...)`)
   instead of being asked for their data.

Deliberate exceptions, where common sense won over purism:

- The JSON boundary still uses plain dictionaries, strings and floats,
  because that is the file format; wrapping happens immediately inside
  the model (`Student.from_record`, `Grades`).
- Constructors still accept plain values (`Student("Ana", [8, 9])`) and
  wrap them internally, keeping the teaching example easy to call.
- Boolean questions such as `is_approved()` and `has_average_of(...)`
  remain, since approval is behaviour the caller legitimately needs.
- `describe()` returns a formatted string for the demo and the tests,
  instead of printing from inside the model.
