"""Rebuild the example exam folders, examples/4-choices and examples/5-choices.

python make_examples.py

Each folder is left the way a real exam folder looks after grading. The sources are
kept: exam.tex (with exam.aux and exam.pdf from pdflatex), gradebook.csv and
corrections.csv. Everything else is made from them, in the order of a real exam:

  1. key.csv, key_sheet.pdf, student_sheet.pdf   from exam.tex      (prepare)
  2. students.pdf, truth.csv                     synthetic scans     (make_test_sheets.py)
  3. graded/                                     grading, with the gradebook and
                                                 corrections.csv, and graded/by_student
                                                 (one review PDF per student)

The scans are synthetic and the same on every run, so the graded results only change
when the code or the sources change. truth.csv, the answers drawn on the scans, is
only for checking the grader.
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXAMPLES = [  # folder, choices, key ID, exam name, gradebook column
    ("4-choices", 4, "322", "Exam 1", "Exam 1"),
    ("5-choices", 5, "511", "Exam 2", "Exam 2"),
]
MADE = ["key.csv", "key_sheet.pdf", "student_sheet.pdf", "students.pdf", "truth.csv"]


def run(*args):
    print("$", " ".join(str(a) for a in args[1:]))
    subprocess.run([sys.executable, *map(str, args)], check=True, cwd=HERE,
                   stdout=subprocess.DEVNULL)


def build(folder, choices, key_id, exam_name, column):
    d = HERE / "examples" / folder
    for name in MADE:
        (d / name).unlink(missing_ok=True)
    for f in (d / "graded").glob("*"):
        if f.is_file():       # graded/by_student is cleared by the split itself
            f.unlink()
    c = ["--choices", str(choices)]
    run("omr_grader.py", "--key", d / "exam.tex", "--key-id", key_id, *c,
        "--exam-name", exam_name, "--course", "Example 101",
        "--key-sheet", d / "key_sheet.pdf", "--student-sheet", d / "student_sheet.pdf",
        "--out", d)
    run("make_test_sheets.py", "--key", d / "key.csv", *c, d)
    run("omr_grader.py", d / "students.pdf", "--key", d / "key.csv", *c,
        "--canvas", d / "gradebook.csv", "--canvas-assignment", column,
        "--corrections", d / "corrections.csv", "--split-review")


if __name__ == "__main__":
    for example in EXAMPLES:
        build(*example)
    print("rebuilt", ", ".join(f"examples/{e[0]}" for e in EXAMPLES))
