# pylint: skip-file
"""Serialization helpers for the MSFD data explorer API.

These turn the presentation logic that the legacy explorer keeps inside
``wise.msfd.utils.print_value`` and ``wise.msfd.base.BaseUtil.name_as_title``
into plain, JSON friendly structures. No HTML is produced here; rendering is
left entirely to the frontend.
"""
from __future__ import absolute_import

import re
from datetime import date, datetime

from wise.msfd.labels import COMMON_LABELS, DISPLAY_LABELS, GES_LABELS
from wise.msfd.utils import TRANSFORMS

TAG_RE = re.compile(r'<[^>]+>')
ART11_NAME_RE = re.compile(r'^Q\d+\w\s+')


def strip_tags(value):
    """Remove HTML tags, keeping the readable text."""
    if isinstance(value, str):
        return TAG_RE.sub('', value)

    return value


def to_text(value):
    """Best effort conversion of a database value to a plain string."""
    if value is None:
        return None

    if isinstance(value, str):
        return value.strip()

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    return u'{}'.format(value)


def as_json_value(value):
    """Make a database value JSON serializable."""
    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if value is None or isinstance(value, (str, int, float, bool)):
        return value

    return to_text(value)


def format_number(value):
    """Format a numeric value with thousands separators and no decimals."""
    if value is None or value == '':
        return None

    try:
        number = float(value)
    except (TypeError, ValueError):
        return to_text(value)

    return u'{:,.0f}'.format(number)


def format_area(value):
    """Format an area value (e.g. ``324999.6`` -> ``'325,000'``).

    The measuring unit is carried by the column label (``Area (km\u00b2)``),
    not by the cell value, so the table stays easy to scan and to sort.
    """
    return format_number(value)


def is_empty(value):
    """A value is empty when it is ``None`` or a blank string."""
    if value is None:
        return True

    if isinstance(value, str) and not value.strip():
        return True

    return False


def _item_rows(value):
    """Normalize a legacy transform result into a ``(code, label)`` list.

    Handles the shapes ``common_split_transform`` can return: an ``ItemList``
    of ``ItemLabel`` rows (packed cell), a bare ``ItemLabel`` (single value)
    and a plain string (nothing was transformed).

    ``ItemLabel`` subclasses ``tuple``, so the pair is unpacked directly; the
    duck-typed fallback keeps this working if a label instance ever stops
    being tuple-like.
    """
    rows = getattr(value, 'rows', None)

    if rows is None:
        rows = [value]

    out = []

    for row in rows:
        if isinstance(row, (tuple, list)) and len(row) == 2:
            code, label = row
        elif hasattr(row, 'name') and hasattr(row, 'title'):
            code, label = row.name, row.title
        elif isinstance(row, str):
            code = label = row
        else:
            continue

        code = (code or '').strip()
        label = (label or '').strip()

        if code or label:
            out.append((code, label or code))

    return out


def serialize_transformed_cell(value, field_name=None):
    """Serialize a cell whose legacy transform may return ``ItemList`` rows.

    ``TRANSFORMS['GEScomponent']`` and friends split a semicolon packed cell
    into a list of ``ItemLabel`` pairs; their string form is legacy HTML, so
    serializing that string would leak ``<em title=...>`` markup into the
    frontend. This turns the pairs into the plain ``{raw, text, tooltip,
    items}`` shape of :func:`serialize_multi_cell` instead: one bullet per
    token, the codes kept as the tooltip whenever a label differs.
    """
    if is_empty(value):
        return {'raw': None, 'text': None, 'tooltip': None, 'items': None,
                'empty': True}

    rows = _item_rows(value)

    if rows:
        labels = [label for _, label in rows]
        codes = [code for code, _ in rows]
        text = u', '.join(labels)
        tooltip = (u'; '.join(codes)
                   if labels != codes and any(codes) else None)

        return {
            'raw': as_json_value(value),
            'text': text or None,
            'tooltip': tooltip,
            'items': labels or None,
            'empty': not text,
        }

    # a single value that no transform touched: the plain cell shape
    return serialize_cell(value, field_name)


