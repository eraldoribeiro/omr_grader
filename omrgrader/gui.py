"""A local browser window for the grader: omr-grader-gui (or python gui.py)

Runs the grader with the options picked in the form, on the files in the exam
folder (nothing is uploaded or copied). The page is served only to this computer
(127.0.0.1), nothing is shared, and Gradio's usage statistics are off. Results are
written to the exam folder. The Review tab writes corrections.csv in the exam folder
from clicks on the graded pages.

Needs gradio (pip install gradio) in addition to the grader's packages.
"""

import csv
import functools
import os
import platform
import re
import shlex
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

from . import grader as g   # bubble positions, shared with the grader

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
import gradio as gr  # noqa: E402

GUIDE_URL = "https://github.com/eraldoribeiro/omr_grader/blob/main/docs/GUIDE.md"
PKG_PARENT = Path(__file__).resolve().parent.parent   # so "-m omrgrader.grader" works
# Force Gradio's dark theme whatever the browser or system setting: Gradio uses
# the dark theme when the address has ?__theme=dark, so add it on load.
DARK = ("<script>const u = new URL(location.href);"
        "if (u.searchParams.get('__theme') !== 'dark') {"
        "u.searchParams.set('__theme', 'dark'); location.replace(u); }</script>")
# Left and right arrow keys press the Review tab's Previous and Next buttons, when that
# tab is showing and the cursor is not in a text box.
ARROWS = ("<script>if (!window.omrArrows) { window.omrArrows = true;"   # once, even if
          "document.addEventListener('keydown', e => {"                    # inserted twice
          "const t = e.target;"
          "if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable))"
          " return;"
          "const id = e.key === 'ArrowRight' ? 'review-next'"
          " : e.key === 'ArrowLeft' ? 'review-prev' : null;"
          "const b = id && document.getElementById(id);"
          "if (b && b.offsetParent) { e.preventDefault(); b.click(); }"
          "}); }</script>")
TABLE_COLS = ["page", "student_id", "name", "version", "score", "total", "percent", "flags"]
CORRECTIONS = "corrections.csv"   # written by the Review tab, in the exam folder
PURPLE = (170, 0, 170)            # RGB, the colour the grader uses for HAND


def exam_dir(text):
    """The exam folder typed in the window (relative to where the window started)."""
    d = Path(text.strip().strip("'\"") or ".").expanduser()
    return d if d.is_absolute() else Path.cwd() / d


def open_path(path):
    """Open a file or folder with the system viewer (Preview, Finder, ...)."""
    path = Path(path)
    if not path.exists():
        return f"{path} does not exist yet."
    if platform.system() == "Darwin":
        subprocess.Popen(["open", str(path)])
    elif platform.system() == "Windows":
        os.startfile(str(path))  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", str(path)])
    return f"Opened {path}"


SCAN_TYPES = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}
NO_BOOK = "(none)"


def csv_header(path):
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            return next(csv.reader(f), [])
    except (OSError, UnicodeDecodeError):
        return []


def folder_files(folder):
    """The exam folder's files by role: scans, keys, LaTeX sources, gradebooks."""
    d = exam_dir(folder)
    if not d.is_dir():
        return None
    files = sorted(p for p in d.iterdir() if p.is_file() and not p.name.startswith("."))
    tex = [p.name for p in files if p.suffix.lower() == ".tex"]
    compiled = {Path(t).stem for t in tex}          # exam.pdf made from exam.tex
    printed = ("key_sheet", "student_sheet")
    scans = [p.name for p in files if p.suffix.lower() in SCAN_TYPES
             and not any(w in p.stem.lower() for w in printed) and p.stem not in compiled]
    key_csvs = [p.name for p in files if p.suffix.lower() == ".csv"
                and csv_header(p)[:1] == ["version"]]
    key_scans = [p.name for p in files if p.suffix.lower() in SCAN_TYPES
                 and "key_sheet" in p.stem.lower()]
    books = [p.name for p in files if p.suffix.lower() == ".csv"
             and "SIS User ID" in csv_header(p)]
    return {"dir": d, "scans": scans, "keys": key_csvs + tex + key_scans, "tex": tex,
            "key_csvs": key_csvs, "books": books,
            "corrections": (d / CORRECTIONS).exists()}


def found_text(f):
    if f is None:
        return "**This folder does not exist.** Check the path above."
    parts = [f"scans: {', '.join(f['scans']) or 'none'}",
             f"keys: {', '.join(f['keys']) or 'none'}",
             f"gradebook: {', '.join(f['books']) or 'none'}"]
    if f["corrections"]:
        parts.append("corrections.csv (applied when grading)")
    graded = (f["dir"] / "graded" / "results.csv").exists()
    parts.append("graded: yes" if graded else "graded: not yet")
    return "Found in this folder: " + "; ".join(parts) + "."


