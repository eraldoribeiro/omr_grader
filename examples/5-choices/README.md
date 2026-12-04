# Example exam folder: 5 choices (A-E)

The same made-up exam as [../4-choices](../4-choices), with a fifth choice on every
question, printed on the 5-choice sheet (`Sheet100QA5.pdf`). Every command for this exam
takes `--choices 5`; in the window, set "Choices per question" to 5.

| File | What it is | Made by |
| --- | --- | --- |
| `exam.tex` | The exam: 20 questions with choices A-E; the answer is E on questions 2, 5, 9, 12, 17 and 20; Q15 has no correct choice | you |
| `exam.aux`, `exam.pdf` | From compiling `exam.tex` with pdflatex; the grader checks the question count against `exam.aux` | pdflatex |
| `key.csv` | The key read from `exam.tex`: `511,BEADECCCEDBECBXCEBBE` (`X`: canceled) | prepare |
| `key_sheet.pdf` | The 5-choice answer sheet with the key bubbled in, to check the key | prepare |
| `student_sheet.pdf` | The 5-choice answer sheet to print, with exam name, course and key ID 511 filled in | prepare |
| `students.pdf` | The scanned sheets: six filled-in 5-choice sheets, skewed and noisy, one upside down | the scanner (here, `make_test_sheets.py`) |
| `gradebook.csv` | Canvas gradebook export, with nine invented students | Canvas (Grades > Export) |
| `corrections.csv` | Answers and an ID set by hand after review: sheet 2's blank Q5 (E), sheet 3's double mark on Q7, and the full SIS User ID for sheet 6, whose last four digits two students share | you, or the window's Review tab |
| `truth.csv` | The answers drawn on the scans, to check the grader; a real exam folder has none | `make_test_sheets.py` |
| `graded/results.csv` | One row per sheet: ID, name, version, score, answers read, flags | grading |
| `graded/item_analysis.csv` | Percent correct per question | grading |
| `graded/review.pdf` | Each sheet with its answers marked, the corrections marked `HAND` | grading |
| `graded/key.csv` | The key used for grading | grading |
| `graded/canvas_import.csv` | The scores to import into Canvas (Grades > Import), column "Exam 2" | grading, with the gradebook |
| `graded/absent.csv` | Students in the gradebook with no sheet | grading, with the gradebook |
| `graded/by_student/` | Each student's page of `review.pdf` as its own PDF (`Brennan_Theo_0621.pdf`, ...), to attach in Canvas, and `index.csv` listing them | grading with `--split-review`, or "One PDF per student" in the window |

The commands that made it (`make_examples.py` runs them all):

```bash
omr-grader --key exam.tex --key-id 511 --choices 5 --exam-name "Exam 2" \
    --course "Example 101" --key-sheet key_sheet.pdf --student-sheet student_sheet.pdf \
    --out .
omr-grader students.pdf --key key.csv --choices 5 --canvas gradebook.csv \
    --canvas-assignment "Exam 2" --corrections corrections.csv --split-review
```

To try them, copy this folder somewhere else first (the files here are the reference
results), or open the copy in the window with `omr-grader-gui`.