def serialize_cell(value, field_name=None,
                   blacklist_labels=(), transforms=None):
    """Serialize one database value into a ``{raw, text, tooltip, empty}`` dict.

    The logic mirrors ``ItemDisplayForm.print_value``:

    * fields listed in ``blacklist_labels`` are printed raw, without any
      transform or glossary lookup;
    * fields listed in ``transforms`` are transformed (e.g. ``CountryCode``);
    * any other string that matches a glossary key is displayed as its label,
      with the raw code kept as a tooltip (this is what the legacy markup does
      with ``<span title="code">label</span>``).

    The blacklist deliberately wins over ``transforms``: it is used for free
    text / reported values (Article 19.3 URLs and names) that must reach the
    frontend exactly as filed. Some of those field names also carry a legacy
    HTML-producing transform (``DataAccess``), which would otherwise leak
    markup into the cell.
    """
    if transforms is None:
        transforms = TRANSFORMS

    if is_empty(value):
        return {'raw': None, 'text': None, 'tooltip': None, 'empty': True}

    raw = as_json_value(value)
    text = to_text(value)
    tooltip = None

    if field_name and field_name in blacklist_labels:
        text = to_text(value)
    elif field_name and field_name in transforms:
        try:
            text = to_text(transforms[field_name](value))
        except Exception:
            text = to_text(value)
    elif isinstance(text, str) and text in COMMON_LABELS:
        label = to_text(strip_tags(COMMON_LABELS[text]))
        tooltip = text
        text = label

    return {
        'raw': raw,
        'text': text or None,
        'tooltip': tooltip,
        'empty': not text,
    }


def serialize_multi_cell(value, separator=';', item_labeler=None):
    """Serialize a cell that packs several codes joined by ``separator``.

    Each token is run through ``item_labeler`` (the glossary lookup by
    default). The labels are joined with ``', '`` for a flat ``text`` (used by
    CSV export and sorting) and are also returned as an ``items`` list so the
    frontend can render one bullet per token. The raw reported value is kept as
    both ``raw`` and ``tooltip`` so the frontend can still show exactly what
    was filed.
    """
    if is_empty(value):
        return {
            'raw': None,
            'text': None,
            'tooltip': None,
            'items': None,
            'empty': True,
        }

    if item_labeler is None:
        item_labeler = glossary_label

    raw = as_json_value(value)
    tokens = [
        token.strip()
        for token in to_text(value).split(separator)
        if token.strip()
    ]
    labels = [item_labeler(token) for token in tokens]
    text = u', '.join(labels)
    tooltip = to_text(value) if labels != tokens else None

    return {
        'raw': raw,
        'text': text or None,
        'tooltip': tooltip,
        'items': labels or None,
        'empty': not text,
    }


#: separators used by ``format='grouped_multi'`` cells. The packing is done in
#: SQL (see the Article 9/2012 provider), so the provider and this serializer
#: import the same constants instead of duplicating control characters. The
#: codes themselves are user reported free text, so control characters are used
#: to keep the three levels (row / feature type / feature) collision free.
GROUP_SEPARATOR = u'\x1e'
TYPE_SEPARATOR = u'\x1f'
ITEM_SEPARATOR = u'\x1d'