def refresh(folder, scans_now=None, key_now=None, book_now=None, assignment_now=None,
            source_now=None):
    """Fill the file choices from the exam folder. Choices already made are kept while
    their files are still there; otherwise the likely file is chosen."""
    f = folder_files(folder)
    if f is None:
        empty = gr.update(choices=[], value=None)
        return (found_text(f), gr.update(choices=[], value=[]), empty,
                gr.update(choices=[NO_BOOK], value=NO_BOOK), empty, empty)
    kept_scans = [s for s in (scans_now or []) if s in f["scans"]]
    key = (key_now if key_now in f["keys"] else
           "key.csv" if "key.csv" in f["keys"] else (f["keys"][0] if f["keys"] else None))
    book = (book_now if book_now in f["books"] or (book_now == NO_BOOK and f["books"])
            else f["books"][0] if len(f["books"]) == 1 else NO_BOOK)
    columns = assignments(folder, book)
    if book == book_now and assignment_now in columns.get("choices", []):
        columns["value"] = assignment_now
    source = f["tex"] + f["key_csvs"]
    return (found_text(f),
            gr.update(choices=f["scans"], value=kept_scans or f["scans"]),
            gr.update(choices=f["keys"], value=key),
            gr.update(choices=[NO_BOOK] + f["books"], value=book),
            columns,
            gr.update(choices=source, value=source_now if source_now in source
                      else (source[0] if source else None)))


def run(args):
    """Run the grader; return (command line, output, ok)."""
    cmd = [sys.executable, "-m", "omrgrader.grader"] + args
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(PKG_PARENT), env.get("PYTHONPATH")]))
    p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    log = (p.stdout + ("\n" + p.stderr if p.stderr.strip() else "")).strip()
    return shlex.join(["omr-grader"] + args), log, p.returncode == 0


def assignments(folder, book):
    """Assignment names in the chosen Canvas gradebook export, for the dropdown."""
    if not book or book == NO_BOOK:
        return gr.update(choices=[], value=None)
    header = csv_header(exam_dir(folder) / book)
    names = [re.sub(r"\s*\(\d+\)\s*$", "", h).strip() for h in header
             if re.search(r"\(\d+\)\s*$", h)]
    return gr.update(choices=names, value=names[0] if len(names) == 1 else None)


def split_pages(folder):
    """The Grade tab's "One PDF per student": split graded/review.pdf by student."""
    graded = exam_dir(folder) / "graded"
    if not (graded / "results.csv").exists() or not (graded / "review.pdf").exists():
        raise gr.Error("Grade the exam first.")
    try:
        n = g.split_review(graded)
    except ValueError as e:
        raise gr.Error(str(e)) from None
    open_path(graded / g.BY_STUDENT)
    return (f"Wrote {n} PDFs, one per sheet and named after the student, to "
            f"`{graded / g.BY_STUDENT}`; `index.csv` there lists them with each score.")


def summary(rows, log):
    graded = [r for r in rows if r.get("score") not in (None, "")]
    flagged = [r for r in rows if r.get("flags")]
    if not graded:
        return f"**No sheets graded.** {len(rows)} page(s) read; see the output below."
    pct = sorted(float(r["percent"]) for r in graded if r.get("percent"))
    lines = [f"**{len(graded)} sheets graded**, {len(flagged)} flagged for a look."]
    if pct:
        mid = len(pct) // 2
        median = pct[mid] if len(pct) % 2 else (pct[mid - 1] + pct[mid]) / 2
        lines.append(f"Mean {sum(pct) / len(pct):.1f}%, median {median:.1f}%, "
                     f"lowest {pct[0]:.1f}%, highest {pct[-1]:.1f}%.")
    canvas_line = next((ln for ln in log.splitlines() if ln.startswith("canvas:")), None)
    if canvas_line:
        lines.append(canvas_line.replace("canvas:", "Canvas:", 1))
    return "\n\n".join(lines)


def advanced_defaults(key_id, cancel, threshold, id_digits, handwriting):
    """Gradio sends None for fields of an Advanced section that was never opened;
    use the defaults then (in particular, handwriting stays on)."""
    return ((key_id or ""), (cancel or ""),
            g.MARK_T if threshold is None else threshold,
            4 if id_digits in (None, "") else id_digits,
            True if handwriting is None else handwriting)


