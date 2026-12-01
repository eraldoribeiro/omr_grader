"""Make the 5-choice sheet, omrgrader/Sheet100QA5.pdf, from Sheet100QA4.pdf.

python make_sheet5.py [SRC.pdf OUT.pdf]

Everything outside the answer area (corner squares, timing bar, Student ID and Key
fields, name boxes) is kept. The answer area is covered and redrawn with columns
A-E at the original bubble size and spacing, using the width the 4-choice grid
leaves unused. The bubble positions must match ANS_X5 in omrgrader/grader.py.
"""
import sys
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent / "omrgrader"
SRC, OUT = (sys.argv[1:3] if len(sys.argv) == 3
            else (HERE / "Sheet100QA4.pdf", HERE / "Sheet100QA5.pdf"))
PX = 72 / 200          # template pixels (200 dpi) -> PDF points

# Measured from Sheet100QA4.pdf (template pixels).
BUBBLE_D = 27.9        # bubble diameter
STEP = 44.5            # distance between choices
SQUARE = 27.8          # header square side
ROWS_Y = [854.0, 893.0, 931.5, 970.5, 1009.5, 1093.0, 1131.5, 1170.5, 1209.5, 1248.5,
          1331.5, 1370.5, 1409.5, 1448.5, 1487.5, 1570.5, 1609.5, 1648.5, 1687.5, 1726.0,
          1809.5, 1848.5, 1887.5, 1926.0, 1965.0]
HEADER_Y = [812.2, 1051.1, 1290.0, 1528.9, 1767.8, 2006.7]   # header row centers
OLD_AREA = (338, 790, 1312, 2030)                              # covers the old grid

# New layout: 5 choices, 4 columns of 25, columns 290 px apart, centered on the page.
CHOICES = "ABCDE"
PITCH = 290.0
A_X = [326.0 + i * PITCH for i in range(4)]
NUM_DX = -49.0         # question number center, left of the A bubble
SQ_DX = -63.7 + SQUARE / 2   # header square center, left of the A bubble
END_SQ_DX = 36.0 + SQUARE / 2  # right-end square center, right of the last E bubble

GRAY = (0.502, 0.502, 0.502)


def text_centered(page, x, y, text, font, size=8.0):
    """Text centered at (x, y) template pixels."""
    w = pymupdf.get_text_length(text, fontname=font, fontsize=size)
    page.insert_text(((x * PX) - w / 2, (y * PX) + size * 0.34), text,
                     fontname=font, fontsize=size, color=(0, 0, 0), overlay=True)


def main():
    doc = pymupdf.open(SRC)
    page = doc[0]
    # The original fixed "57" with a white patch and an annotation; drop that annotation.
    for a in list(page.annots()):
        if OLD_AREA[1] < a.rect.y0 / PX < OLD_AREA[3] and OLD_AREA[0] < a.rect.x0 / PX < OLD_AREA[2]:
            page.delete_annot(a)
    x0, y0, x1, y1 = OLD_AREA
    page.draw_rect(pymupdf.Rect(x0 * PX, y0 * PX, x1 * PX, y1 * PX), color=None,
                   fill=(1, 1, 1), overlay=True)

    for ax in A_X:                                   # header rows
        for hy in HEADER_Y:
            c = ax + SQ_DX
            page.draw_rect(pymupdf.Rect((c - SQUARE / 2) * PX, (hy - SQUARE / 2) * PX,
                                        (c + SQUARE / 2) * PX, (hy + SQUARE / 2) * PX),
                           color=None, fill=(0, 0, 0), overlay=True)
            for i, letter in enumerate(CHOICES):
                text_centered(page, ax + i * STEP, hy, letter, "Times-Bold")
    end_x = A_X[-1] + (len(CHOICES) - 1) * STEP + END_SQ_DX
    for hy in HEADER_Y:
        page.draw_rect(pymupdf.Rect((end_x - SQUARE / 2) * PX, (hy - SQUARE / 2) * PX,
                                    (end_x + SQUARE / 2) * PX, (hy + SQUARE / 2) * PX),
                       color=None, fill=(0, 0, 0), overlay=True)

    r = BUBBLE_D / 2 * PX
    for col, ax in enumerate(A_X):                   # numbers and bubbles
        for row, ry in enumerate(ROWS_Y):
            q = col * 25 + row + 1
            text_centered(page, ax + NUM_DX, ry, str(q), "Times-Roman")
            for i in range(len(CHOICES)):
                page.draw_circle(((ax + i * STEP) * PX, ry * PX), r, color=GRAY,
                                 fill=(1, 1, 1), width=0.5, overlay=True)
    doc.save(OUT, garbage=3, deflate=True)
    print("A bubbles at x =", A_X, "; last E at", A_X[-1] + 4 * STEP)


main()
