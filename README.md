# omr_grader

Grades scanned 100-question bubble sheets: the `Sheet100QA4.pdf` layout in this repo, with
choices A-D, or its 5-choice version `Sheet100QA5.pdf`, with choices A-E.

OMR (optical mark recognition) reads marks made in known places on a printed form. The
grader lines up each scan using the black corner squares, then measures how dark each
answer, Student ID and Key bubble is. It needs no character recognition, except for the
optional reading of handwritten ID digits (see [Digit reader](#digit-reader)).

[docs/GUIDE.md](docs/GUIDE.md) walks through one exam from the key to the Canvas
import, with example output and what to do about each flag.

## Install

The grader runs on your own computer, so scans and gradebooks are never uploaded. It
needs git (on a Mac, typing `git` in Terminal offers to install it) and has been tested
on macOS.

### With uv (recommended; no Python needed)

[uv](https://docs.astral.sh/uv/) installs Python programs, and Python itself if needed,
in their own folder, so the grader can't conflict with other Python software.

1. Install uv. On a Mac or Linux, in Terminal:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   On Windows, in PowerShell:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

   Then close the terminal and open a new one.

2. Install the grader:

   ```bash
   uv tool install git+https://github.com/eraldoribeiro/omr_grader.git
   ```

3. Open the grader window in your browser:

   ```bash
   omr-grader-gui
   ```

   The same steps from the command line: `omr-grader --help`.

To update to the latest version on GitHub, stop a running `omr-grader-gui` (Ctrl-C in
its terminal), then run:

```bash
uv tool install --reinstall git+https://github.com/eraldoribeiro/omr_grader.git
```

A clone of this repository does not change the installed commands; `git pull` in it
updates only the clone. To remove the grader: `uv tool uninstall omr-grader`.

### With pip (if you already use Python, e.g. Anaconda)

Install it in its own environment. Installing into Anaconda's `base` adds Gradio and
several dozen packages it needs, and can upgrade packages other projects rely on. With
conda:

1. Create the environment (once):

   ```bash
   conda create -n omr python=3.12
   ```

2. Keep out Python packages installed in your user folder (`~/.local`), which every
   conda environment otherwise sees and which can conflict with the grader's (once):

   ```bash
   conda env config vars set PYTHONNOUSERSITE=1 -n omr
   ```

3. Activate it:

   ```bash
   conda activate omr
   ```

4. Install the grader into it:

   ```bash
   pip install git+https://github.com/eraldoribeiro/omr_grader.git
   ```

This adds the same two commands, available while the environment is active: run
`conda activate omr` in each new terminal before using them. To update, run step 4 again
with `--force-reinstall --no-deps` after `install`. To remove it, delete the environment:
`conda remove -n omr --all`.

### From a clone (to try the example exam or change the code)

```bash
git clone https://github.com/eraldoribeiro/omr_grader.git
```

In the clone, `python omr_grader.py` and `python gui.py` do the same as the two commands;
they need `opencv-python`, `numpy`, `pymupdf` and, for the window, `gradio`. The example
exam folders in `examples/` are only in a clone (also browsable on GitHub; see
[Example exam folders](#example-exam-folders)). The examples below use
`python omr_grader.py`; with an installed copy type `omr-grader` instead.

## Workflow

```mermaid
flowchart LR
    A["<b>1. Prepare</b><br/>exam.tex → key.csv,<br/>key sheet, student sheet"]
    B["<b>2. Give and scan</b><br/>print the student sheet,<br/>scan into scans.pdf"]
    C["<b>3. Grade</b><br/>scans + key + gradebook<br/>→ graded/"]
    D["<b>4. Check</b><br/>flagged sheets in<br/>results.csv, review.pdf"]
    E["<b>5. Import</b><br/>canvas_import.csv<br/>into Canvas"]
    A --> B --> C --> D --> E
    D -. "fix and grade again" .-> C
```

Typical use for one exam:

```bash
# 1. Before the exam: the key from the LaTeX, a key sheet to check, the sheet to print
python omr_grader.py --key exam2.tex --key-id 322 --exam-name "Exam 2" \
    --course "CSE4001 Fall 2026" --key-sheet exam2/key_sheet.pdf \
    --student-sheet exam2/student_sheet.pdf --out exam2

# 2. After the exam: grade the scans and fill the Canvas gradebook column
python omr_grader.py exam2/scans.pdf --key exam2/key.csv \
    --canvas exam2/gradebook.csv --canvas-assignment "Exam 2"
```

The results go to `exam2/graded`, next to the scans (`--out` picks another folder).
Step 2 without `--canvas` only grades. Check the `flags` column of
`exam2/graded/results.csv` and the flagged pages of `review.pdf`, then import
`exam2/graded/canvas_import.csv` in Canvas (Grades > Import).

The same steps in a browser form, without typing options:

```bash
python gui.py
```

Set "Exam folder" at the top to `exam2` (or start the window from inside it). The window
finds the exam's files there and pre-selects them. Then:

1. **1 Prepare exam**: check that `exam2.tex` is chosen, enter the key ID, exam name and
   course, and click "Make key and sheets". The key and sheets are written to the exam
   folder. Check the key it shows.
2. **2 Grade**: the scans, `key.csv` and the gradebook are already chosen; pick the
   assignment column and click "Grade". The results go to `exam2/graded`.
3. **3 Review**: go through the flagged sheets (the arrow keys move between them) and
   click the bubbles the grader missed; each click is saved at once. Click "Grade
   again", then import `canvas_import.csv` from `exam2/graded`.

See [Local window](#local-window) for details.

- **Scans**: PDFs (one sheet per page) or images. Pages may be skewed, upside down or
  sideways (landscape pages are turned upright before grading).
- **Several scan files**: give them all (`omr-grader batch1.pdf batch2.pdf --key ...`);
  every page of every file is graded as one stack, and order does not matter, since
  each sheet is matched by its bubbled ID. Page labels name the file (`batch2.pdf#p7`),
  so corrections stay tied to the right page even when two files both have a page 7.
  With `--canvas`, a student whose sheet is in two files (an original and a rescan, for
  example) is flagged on both pages and left out of the import until resolved; without a
  gradebook there is no such check. The window ticks every scan PDF in the exam folder,
  so untick an older scan kept there, or keep only the current scans in the folder.
- **Choices per question**: 4 (A-D, `Sheet100QA4.pdf`) by default. For the 5-choice
  sheet, `Sheet100QA5.pdf`, add `--choices 5` to every command (preparing, grading,
  printing); keys, LaTeX (`\correctchoice` on a fifth choice), corrections and the
  window then accept E. The two sheets differ only in the answer area, with the same
  bubble size and spacing. A sheet printed with the other layout is recognized from its
  bubble outlines and skipped with a flag, so 5-choice scans cannot be graded with the
  4-choice positions by mistake.
- **Key**: the exam's LaTeX file (below), a CSV with lines `version,answers`
  (e.g. `322,ABCDDCBA...`; the version `any` grades every sheet), or a filled key sheet
  scanned as PDF/image (one page per version; the Key bubbles give the version).
  Repeat `--key` to combine several.
- **Key from the exam LaTeX**: pass the `.tex` file itself (exam class; the answer is
  the `\correctchoice` / `\CorrectChoice`). Questions are numbered in document order,
  skipping commented lines and code listings, and the count is checked against the
  `.aux` file. A question with no correct choice, several, or one past the sheet's last
  letter (D, or E with `--choices 5`) is canceled with a warning. Without a version
  prefix the key grades every sheet; for several versions use
  `--key 322=exam_a.tex --key 117=exam_b.tex`. To check the key before
  the exam, run with no scans: `python omr_grader.py --key exam.tex --out exam2` writes
  only `exam2/key.csv`.
- **Canceled questions**: on a key sheet, leave the question blank or fill all its bubbles.
  A blank at the very end of the key shortens it, so pass `--num-questions` to keep
  it. In a CSV key use `X`, `-` or `*`. You can also cancel from the command line:
  `--cancel 5,12` (all versions) or `--cancel 322:5,117:9`. On the command line,
  canceled questions are left out of the total by default (`--canceled drop`);
  `--canceled credit` gives everyone the point. The window defaults to giving everyone
  the point.
- **Student ID**: 4 digits by default (the sheet asks for the last 4 digits of the
  student number). The 4-digit sheet prints its ID columns where the old 6-column sheet
  had columns 3-6, so the digits are read from the right-hand columns. For an old
  6-column sheet use `--id-digits 6`. Marks to the left of the ID columns are flagged.
- **Handwritten ID**: when an ID column has no bubble marked, the digit written in the
  box above it is read instead, if the digit reader is at least 90% sure. Every such ID
  is flagged (`ID from handwriting, check`) and the enlarged boxes are shown at the
  bottom of its `review.pdf` page; unclear digits stay `?` with a guess in the flags, and
  handwriting that disagrees with the bubbles is flagged too. On synthetic scans, 95% of
  digits were read right, 4% were left as `?` and about 1% were misread. Turn it off
  with `--no-handwriting`.
- **Corrections**: `--corrections corrections.csv` sets answers, IDs or versions by
  hand, for very light or missing marks and IDs the grader could not match. Each line is
  `page,question,answer` with the page label from `results.csv`: `scans.pdf#p2,5,C`
  sets Q5 to C (A to D, or A to E with `--choices 5`), `-` clears a stray mark,
  `scans.pdf#p6,id,3041` sets the ID (the full SIS User ID tells apart two students who
  share the last digits), and `scans.pdf#p6,version,322` sets the version. The scans
  are not changed; each correction is flagged in `results.csv` and marked `HAND` on
  `review.pdf`, where the sheet's score line becomes two: as read, and corrected.
- The 3-digit Key field on each student sheet selects which answer key grades it
  (except a `.tex` key given without a version, which grades every sheet).
- The number of questions graded is the key length unless `--num-questions` is given.

Outputs in `--out` (default: a `graded` folder next to the first scan):

- `key.csv`: the key used for grading, after cancellations.
- `results.csv`: one row per page: student ID (and, with `--canvas`, name and SIS User
  ID), version, score, total, percent, the answers read (`-` blank, `*` multiple marks),
  and flags: blanks, faint and multiple marks, ID problems, gradebook matching and
  corrections. The guide lists every flag and what to do about it.
- `item_analysis.csv`: percent correct per question and version.
- `review.pdf`: each sheet aligned, correct answers circled in green, wrong choices
  crossed in red, blanks and multiple marks labelled, canceled questions struck through,
  and answers set from the corrections file marked `HAND`. The score is at the bottom;
  a corrected sheet shows two lines, as read and corrected.
- With `--canvas`: `canvas_import.csv` and `absent.csv` (see
  [Canvas gradebook](#canvas-gradebook)).
- With `--split-review`: `by_student/`, each sheet's page of `review.pdf` as its own PDF,
  to attach to the student's submission in Canvas (SpeedGrader). Files are named
  `Last_First_ID.pdf` with a gradebook, `ID_<digits>.pdf` without one, and after the
  page for a sheet with no usable ID; a student with two sheets gets one file each.
  `by_student/index.csv` lists every file with its page, student and score. Each run
  replaces the folder's PDFs.

A bubble counts as marked when its inner darkness is at least `MARK_T` (0.35) and at least
`RELATIVE_T` (0.6) of the darkest bubble in the same row, so light erasures are ignored.
To pick up lighter marks, lower the threshold with `--mark-threshold 0.25`. On the test
sheets empty bubbles read about 0.02, an erased mark about 0.2 and pencil marks 0.5 or more,
so going below about 0.22 risks counting an erased-and-left-empty question as answered.
A question read as blank whose darkest bubble is still above half the threshold is
flagged `faint mark, check` so you can look at it in `review.pdf`.

## Canvas gradebook

Export the gradebook from Canvas (Grades > Export > CSV) and pass it with the assignment
to fill:

```bash
python omr_grader.py exam2/scans.pdf --key exam2/key.csv \
    --canvas exam2/gradebook.csv --canvas-assignment "Exam 2"
```

- Each sheet's ID is matched to the last digits (`--id-digits`, default 4) of a
  student's **SIS User ID**, the university student number. The name and SIS User ID are
  added to `results.csv`.
- The gradebook also repairs IDs, always flagged: an ID with unreadable digits (`47?1`)
  is completed when exactly one student fits, and when the bubbled ID matches nobody but
  the handwritten one does, the handwritten one is used.
- Not exported, flagged in `results.csv`: IDs matching no student, IDs shared by two
  students in the class (also warned at startup), and students with more than one sheet.
- `canvas_import.csv`: the identity columns plus the assignment column, one row per
  matched student, score scaled to the assignment's points possible. Import it with
  Grades > Import. Students not in the file keep their current Canvas grade.
- `absent.csv`: students in the gradebook with no sheet.

The gradebook holds student names and IDs, so keep it out of the repo (the `.gitignore`
already does).

## Printable sheets

The blank template has no course, exam or key filled in, so it works for any course.
The grader can fill it in for you:

```bash
python omr_grader.py --key exam.tex --key-id 322 --exam-name "Exam 2" \
    --course "CSE4001 Fall 2026" --key-sheet key_sheet.pdf --student-sheet student_sheet.pdf
```

- `--key-sheet`: the answer key bubbled in, with "ANSWER KEY" as the name, for checking
  the key by hand or grading by hand. Canceled questions have all their bubbles filled.
  The file can be given back to the grader as `--key key_sheet.pdf`.
- `--student-sheet`: the sheet to print for students, with the exam name, course and
  key ID filled in and no answers.
- `--key-id` is the 3-digit ID bubbled in the Key field. A `.tex` key needs it (or
  `322=exam.tex`); CSV and scanned keys carry their own. Several versions give one page
  each.
- `--template` picks a different blank sheet; the default is the `Sheet100QA4.pdf`
  that comes with the grader (`omrgrader/` in the repo), or `Sheet100QA5.pdf` with
  `--choices 5`. `make_sheet5.py` rebuilds `Sheet100QA5.pdf` from `Sheet100QA4.pdf`.

Without scans, only these files and `key.csv` are written.

## Local window

`omr-grader-gui` (or `python gui.py` in a clone) puts the same steps in a form that
opens in your browser, in Gradio's dark theme:

```bash
omr-grader-gui
```

The window works on one **exam folder**, set at the top. It starts as the folder the
window was started from (in Finder, Option-Command-C copies a folder's path to paste in).
Nothing is uploaded: the window lists the folder's files and pre-selects the likely ones
(a single gradebook, `key.csv` once it exists, every scan PDF; the compiled exam PDF and
the printed key and student sheets are left out of the scans). The line under the folder
says what was found; "Refresh" picks up files added since, keeping the choices already
made. Next to the folder, "Choices per question" (4 or 5) picks the answer sheet for
every tab. The header links to [docs/GUIDE.md](docs/GUIDE.md), which shows each step
both in the window and on the command line.

The tabs follow the workflow:

- **1 Prepare exam**: the key, key sheet and student sheet from the folder's `.tex` (or
  a key CSV), with the key shown ten questions per line for checking. Which sheets to
  make, and questions to cancel, are under "Advanced".
- **1b Key by clicking**: for an exam that is not in LaTeX. Set the number of questions,
  click the correct bubble for each question (again to undo) or a question's number to
  cancel it, and click the Key field's bubbles or type the key ID. A table shows the key
  and which questions are not set yet. "Save key" writes this version to `key.csv`,
  keeping other versions already there, and refuses while any question is unset. "Load
  key.csv" brings a saved key back to edit or to start a second version.
- **2 Grade**: tick the scans, pick the key and, optionally, the Canvas gradebook and
  its column. The folder's `corrections.csv` is applied when present. Cancellations are
  on the tab; the key ID for a `.tex` key, the number of questions, ID digits, mark
  threshold and handwritten-ID switch are under "Advanced". After grading it shows a
  summary, the sheets to check and all sheets, with buttons that open `review.pdf` and
  the `graded` folder. "One PDF per student" writes `graded/by_student` (as
  `--split-review` does) from the latest results and opens it.
- **3 Review**: after grading, shows the sheets with flags. Click the bubble the student
  meant to set that answer, or the question number to clear a stray mark (click again to
  undo), and type an ID or version for sheets that need one. Every change is saved to
  `corrections.csv` in the exam folder right away (an ID or version when you leave its
  box). "◀ Previous" and "Next ▶", or the left and right arrow keys, move through the
  sheets. "Grade again" grades with the Grade tab's choices, and the corrected answers
  show up marked `HAND`. It warns when a graded page was printed with the other answer
  sheet.

The grader's output, starting with the equivalent command line, is under "Grader output"
in the Prepare and Grade tabs. The page is served only to this computer (`127.0.0.1`),
with no share link and Gradio's usage statistics off. The grader reads the exam
folder's files where they are and writes its results there.

## Digit reader

`omrgrader/handwriting.py` reads the ID boxes with a small CNN (two convolution layers
and two fully connected layers). PyTorch is used only to train it; the trained weights
are saved in `digits_model.npz` (about 200 KB), and the grader runs the network in
NumPy: the convolutions, max-pooling, matrix products and softmax take about fifteen
lines. On the test digits the NumPy and PyTorch outputs agree to within 1e-6.

Running the network in NumPy keeps grading free of a deep-learning library:

- PyTorch is about 330 MB installed and is not part of a standard Anaconda `base`
  environment; NumPy is already needed for the image processing.
- PyTorch builds are tied to particular Python versions and hardware, which makes it the
  install most likely to fail on another machine (a TA's laptop, another course).
- An upgrade of a large library cannot change or break how a digit is read.
- Importing PyTorch would add a second or two to every run, for four digits per sheet.

Grading needs only OpenCV, NumPy and PyMuPDF, and the weights file in this repo.

The network itself is written out in `omrgrader/handwriting.py`; the weights file holds
only the learned numbers:

- `_conv`: a convolution layer (each 3x3 filter slid over the image with NumPy's
  `sliding_window_view` and `einsum`, plus the bias).
- `_pool`: 2x2 max-pooling (reshape into 2x2 blocks, keep each block's maximum).
- `DigitReader` loads the weights with `np.load`; its `probs` method chains the layers
  (convolution, ReLU, pooling, twice; then two matrix products and a softmax) and returns
  the ten digit probabilities.
- `DigitReader.read` is what the grader calls: for each ID box it cuts the box out,
  cleans it, runs `probs`, and returns the likeliest digit and its confidence.

The same network is defined in PyTorch in `make_model` in `train_digits.py`, for
training. The two definitions must match layer for layer, or the saved weights would be
read into the wrong layers, so `train_digits.py` checks after saving that the NumPy
version gives the same probabilities as PyTorch.

To retrain the weights (needs PyTorch and the MNIST idx files):

```bash
python train_digits.py path/to/MNIST/raw
```

Training pastes MNIST digits into simulated scanned boxes (box lines, blur, noise,
digits too big or off-center) and runs them through the same clean-up as real boxes.

## Example exam folders

`examples/4-choices` and `examples/5-choices` are two complete exam folders, the way an
exam folder looks after grading: a made-up 20-question exam (`exam.tex`, laid out like a
real two-column exam, with its `exam.aux` and `exam.pdf`), the key and printed sheets made
from it, six filled-in answer sheets (`students.pdf`, synthetic scans, skewed and noisy,
one upside down), a Canvas `gradebook.csv` with invented students, a `corrections.csv`,
and the `graded/` folder with every result file. The 5-choice one uses choices A-E and
`--choices 5`. Each folder's `README.md` explains every file.

To try the grader, copy a folder somewhere and run the commands from its README there, or
open the copy in the window. `make_examples.py` rebuilds both folders from their sources
(`exam.tex`, `gradebook.csv`, `corrections.csv`).

## Testing

`truth.csv` in each example folder holds the answers drawn on its synthetic scans. The
answers in `graded/results.csv` match it, except where `corrections.csv` set one by hand.
The scans include a blank (sheet 2, Q5), a double mark (sheet 3, Q7), an
erased-and-changed answer (sheet 4, Q9) and an upside-down page (5); the student IDs
match the gradebook, and one of them is shared by two students, so that sheet needs the
correction.

`make_test_sheets.py` makes the synthetic scans. With `--key`, they answer a given key
(`make_examples.py` uses it); without it, it makes up two 40-question versions and also
writes `keys.csv` and a filled key sheet (`--key key_sheet.pdf`):

```bash
python make_test_sheets.py test
python omr_grader.py test/students.pdf --key test/keys.csv
```

With `--choices 5`, the same on the 5-choice sheet (keys with A-E):

```bash
python make_test_sheets.py --choices 5 test5
python omr_grader.py test5/students.pdf --key test5/keys.csv --choices 5
```

## License

MIT, see [LICENSE](LICENSE). The license covers this repository's code, docs, template
and model weights. The packages the grader installs have their own licenses: NumPy
(BSD), OpenCV (Apache 2.0), Gradio (Apache 2.0) and PyMuPDF (AGPL-3.0, or a commercial
license from Artifex). Using them as installed dependencies is fine; anyone who
distributes the grader bundled together with PyMuPDF, for example as a standalone app,
has to follow the AGPL for that bundle.

The digit reader's weights (`omrgrader/digits_model.npz`) were trained on the MNIST
handwritten digits, which are distributed under CC BY-SA 3.0.