def grade(scans, key, key_id, book, assignment, cancel, canceled, num_questions,
          threshold, id_digits, handwriting, folder):
    key_id, cancel, threshold, id_digits, handwriting = advanced_defaults(
        key_id, cancel, threshold, id_digits, handwriting)
    canceled = canceled or "drop"
    d = exam_dir(folder)
    if not scans:
        raise gr.Error("Tick the scanned sheets to grade (click Refresh if you just "
                       "added them to the exam folder).")
    if not key:
        raise gr.Error("Pick the answer key: key.csv, the exam .tex or a scanned key sheet.")
    out = d / "graded"
    args = [str(d / s) for s in scans] + ["--key", str(d / key)]
    if key_id.strip() and key.lower().endswith(".tex"):
        args += ["--key-id", key_id.strip()]
    args += ["--out", str(out), "--choices", str(len(g.CHOICES)), "--canceled", canceled,
             "--mark-threshold", f"{threshold:g}", "--id-digits", str(int(id_digits))]
    if cancel.strip():
        args += ["--cancel", cancel.replace(" ", "")]
    if num_questions:
        args += ["--num-questions", str(int(num_questions))]
    if not handwriting:
        args.append("--no-handwriting")
    fix_file = d / CORRECTIONS
    if fix_file.exists():
        args += ["--corrections", str(fix_file)]
    if book and book != NO_BOOK:
        if not assignment:
            raise gr.Error("Pick the gradebook column to fill.")
        args += ["--canvas", str(d / book), "--canvas-assignment", assignment]
    command, log, ok = run(args)

    log = f"$ {command}\n\n{log}"
    if not ok:
        return ("**The grader stopped with an error** (see the output below).",
                None, None, log)
    with open(out / "results.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    cols = [c for c in TABLE_COLS if rows and c in rows[0]]
    table = [[r.get(c, "") for c in cols] for r in rows]
    flagged = [[r.get(c, "") for c in cols] for r in rows if r.get("flags")]
    applied = f"\n\nCorrections applied from `{fix_file}`." if fix_file.exists() else ""
    return (summary(rows, log) + applied + f"\n\nResults are in `{out}`.",
            gr.update(value=table, headers=cols), gr.update(value=flagged, headers=cols), log)


def prepare(source, key_id, exam_name, course, cancel, folder, key_sheet, student_sheet):
    # Advanced fields never opened arrive as None: both sheets on, nothing canceled.
    key_id, exam_name, course = key_id or "", exam_name or "", course or ""
    cancel = cancel or ""
    key_sheet = True if key_sheet is None else key_sheet
    student_sheet = True if student_sheet is None else student_sheet
    out = exam_dir(folder)
    if not source:
        raise gr.Error("Pick the exam .tex (or a key CSV) from the exam folder.")
    tex = source.lower().endswith(".tex")
    if tex and (key_sheet or student_sheet) and not key_id.strip():
        raise gr.Error("Enter the key ID: it is bubbled on the printed sheets.")
    args = ["--key", str(out / source), "--out", str(out), "--choices", str(len(g.CHOICES))]
    if tex and key_id.strip():
        args += ["--key-id", key_id.strip()]
    if cancel.strip():
        args += ["--cancel", cancel.replace(" ", "")]
    if key_sheet or student_sheet:
        if exam_name.strip():
            args += ["--exam-name", exam_name.strip()]
        if course.strip():
            args += ["--course", course.strip()]
    if key_sheet:
        args += ["--key-sheet", str(out / "key_sheet.pdf")]
    if student_sheet:
        args += ["--student-sheet", str(out / "student_sheet.pdf")]
    command, log, ok = run(args)
    log = f"$ {command}\n\n{log}"
    key_rows = []
    if ok and (out / "key.csv").exists():
        with open(out / "key.csv", newline="") as f:
            for r in csv.DictReader(f):
                ans = r["answers"]
                key_rows += [[r["version"] if i == 0 else "",
                              f"{i + 1}-{min(i + 10, len(ans))}", " ".join(ans[i:i + 10])]
                             for i in range(0, len(ans), 10)]
                key_rows.append(["", "", ""])
    status = (f"**Done.** Written to `{out}`. The key below is what the grader will use "
              "(X = canceled), ten questions per line." if ok else
              "**The grader stopped with an error** (see the output below).")
    return status, key_rows[:-1], log


# ---------------------------------------------------------------------------
# Review tab: click bubbles on the graded pages to write corrections.csv
# ---------------------------------------------------------------------------
def review_load(folder, flagged_only, fixes=None):
    """Read the exam folder's graded pages and corrections.csv.

    Returns (dropdown update, pages, number of questions, fixes, message)."""
    graded = exam_dir(folder) / "graded"
    if not (graded / "results.csv").exists() or not (graded / "review.pdf").exists():
        return (gr.update(choices=[], value=None), [], 0, {},
                f"No graded sheets in `{graded}` yet. Grade the exam first.")
    with open(graded / "results.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    pages, i = [], 0
    for r in rows:   # review.pdf has a page for each graded sheet, in this order
        graded_sheet = r.get("score") not in (None, "")
        pages.append({"label": r["page"], "row": r, "image": i if graded_sheet else None})
        i += graded_sheet
    n = 0
    if (graded / "key.csv").exists():
        lines = (graded / "key.csv").read_text().splitlines()[1:]
        n = max((len(ln.split(",", 1)[1].strip()) for ln in lines if "," in ln), default=0)

    msg = ""
    if fixes is None:
        fixes, path = {}, exam_dir(folder) / CORRECTIONS
        if path.exists():
            try:
                fixes = g.load_corrections(path, len(g.ANS_X) * len(g.ANS_Y), 1)
            except SystemExit as e:
                return (gr.update(choices=[], value=None), pages, n, {},
                        f"**{path.name} has an error:** {e}")
            msg = f"Loaded {sum(map(fix_count, fixes.values()))} corrections from `{path}`."
    choices = [(page_title(pg), pg["label"]) for pg in listed(pages, fixes, flagged_only)]
    first = choices[0][1] if choices else None
    return (gr.update(choices=choices, value=first), pages, n, fixes,
            msg or f"{len(pages)} sheets graded; {len(choices)} listed.")


fix_count = g.fix_count


def page_title(pg):
    r = pg["row"]
    who = r.get("name") or f"ID {r.get('student_id', '?')}"
    score = f"{r['score']}/{r['total']}" if r.get("score") not in (None, "") else "not graded"
    flags = r.get("flags", "")
    return f"{pg['label']}  ·  {who}  ·  {score}" + (f"  ·  {flags[:70]}" if flags else "")


def review_image(folder, pg, fix):
    """The page from review.pdf (template frame, RGB), with pending corrections drawn."""
    doc = g.fitz.open(exam_dir(folder) / "graded" / "review.pdf")
    xref = doc[pg["image"]].get_images()[0][0]
    img = cv2.imdecode(np.frombuffer(doc.extract_image(xref)["image"], np.uint8),
                       cv2.IMREAD_COLOR)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    for q, a in (fix or {}).get("answers", {}).items():
        x, y = g.question_center(q, 0)
        if a in g.CHOICES:
            x, y = g.question_center(q, g.CHOICES.index(a))
            cv2.rectangle(img, (int(x) - 24, int(y) - 24), (int(x) + 24, int(y) + 24), PURPLE, 4)
        else:
            last = g.question_center(q, len(g.CHOICES) - 1)[0]
            cv2.line(img, (int(x) - 20, int(y)), (int(last) + 20, int(y)), PURPLE, 4)
    return img


def review_show(label, pages, fixes, folder):
    """Image, ID, version and description of the chosen sheet."""
    pg = next((p for p in pages if p["label"] == label), None)
    if pg is None:
        return None, "", "", ""
    fix = fixes.get(label, {})
    r = pg["row"]
    info = f"**{page_title(pg)}**"
    if pg["image"] is None:
        info += "\n\nThis sheet was not graded, so there is no page to click; set its " \
                "version or ID on the right."
        img = None
    else:
        img = review_image(folder, pg, fix)
        printed = g.sheet_choices(g.normalize(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)))
        if printed != len(g.CHOICES):
            info += (f"\n\n**This is a {printed}-choice sheet, but \"Choices per question\" "
                     f"is {len(g.CHOICES)}.** Set it to {printed} before clicking, so clicks "
                     f"land on the right bubbles.")
    return img, fix.get("id") or "", fix.get("version") or "", info


def locate(x, y, n):
    """The (question, answer) a click on the page means, or None.

    A click on a bubble sets that answer; a click just left of the A bubble, on
    the question number, clears the question."""
    best, hit = 1e9, None
    for q in range(1, n + 1):
        for c in range(len(g.CHOICES)):
            bx, by = g.question_center(q, c)
            d = np.hypot(x - bx, y - by)
            if d < best:
                best, hit = d, (q, g.CHOICES[c])
        ax, ay = g.question_center(q, 0)
        if abs(y - ay) <= 16 and ax - 85 <= x <= ax - 20:
            return q, "-"
    return hit if best <= g.BUBBLE_R * 1.7 else None


def listed(pages, fixes, flagged_only):
    """The sheets in the Review tab's list, in order."""
    return [pg for pg in pages
            if not flagged_only or pg["row"].get("flags") or pg["label"] in fixes]


def review_step(label, pages, fixes, flagged_only, delta):
    """The previous (delta -1) or next (+1) sheet in the list; stays at either end."""
    labels = [pg["label"] for pg in listed(pages, fixes, flagged_only)]
    if not labels:
        return gr.update()
    i = labels.index(label) if label in labels else -delta
    return gr.update(value=labels[min(max(i + delta, 0), len(labels) - 1)])


def autosave(fixes, folder):
    """Write corrections.csv after every change; returns a short message."""
    msg, _ = review_save(fixes, folder, 1)   # the ID length is checked when grading
    return f"Saved to `{CORRECTIONS}`."


def review_click(evt: gr.SelectData, label, pages, fixes, n, folder):
    pg = next((p for p in pages if p["label"] == label), None)
    if pg is None or pg["image"] is None:
        return gr.update(), fixes, corrections_table(fixes), "Pick a graded sheet first."
    x, y = evt.index
    hit = locate(x, y, n)
    if hit is None:
        return gr.update(), fixes, corrections_table(fixes), \
            "Click on a bubble (or on the question number to clear the question)."
    q, a = hit
    fixes = {k: {"answers": dict(v["answers"]), "id": v["id"], "version": v["version"]}
             for k, v in fixes.items()}
    fix = fixes.setdefault(label, {"answers": {}, "id": None, "version": None})
    if fix["answers"].get(q) == a:      # the same click again undoes it
        del fix["answers"][q]
        msg = f"Q{q}: correction removed."
    else:
        fix["answers"][q] = a
        msg = f"Q{q} set to {'blank' if a == '-' else a}."
    if not fix_count(fix):
        del fixes[label]
    msg += " " + autosave(fixes, folder)
    return review_image(folder, pg, fixes.get(label)), fixes, corrections_table(fixes), msg


def review_field(value, what, label, fixes, folder=None):
    """Typing in the ID or version box; saved when the box is left (or Enter)."""
    if not label:
        return fixes, corrections_table(fixes), ""
    fixes = {k: {"answers": dict(v["answers"]), "id": v["id"], "version": v["version"]}
             for k, v in fixes.items()}
    fix = fixes.setdefault(label, {"answers": {}, "id": None, "version": None})
    changed = fix[what] != ((value or "").strip() or None)
    fix[what] = (value or "").strip() or None
    if not fix_count(fix):
        del fixes[label]
    msg = autosave(fixes, folder) if folder and changed else ""
    return fixes, corrections_table(fixes), msg


def corrections_table(fixes):
    rows = []
    for label, fix in fixes.items():
        rows += [[label, str(q), a] for q, a in sorted(fix["answers"].items())]
        rows += [[label, w, fix[w]] for w in ("id", "version") if fix[w]]
    return rows


def review_save(fixes, folder, id_digits, label=None, id_value="", version_value=""):
    """Write corrections.csv in the exam folder (including the ID and version boxes of
    the sheet on screen); returns (message, fixes)."""
    id_digits = id_digits or 4   # None when the Grade tab's Advanced was never opened
    if label:
        fixes = review_field(id_value or "", "id", label, fixes)[0]
        fixes = review_field(version_value or "", "version", label, fixes)[0]
    for label, fix in fixes.items():
        if fix["id"] and not (fix["id"].isdigit() and len(fix["id"]) >= int(id_digits)):
            raise gr.Error(f"{label}: the ID must be at least {int(id_digits)} digits.")
        if fix["version"] and not (fix["version"].isdigit()
                                   and len(fix["version"]) == len(g.KEY_X)):
            raise gr.Error(f"{label}: the version must be {len(g.KEY_X)} digits.")
    path = exam_dir(folder) / CORRECTIONS
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["page", "question", "answer"])
        w.writerows(corrections_table(fixes))
    return f"Saved {len(corrections_table(fixes))} corrections to `{path}`.", fixes


