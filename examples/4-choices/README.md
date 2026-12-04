# Example exam folder: 4 choices (A-D)

A made-up exam with invented students, left the way a real exam folder looks after
grading. The 5-choice version is in [../5-choices](../5-choices).

| File | What it is | Made by |
| --- | --- | --- |
| `exam.tex` | The exam: 20 questions in the exam class, two columns, a code-listing page, a commented-out question and one with no correct choice (Q15) | you |
| `exam.aux`, `exam.pdf` | From compiling `exam.tex` with pdflatex; the grader checks the question count against `exam.aux` | pdflatex |
| `key.csv` | The key read from `exam.tex`: `322,BCADCCCCADBBCBXCABBC` (`X`: canceled) | prepare |
| `key_sheet.pdf` | The answer sheet with the key bubbled in, to check the key | prepare |
| `student_sheet.pdf` | The answer sheet to print, with exam name, course and key ID 322 filled in | prepare |
| `students.pdf` | The scanned sheets: six filled-in answer sheets, skewed and noisy, one upside down | the scanner (here, `make_test_sheets.py`) |
| `gradebook.csv` | Canvas gradebook export, with nine invented students | Canvas (Grades > Export) |
| `corrections.csv` | Answers and an ID set by hand after review: sheet 2's blank Q5, sheet 3's double mark on Q7, and the full SIS User ID for sheet 6, whose last four digits two students share | you, or the window's Review tab |
| `truth.csv` | The answers drawn on the scans, to check the grader; a real exam folder has none | `make_test_sheets.py` |
| `graded/results.csv` | One row per sheet: ID, name, version, score, answers read, flags | grading |
| `graded/item_analysis.csv` | Percent correct per question | grading |
| `graded/review.pdf` | Each sheet with its answers marked, the corrections marked `HAND` | grading |
| `graded/key.csv` | The key used for grading | grading |
| `graded/canvas_import.csv` | The scores to import into Canvas (Grades > Import), column "Exam 1" | grading, with the gradebook |
| `graded/absent.csv` | Students in the gradebook with no sheet | grading, with the gradebook |
| `graded/by_student/` | Each student's page of `review.pdf` as its own PDF (`Brennan_Theo_0621.pdf`, ...), to attach in Canvas, and `index.csv` listing them | grading with `--split-review`, or "One PDF per student" in the window |

The commands that made it (`make_examples.py` runs them all):

```bash
omr-grader --key exam.tex --key-id 322 --exam-name "Exam 1" --course "Example 101" \
    --key-sheet key_sheet.pdf --student-sheet student_sheet.pdf --out .
omr-grader students.pdf --key key.csv --canvas gradebook.csv \
    --canvas-assignment "Exam 1" --corrections corrections.csv --split-review
```

To try them, copy this folder somewhere else first (the files here are the reference
results), or open the copy in the window with `omr-grader-gui`.