def serialize_grouped_multi_cell(value, item_separator=ITEM_SEPARATOR,
                                 type_separator=TYPE_SEPARATOR,
                                 group_separator=GROUP_SEPARATOR,
                                 item_labeler=None, group_labeler=None):
    """Serialize a cell packing ``(feature type, features)`` groups.

    The cell packs several groups per parent row; each group packs several
    feature codes. A feature code may itself be comma packed
    (``'BirdsAll,Acidification'``), so every code is split on the comma as
    well as on the item separator. Groups and features are de-duplicated and
    ordered by their displayed label.

    Returns ``{raw, text, tooltip, empty, groups}``: ``groups`` is the
    ``[{label, items: [...]}, ...]`` list the frontend renders as headings with
    bullets, while ``text`` is the flat ``'Type: a, b; Type2: c'`` string used
    by the CSV export and by sorting. ``raw`` keeps the same shape with the raw
    codes, and doubles as the tooltip whenever a label differs from its code.
    """
    if is_empty(value):
        return {
            'raw': None,
            'text': None,
            'tooltip': None,
            'groups': None,
            'empty': True,
        }

    if item_labeler is None:
        item_labeler = glossary_label

    if group_labeler is None:
        group_labeler = to_text

    collected = {}

    for chunk in to_text(value).split(group_separator):
        if not chunk.strip():
            continue

        parts = chunk.split(type_separator, 1)
        type_raw = parts[0].strip()
        features = parts[1] if len(parts) > 1 else u''

        for packed in features.split(item_separator):
            for token in packed.split(u','):
                token = token.strip()

                if token:
                    collected.setdefault(type_raw, set()).add(token)

    if not collected:
        return {
            'raw': None,
            'text': None,
            'tooltip': None,
            'groups': None,
            'empty': True,
        }

    def group_sort_key(type_raw):
        return (group_labeler(type_raw) or type_raw or u'').lower()

    def item_sort_key(token):
        return (item_labeler(token) or token or u'').lower()

    groups = []
    text_parts = []
    raw_parts = []

    for type_raw in sorted(collected, key=group_sort_key):
        tokens = sorted(collected[type_raw], key=item_sort_key)
        type_label = group_labeler(type_raw) or type_raw or u''
        item_labels = [item_labeler(token) for token in tokens]

        groups.append({'label': type_label, 'items': item_labels})
        text_parts.append(u'{}: {}'.format(
            type_label, u', '.join(item_labels)))
        raw_parts.append(u'{}: {}'.format(type_raw, u', '.join(tokens)))

    text = u'; '.join(text_parts)
    raw = u'; '.join(raw_parts)

    return {
        'raw': raw,
        'text': text or None,
        'tooltip': raw if raw != text else None,
        'groups': groups or None,
        'empty': not text,
    }


def name_as_title(text, article='ALL'):
    """Mirror of ``BaseUtil.name_as_title`` without needing a form instance."""
    if not text:
        return text

    labels = {}
    labels.update(DISPLAY_LABELS.get('ALL', {}))
    labels.update(DISPLAY_LABELS.get(article, {}))

    if text in labels:
        return labels[text]

    text = text.replace('_', ' ')
    text = ART11_NAME_RE.sub('', text)

    for idx in range(len(text) - 1):
        if text[idx].islower() and text[idx + 1].isupper():
            text = (text[:idx + 1] + ' ' + text[idx + 1].lower() +
                    text[idx + 2:])

    return text


def glossary_label(value, fallback=None):
    """Return the human readable label for a glossary code."""
    if value is None:
        return fallback

    default = fallback if fallback is not None else value

    return to_text(strip_tags(COMMON_LABELS.get(value, default)))


def country_label(code):
    """Return the human readable label for a country code."""
    if not code:
        return code

    countries = getattr(GES_LABELS, 'countries', {})

    return countries.get(code, code)


def mru_label(value):
    """Format a Marine Reporting Unit id as ``label (id)``.

    The label comes from the Article 4 MRU publication (the same lookup the
    legacy ``mrus_transform`` used). When the id has no known label it is
    returned unchanged, so an unmapped id is still visible and copyable.
    """
    if value in (None, ''):
        return value

    text = to_text(value)
    labels = getattr(GES_LABELS, 'mrus', {}) or {}
    label = labels.get(text)

    if not label:
        return text

    return u'{} ({})'.format(label, text)


def format_date(value):
    """Format a date/datetime cell as a readable, day-precision date.

    The database columns behind the reported/determination dates are full
    ``datetime`` values, so the raw wire value looks like
    ``2018-07-06T11:02:18``. The table only ever shows the day.
    """
    if isinstance(value, (datetime, date)):
        return value.strftime('%Y %b %d')

    return to_text(value)


def format_month(value):
    """Format a ``YYYYMM`` cell as a readable, month-precision date.

    Article 9 determination dates are reported as a six digit year/month
    string (e.g. ``202401``); the table shows ``2024 Jan``, consistent with
    :func:`format_date`, which only ever shows the day.
    """
    if isinstance(value, (datetime, date)):
        return value.strftime('%Y %b')

    if value in (None, ''):
        return value

    text = to_text(value)
    digits = re.sub(r'\D', '', text)

    if len(digits) >= 6:
        year, month = digits[:4], int(digits[4:6])

        if 1 <= month <= 12:
            return u'{} {}'.format(year, date(2000, month, 1).strftime('%b'))

    return text


def format_reported_date(value):
    """Mirror of ``BaseUtil.format_reported_date``."""
    if isinstance(value, (datetime, date)):
        return value.strftime('%Y %b %d')

    if not value:
        return 'Not available'

    return to_text(value)