# ---------------------------------------------------------------------------
# Key tab: click the correct answers on a blank sheet to write key.csv
# ---------------------------------------------------------------------------
INK = (25, 25, 25)   # RGB, the fill used on printed key sheets


@functools.lru_cache(maxsize=2)
def blank_sheet(template):
    """A blank template at the grader's resolution (template frame, RGB)."""
    page = g.fitz.open(template)[0]
    pix = page.get_pixmap(dpi=g.DPI, colorspace=g.fitz.csRGB)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3]
    return np.ascontiguousarray(img)


def key_draw(n, answers, key_id):
    """The sheet with the key so far: answers filled in, canceled questions struck
    through, questions past n faded, and the key ID bubbled."""
    img = blank_sheet(str(g.DEFAULT_TEMPLATE)).copy()
    r = int(g.BUBBLE_R * 0.8)
    for q in range(1, len(g.ANS_X) * len(g.ANS_Y) + 1):
        (xa, y), (xd, _) = g.question_center(q, 0), g.question_center(q, len(g.CHOICES) - 1)
        if q > n:
            part = img[int(y) - 21:int(y) + 22, int(xa) - 26:int(xd) + 27]
            part[:] = (part * 0.3 + 255 * 0.7).astype(np.uint8)
            continue
        a = answers.get(q) or ""
        if a and a in g.CHOICES:
            x, y = g.question_center(q, g.CHOICES.index(a))
            cv2.circle(img, (int(x), int(y)), r, INK, -1)
        elif a == g.CANCELED:
            cv2.line(img, (int(xa) - 20, int(y)), (int(xd) + 20, int(y)), (120, 120, 120), 3)
    for col, d in enumerate(key_id):
        if d.isdigit():
            cv2.circle(img, (int(g.KEY_X[col]), int(g.DIGIT_Y[int(d)])), r, INK, -1)
    return img


