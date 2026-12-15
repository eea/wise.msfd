# pylint: skip-file
"""Generate compliance chart legend PNGs styled like legend_A09Q4.png.

Layout: colored square swatch + dark-gray label text, wrapped into rows.
Long labels wrap onto a second line with a hanging indent under the text.
Colors follow QUESTION_SCORE_COLORS in wise.msfd.compliance.admin.export.

Usage: python3 _make_legend.py
"""
from __future__ import absolute_import

from PIL import Image, ImageDraw, ImageFont

NOT_CLEAR = 'Not clear'
NOT_RELEVANT = 'Not relevant'

# score -> color hex (matches QUESTION_SCORE_COLORS, export.py)
COLORS = {
    '1':      '#00b400',  # green
    '0.75':   '#96eb96',  # light green
    '0.5':    '#ffcc99',  # peach
    '0.25':   '#ff9696',  # light red
    '0':      '#ff5a5a',  # red
    '0.250':  '#b8d1e0',  # blue
    '/':      '#eeeeee',  # gray
}

# question id -> list of (score, answer label)  (from questions_*-2024.xml)
LEGENDS = {
    'A09Q1': [
        ('1',     'Primary criterion used with 2017 code'),
        ('1',     'Primary criterion replaced with secondary criterion '
                  '(with adequate justification) - applicable for D5C5 only'),
        ('1',     'Primary criterion not used (with adequate justification)'),
        ('0',     'Primary criterion not used (with inadequate justification)'),
        ('0.250', NOT_CLEAR),
        ('/',     NOT_RELEVANT),
    ],
    'A09Q2': [
        ('1',     'Secondary criterion used with 2017 code'),
        ('0',     'Secondary criterion not used'),
        ('0.250', NOT_CLEAR),
        ('/',     NOT_RELEVANT),
    ],
    'A09Q3': [
        ('1',     'Adequate qualitative aspects specified for this criterion'),
        ('0.5',   'Partially adequate qualitative aspects '
                  'specified for this criterion'),
        ('0',     'Qualitative aspects not specified for this criterion'),
        ('0.250', NOT_CLEAR),
        ('/',     NOT_RELEVANT),
    ],
    'A09Q7': [
        ('1',     'Good level of ambition for all elements and features'),
        ('0.5',   'Good level of ambition for some elements and features '
                  '(poor or not defined for others)'),
        ('0.25',  'Poor level of ambition for all elements and features'),
        ('0',     'Level of ambition not defined (GES extent threshold not '
                  'defined) for all elements and features'),
        ('0.250', NOT_CLEAR),
        ('/',     NOT_RELEVANT),
    ],
    'A08Q1': [
        ('1',     '76-100% of criteria elements are reported'),
        ('0.75',  '51-75% of criteria elements are reported'),
        ('0.5',   '26-50% of criteria elements are reported'),
        ('0.25',  '1-25% of criteria elements are reported'),
        ('0',     'No criteria elements reported'),
        ('0.250', NOT_CLEAR),
        ('/',     NOT_RELEVANT),
    ],
    'A08Q2': [
        ('1',     '76-100% of parameters, criteria and elements reported '
                  'with status assessments'),
        ('0.75',  '51-75% of parameters, criteria and elements reported '
                  'with status assessments'),
        ('0.5',   '26-50% of parameters, criteria and elements reported '
                  'with status assessments'),
        ('0.25',  '1-25% of parameters, criteria and elements reported with '
                  'status assessments / not clear'),
        ('0',     'No parameters, criteria and elements reported with status '
                  'assessments'),
        ('/',     NOT_RELEVANT),
    ],
    'A08Q3': [
        ('1',     'Adequate evidence (parameter)'),
        ('1',     'Adequate evidence (criteria)'),
        ('0.5',   'Partially adequate evidence (parameter)'),
        ('0.5',   'Partially adequate evidence (criteria)'),
        ('0.25',  'Limited/unclear evidence (parameter)'),
        ('0.25',  'Limited/unclear evidence (criteria)'),
        ('0',     'No adequate evidence reported (parameter)'),
        ('0',     'No adequate evidence reported (criteria)'),
        ('/',     'Not relevant (parameter)'),
        ('/',     'Not relevant (criteria)'),
    ],
    'A08Q4': [
        ('1',     'Adequate explanation'),
        ('0.5',   'Partially adequate explanation'),
        ('0.25',  'Limited/unclear explanation'),
        ('0',     'No explanation'),
        ('/',     NOT_RELEVANT),
    ],
    'A08Q5': [
        ('1',     'Extent of pressure is reported for this criterion'),
        ('1',     'Extent of impact is reported for this criterion'),
        ('1',     'Extent of good state is reported for this criterion'),
        ('0.5',   'Extent of pressure is partially reported for this criterion'),
        ('0.5',   'Extent of impact is partially reported for this criterion'),
        ('0.5',   'Extent of good state is partially reported for this criterion'),
        ('0',     'Extent of pressure is not reported for this criterion'),
        ('0',     'Extent of impact is not reported for this criterion'),
        ('0',     'Extent of good state is not reported for this criterion'),
        ('/',     NOT_RELEVANT),
    ],
    'A08Q6': [
        ('1',     'Status for this criterion assessed against the latest '
                  'GES determination'),
        ('0.5',   'Status for this criterion partially assessed against the '
                  'latest GES determination'),
        ('0',     'Status not assessed against the latest GES determination'),
        ('0.250', NOT_CLEAR),
        ('/',     NOT_RELEVANT),
    ],
}

