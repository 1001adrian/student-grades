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