def key_table(n, answers):
    rows = []
    for i in range(0, n, 10):
        qs = range(i + 1, min(i + 10, n) + 1)
        rows.append([f"{qs[0]}-{qs[-1]}", " ".join(answers.get(q, "·") for q in qs)])
    return rows


def key_status(n, answers, key_id):
    missing = [q for q in range(1, n + 1) if q not in answers]
    parts = []
    if missing:
        shown = ", ".join(map(str, missing[:15])) + (" ..." if len(missing) > 15 else "")
        parts.append(f"{len(missing)} of {n} questions not set: {shown}.")
    else:
        parts.append(f"All {n} questions set.")
    if "?" in key_id:
        parts.append("Key ID not complete.")
    return " ".join(parts)


def key_size(value):
    try:
        n = int(value or 0)
    except (TypeError, ValueError):
        n = 0
    return max(1, min(n, len(g.ANS_X) * len(g.ANS_Y)))


def key_view(n, answers, key_id, msg=""):
    """Image, table, ID box and status for the current key."""
    n = key_size(n)
    status = key_status(n, answers, key_id)
    return (key_draw(n, answers, key_id), key_table(n, answers), key_id,
            (msg + " " if msg else "") + status)


def key_click(evt: gr.SelectData, n, answers, key_id):
    """A click on an answer bubble sets (or undoes) that answer; on a question
    number, cancels the question; on a Key field bubble, sets that ID digit."""
    n = key_size(n)
    x, y = evt.index
    answers, msg = dict(answers), ""
    for col, kx in enumerate(g.KEY_X):
        for d, ky in enumerate(g.DIGIT_Y):
            if np.hypot(x - kx, y - ky) <= g.BUBBLE_R * 1.7:
                digits = list(key_id)
                digits[col] = "?" if digits[col] == str(d) else str(d)
                key_id = "".join(digits)
                return (*key_view(n, answers, key_id, f"Key ID {key_id}."), answers)
    hit = locate(x, y, n)
    if hit is None:
        return (*key_view(n, answers, key_id, "Click on a bubble or a question number."),
                answers)
    q, a = hit
    a = g.CANCELED if a == "-" else a
    if answers.get(q) == a:
        del answers[q]
        msg = f"Q{q} cleared."
    else:
        answers[q] = a
        msg = f"Q{q}: {'canceled' if a == g.CANCELED else a}."
    return (*key_view(n, answers, key_id, msg), answers)


def key_typed_id(value, n, answers):
    digits = re.sub(r"[^0-9?]", "", value or "")[:len(g.KEY_X)]
    key_id = digits.ljust(len(g.KEY_X), "?")
    return key_view(n, answers, key_id)