FONT_PATH = '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'
FONT_SIZE = 17
TEXT_COLOR = (51, 51, 51)          # #333
SWATCH_W = 17
SWATCH_H = 16
GAP_ICON_TEXT = 7                  # between swatch and its text
GAP_ITEM = 30                      # between legend items on the same row
LEFT_PAD = 20
TOP_PAD = 12
ROW_GAP = 8                        # vertical gap between rows
MAX_WIDTH = 1200
TEXT_MAX_W = 600                   # max line width for wrapped labels

OUT_DIR = 'src/wise/msfd/compliance/nationaldescriptors/chartlegends'


def wrap_text(text, font, max_w):
    """Word-wrap text to lines each <= max_w wide."""
    words = text.split()
    lines = []
    cur = ''
    for w in words:
        cand = w if not cur else cur + ' ' + w
        if font.getlength(cand) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def item_block_lines(score, label, font):
    return wrap_text(label, font, TEXT_MAX_W)


def item_width(score, label, font):
    """Width of an item (swatch + gap + widest wrapped line)."""
    lines = item_block_lines(score, label, font)
    text_w = max(font.getlength(l) for l in lines)
    return SWATCH_W + GAP_ICON_TEXT + text_w


def make_legend(items, out_path):
    font = ImageFont.truetype(FONT_PATH, FONT_SIZE)

    # wrap items into rows by measured (wrapped) width
    # budget accounts for the left padding and a right margin
    row_budget = MAX_WIDTH - LEFT_PAD - 10
    rows = []
    current = []
    current_w = 0
    for item in items:
        w = item_width(item[0], item[1], font)
        if current and current_w + GAP_ITEM + w > row_budget:
            rows.append(current)
            current = []
            current_w = 0
        if current:
            current_w += GAP_ITEM
        current.append(item)
        current_w += w
    if current:
        rows.append(current)

    def row_height(row):
        h = 0
        for _, label in row:
            n = len(item_block_lines(None, label, font))
            h = max(h, n * (FONT_SIZE + 4))
        return max(SWATCH_H, h)

    heights = [row_height(r) for r in rows]
    height = TOP_PAD * 2 + sum(heights) + ROW_GAP * (len(rows) - 1)

    im = Image.new('RGBA', (MAX_WIDTH, height), (255, 255, 255, 255))
    draw = ImageDraw.Draw(im)

    y = TOP_PAD
    for r, row in enumerate(rows):
        x = LEFT_PAD
        block_h = heights[r]
        for score, label in row:
            col = COLORS[score]
            lines = item_block_lines(score, label, font)
            # swatch: vertically centered in the text block
            swatch_y = y + (block_h - SWATCH_H) // 2
            draw.rectangle([x, swatch_y, x + SWATCH_W, swatch_y + SWATCH_H],
                           fill=col)
            # text: left-aligned, hanging indent, vertically centered
            tx = x + SWATCH_W + GAP_ICON_TEXT
            line_h = FONT_SIZE + 4
            text_block_h = len(lines) * line_h
            ty = y + (block_h - text_block_h) // 2
            for ln, line in enumerate(lines):
                draw.text((tx, ty + ln * line_h + FONT_SIZE // 2), line,
                          font=font, fill=TEXT_COLOR, anchor='lm')
            x += item_width(score, label, font) + GAP_ITEM
        y += block_h + ROW_GAP

    im.save(out_path)
    return im.size


def main():
    for qid, items in LEGENDS.items():
        out = '{}/legend_{}.png'.format(OUT_DIR, qid)
        size = make_legend(items, out)
        print('wrote', out, size)


if __name__ == '__main__':
    main()