def key_load(folder, key_id):
    """Fill the clicks from the exam folder's key.csv (the version in the Key ID box
    if it is there, else the first one)."""
    path = exam_dir(folder) / "key.csv"
    if not path.exists():
        here = sorted(p.parent.name for p in path.parent.glob("*/key.csv"))
        hint = (f" Subfolders with a key.csv: {', '.join(here)}." if here else "")
        raise gr.Error(f"No key.csv in {path.parent}. Set \"Exam folder\" at the top to "
                       f"the exam's folder (for example exam2).{hint}")
    keys = g.load_keys(str(path))
    version = key_id if key_id in keys else next(iter(keys))
    ans = keys[version]
    extra = sorted(set(ans) - set(g.CHOICES + g.CANCELED))
    if extra:
        raise gr.Error(f"Version {version} has {', '.join(extra)} answers; set \"Choices per "
                       f"question\" to 5 first.")
    answers = {q: a for q, a in enumerate(ans, start=1) if a in g.CHOICES + g.CANCELED}
    shown_id = version if version.isdigit() and len(version) == len(g.KEY_X) else "???"
    others = [v for v in keys if v != version]
    msg = f"Loaded version {version} ({len(ans)} questions) from `{path}`." + (
        f" The file also has {', '.join(others)}." if others else "")
    return (len(ans), answers, *key_view(len(ans), answers, shown_id, msg))


def key_save(folder, n, answers, key_id):
    """Write this version's line in the exam folder's key.csv, keeping the others."""
    n = key_size(n)
    missing = [q for q in range(1, n + 1) if q not in answers]
    if missing:
        raise gr.Error(f"Set or cancel every question first; missing: "
                       f"{', '.join(map(str, missing[:15]))}"
                       + (" ..." if len(missing) > 15 else ""))
    if not (key_id.isdigit() and len(key_id) == len(g.KEY_X)):
        raise gr.Error(f"Enter the {len(g.KEY_X)}-digit key ID first.")
    extra = sorted({answers[q] for q in range(1, n + 1)} - set(g.CHOICES + g.CANCELED))
    if extra:
        raise gr.Error(f"The key has {', '.join(extra)} answers, which the "
                       f"{len(g.CHOICES)}-choice sheet does not have.")
    path = exam_dir(folder) / "key.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = g.load_keys(str(path)) if path.exists() else {}
    keys[key_id] = "".join(answers[q] for q in range(1, n + 1))
    with open(path, "w", newline="") as f:
        f.write("version,answers\n")
        for v, k in keys.items():
            f.write(f"{v},{k}\n")
    others = [v for v in keys if v != key_id]
    return (f"Saved version {key_id} ({n} questions) to `{path}`."
            + (f" Other versions kept: {', '.join(others)}." if others else "")
            + " The Prepare exam tab can now make the key sheet and student sheet from it.")


def build():
    with gr.Blocks(title="Bubble-sheet grader", delete_cache=(1800, 4 * 3600)) as app:
        gr.Markdown("# Bubble-sheet grader\nRuns on this computer only; it reads and writes "
                    "the files in the exam folder. "
                    f"[Step-by-step guide]({GUIDE_URL}).")
        with gr.Row(equal_height=False):
            exam = gr.Textbox(label="Exam folder", value=str(Path.cwd()), scale=4,
                              lines=1, max_lines=1,
                              info="The folder with the exam's files: scans, key or .tex, "
                                   "gradebook. In Finder, Option-Command-C copies a "
                                   "folder's path.")
            choices = gr.Radio([("4 (A-D)", 4), ("5 (A-E)", 5)], value=4, scale=1,
                               label="Choices per question",
                               info="Which answer sheet the exam uses; every tab follows it.")
        with gr.Row(equal_height=False):
            found = gr.Markdown()
            refresh_btn = gr.Button("Refresh", scale=0, min_width=100)

        # ---- 1 Prepare exam ------------------------------------------------------
        with gr.Tab("1 Prepare exam"):
            gr.Markdown("Make the key from the exam LaTeX (or a key CSV), and the sheets "
                        "to print. Everything is written to the exam folder.")
            with gr.Row():
                with gr.Column():
                    p_source = gr.Dropdown(label="Exam .tex or key CSV (in the exam folder)",
                                           choices=[])
                    p_id = gr.Textbox(label="Key ID (3 digits, bubbled on the sheets)",
                                      placeholder="e.g. 322")
                with gr.Column():
                    p_exam = gr.Textbox(label="Exam name", placeholder="Exam 2")
                    p_course = gr.Textbox(label="Course", placeholder="CSE4001 Fall 2026")
            with gr.Accordion("Advanced", open=False):
                with gr.Row():
                    p_cancel = gr.Textbox(label="Cancel questions", placeholder="5,12")
                    p_key_sheet = gr.Checkbox(label="Key sheet (answers bubbled)", value=True)
                    p_student_sheet = gr.Checkbox(label="Student sheet to print", value=True)
            p_go = gr.Button("Make key and sheets", variant="primary")
            p_status = gr.Markdown()
            with gr.Row():
                p_open = gr.Button("Open exam folder")
                p_msg = gr.Markdown()
            p_table = gr.Dataframe(headers=["version", "questions", "answers"],
                                   interactive=False)
            with gr.Accordion("Grader output", open=False):
                p_log = gr.Textbox(lines=10, show_label=False)

        # ---- 1b Key by clicking --------------------------------------------------
        with gr.Tab("1b Key by clicking"):
            gr.Markdown(
                "For an exam that is not in LaTeX: make the answer key by clicking. Click "
                "the correct bubble for each question (click again to undo), or the "
                "question number to cancel it. Click the Key field's bubbles, or type "
                "below, to set the key ID. \"Save key\" writes this version to `key.csv` "
                "in the exam folder; then use 1 Prepare exam to print the sheets.")
            with gr.Row():
                k_n = gr.Number(label="Number of questions", value=100, precision=0,
                                minimum=1, maximum=len(g.ANS_X) * len(g.ANS_Y))
                k_id = gr.Textbox(label="Key ID (3 digits)", value="???")
                k_load = gr.Button("Load key.csv")
                k_clear = gr.Button("Clear")
            with gr.Row():
                with gr.Column(scale=3):
                    k_img = gr.Image(value=key_draw(100, {}, "???"), label="Click a bubble",
                                     interactive=False, type="numpy", height=1000)
                with gr.Column(scale=1):
                    k_table = gr.Dataframe(value=key_table(100, {}),
                                           headers=["questions", "answers"],
                                           interactive=False, label="Key")
                    k_save = gr.Button("Save key", variant="primary")
                    k_msg = gr.Markdown(key_status(100, {}, "???"))
            k_answers = gr.State({})

        # ---- 2 Grade -------------------------------------------------------------
        with gr.Tab("2 Grade"):
            with gr.Row():
                with gr.Column():
                    scans = gr.CheckboxGroup(label="Scanned sheets (in the exam folder)",
                                             choices=[])
                    key = gr.Dropdown(label="Answer key", choices=[])
                with gr.Column():
                    book = gr.Dropdown(label="Canvas gradebook export", choices=[NO_BOOK],
                                       value=NO_BOOK)
                    assignment = gr.Dropdown(label="Gradebook column to fill", choices=[],
                                             allow_custom_value=True)
            with gr.Row():
                cancel = gr.Textbox(label="Cancel questions (optional)",
                                    placeholder="5,12  or per version: 322:5,117:9")
                canceled = gr.Radio([("Leave out of the total", "drop"),
                                     ("Give everyone the point", "credit")],
                                    value="credit", label="Canceled questions")
            with gr.Accordion("Advanced", open=False):
                with gr.Row():
                    key_id = gr.Textbox(label="Key ID for a .tex key",
                                        placeholder="empty: the .tex key grades every sheet")
                    nq = gr.Number(label="Number of questions (empty: key length)",
                                   precision=0, value=None)
                    digits = gr.Number(label="Student ID digits", value=4, precision=0,
                                       minimum=1, maximum=6)
                with gr.Row():
                    thr = gr.Slider(0.2, 0.5, value=0.35, step=0.01,
                                    label="Mark threshold (lower picks up lighter marks; "
                                          "keep above 0.22)")
                    hand = gr.Checkbox(label="Read handwritten ID digits when bubbles "
                                             "are blank", value=True)
            go = gr.Button("Grade", variant="primary")
            status = gr.Markdown()
            with gr.Row():
                open_review = gr.Button("Open review.pdf")
                open_folder = gr.Button("Open graded folder")
                split_btn = gr.Button("One PDF per student")
            open_msg = gr.Markdown()
            gr.Markdown("### Sheets to check")
            flagged = gr.Dataframe(interactive=False, wrap=True)
            gr.Markdown("### All sheets")
            table = gr.Dataframe(interactive=False, wrap=True)
            with gr.Accordion("Grader output", open=False):
                log = gr.Textbox(lines=14, show_label=False)

        # ---- 3 Review ------------------------------------------------------------
        with gr.Tab("3 Review"):
            gr.Markdown(
                "Click the bubble the student meant to set that answer, or the question "
                "number to clear a stray mark; click the same place again to undo. Every "
                "change is saved to `corrections.csv` in the exam folder right away, and "
                "grading applies that file. The left and right arrow keys go to the "
                "previous and next sheet.")
            with gr.Row():
                r_load = gr.Button("Load graded sheets")
                r_flagged = gr.Checkbox(label="Only sheets with flags or corrections",
                                        value=True)
            with gr.Row(equal_height=True):
                r_prev = gr.Button("◀ Previous", elem_id="review-prev", scale=0,
                                   min_width=120)
                r_page = gr.Dropdown(label="Sheet", choices=[], scale=1)
                r_next = gr.Button("Next ▶", elem_id="review-next", scale=0, min_width=120)
            r_info = gr.Markdown()
            with gr.Row():
                with gr.Column(scale=3):
                    r_img = gr.Image(label="Click a bubble", interactive=False,
                                     type="numpy", height=1000)
                with gr.Column(scale=1):
                    r_id = gr.Textbox(label="Student ID (last digits, or the full SIS "
                                            "User ID)")
                    r_version = gr.Textbox(label="Version (3-digit key ID)")
                    r_table = gr.Dataframe(headers=["page", "question", "answer"],
                                           interactive=False, label="Corrections")
                    r_regrade = gr.Button("Grade again", variant="primary")
                    r_msg = gr.Markdown()
            r_pages, r_n, r_fixes = gr.State([]), gr.State(0), gr.State({})

        # ---- Events --------------------------------------------------------------
        grade_inputs = [scans, key, key_id, book, assignment, cancel, canceled, nq, thr,
                        digits, hand]
        files_out = [found, scans, key, book, assignment, p_source]
        files_in = [exam, scans, key, book, assignment, p_source]   # keep what was chosen

        # A different exam folder starts fresh, with the likely files chosen; Refresh
        # (and the refreshes after each action) keep what was already chosen.
        for event in (exam.submit, exam.blur):
            event(refresh, exam, files_out)
        refresh_btn.click(refresh, files_in, files_out)
        book.change(assignments, [exam, book], assignment)

        p_go.click(prepare, [p_source, p_id, p_exam, p_course, p_cancel, exam,
                             p_key_sheet, p_student_sheet],
                   [p_status, p_table, p_log]).then(refresh, files_in, files_out)
        p_open.click(lambda d: open_path(exam_dir(d)), exam, p_msg)

        k_img.select(key_click, [k_n, k_answers, k_id],
                     [k_img, k_table, k_id, k_msg, k_answers])
        k_n.change(lambda n, a, i: key_view(n, a, i), [k_n, k_answers, k_id],
                   [k_img, k_table, k_id, k_msg])
        for event in (k_id.blur, k_id.submit):
            event(key_typed_id, [k_id, k_n, k_answers], [k_img, k_table, k_id, k_msg])
        k_load.click(key_load, [exam, k_id], [k_n, k_answers, k_img, k_table, k_id, k_msg])
        k_clear.click(lambda n: ({}, *key_view(n, {}, "???", "Cleared.")), k_n,
                      [k_answers, k_img, k_table, k_id, k_msg])
        k_save.click(key_save, [exam, k_n, k_answers, k_id], k_msg).then(
            refresh, files_in, files_out)

        go.click(grade, grade_inputs + [exam], [status, table, flagged, log]).then(
            refresh, files_in, files_out)
        open_review.click(lambda d: open_path(exam_dir(d) / "graded" / "review.pdf"),
                          exam, open_msg)
        open_folder.click(lambda d: open_path(exam_dir(d) / "graded"), exam, open_msg)
        split_btn.click(split_pages, exam, open_msg)

        def load(folder, flagged_only):
            dd, pages, n, fixes, msg = review_load(folder, flagged_only)
            return dd, pages, n, fixes, corrections_table(fixes), msg

        def must_be_loaded(pages):
            if not pages:   # else an empty list would replace the saved file
                raise gr.Error("Click \"Load graded sheets\" first, so the "
                               "corrections already saved are kept.")

        def regrade(fixes, pages, folder, flagged_only, label, id_value, version_value,
                    *grade_args):
            must_be_loaded(pages)
            msg, fixes = review_save(fixes, folder, grade_args[9], label, id_value,
                                     version_value)
            status_, tbl, flg, lg = grade(*grade_args, folder)
            dd, pages, n, _, _ = review_load(folder, flagged_only, fixes)
            dd["value"] = label   # stay on the same sheet, showing the new page
            img, id_value, version_value, info = review_show(label, pages, fixes, folder)
            return (status_, tbl, flg, lg, dd, pages, n, fixes, corrections_table(fixes),
                    img, id_value, version_value, info,
                    msg + " Graded again; the Grade tab has the new results.")

        r_load.click(load, [exam, r_flagged], [r_page, r_pages, r_n, r_fixes, r_table, r_msg])
        r_flagged.change(lambda f, fl, fx: review_load(f, fl, fx)[0],
                         [exam, r_flagged, r_fixes], r_page)
        r_page.change(review_show, [r_page, r_pages, r_fixes, exam],
                      [r_img, r_id, r_version, r_info])
        for button, delta in [(r_prev, -1), (r_next, 1)]:
            button.click(lambda l, p, fx, fl, d=delta: review_step(l, p, fx, fl, d),
                         [r_page, r_pages, r_fixes, r_flagged], r_page)
        r_img.select(review_click, [r_page, r_pages, r_fixes, r_n, exam],
                     [r_img, r_fixes, r_table, r_msg])
        for box, what in [(r_id, "id"), (r_version, "version")]:
            for event in (box.blur, box.submit):   # leaving the box, or Enter: saved
                event(lambda v, l, f, d, w=what: review_field(v, w, l, f, d),
                      [box, r_page, r_fixes, exam], [r_fixes, r_table, r_msg])
        r_regrade.click(
            regrade,
            [r_fixes, r_pages, exam, r_flagged, r_page, r_id, r_version] + grade_inputs,
            [status, table, flagged, log, r_page, r_pages, r_n, r_fixes, r_table,
             r_img, r_id, r_version, r_info, r_msg])

        # The choices setting: the grader's layout follows it, and the Key tab redraws.
        # On page load the setting is back at its default, so the layout is reset too,
        # and the file lists are filled from the exam folder.
        def set_layout(n, k_count, k_ans, k_key):
            g.set_choices(int(n))
            return key_view(k_count, k_ans, k_key, f"Sheet with {int(n)} choices.")

        choices.change(set_layout, [choices, k_n, k_answers, k_id],
                       [k_img, k_table, k_id, k_msg])
        app.load(set_layout, [choices, k_n, k_answers, k_id],
                 [k_img, k_table, k_id, k_msg]).then(refresh, exam, files_out)
    return app


def main():
    build().launch(server_name="127.0.0.1", inbrowser="--no-browser" not in sys.argv,
                   share=False, footer_links=[], head=DARK + ARROWS)


if __name__ == "__main__":
    main()
