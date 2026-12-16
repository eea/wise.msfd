# pylint: skip-file
"""Display labels for the two reported "state" values of the 2024 exercise.

The 2024 tables store the state of a record as a long, self describing phrase
(``Implementation not started``, ``Art. 14(1)(e)``). Those phrases are what the
reporting form offers, but they are a poor fit where space is tight: the record
cards of the combined Article 13/14 explorer show the value as a badge next to
the record title, and the Filters panel lists it as a facet option.

This module holds the reported value -> short label maps, so the providers
declare them once and both the result cells (``Column(labels=...)``) and the
facet options (``Facet(labeler=...)``) show the same text. The reported value
always stays available as the raw value (and as the cell tooltip), so nothing
is lost: only the display text is shortened.

The exception types follow the official short names used in the MSFD summary
reports (see ``compliance/nationalsummary/pt/overview-exceptions-table.pt``).
"""
from __future__ import absolute_import


def normalize_label(value):
    """Normalize a reported label before it is looked up.

    Trailing whitespace and repeated spaces are common in reported values and
    must not defeat the lookup (the same normalization runs on the map keys, so
    the two always agree).
    """
    if value is None:
        return None

    return u' '.join(u'{}'.format(value).split())


def relabel(mapping, value):
    """Translate a reported value to its short label.

    Returns ``None`` when the map has no entry, so the callers can fall back
    to whatever they already had (the value itself, or the glossary label) and
    an unreported or newly introduced value is shown as filed instead of
    disappearing.
    """
    key = normalize_label(value)

    if key is None:
        return None

    return mapping.get(key)


#: Article 13 implementation status, as reported in the 2024 exercise.
MEASURE_IMPLEMENTATION_STATUS = {
    'Measure implemented': 'Implemented',
    'Implementation started': 'Started',
    'Measure ongoing': 'Ongoing',
    'Implementation not started': 'Not started',
    'Measure withdrawn': 'Withdrawn',
}

#: Article 14 exception type, as reported in the 2024 exercise.
EXCEPTION_TYPE = {
    'Art. 14(1)(a)': 'MS not responsible',
    'Art. 14(1)(b)': 'Natural causes',
    'Art. 14(1)(c)': 'Force majeure',
    'Art. 14(1)(d)': 'Overriding public interest',
    'Art. 14(1)(e)': 'Natural conditions',
    'Art. 14(4)': 'Disproportionate costs',
}


def measure_status_label(value):
    """``Facet.labeler`` for the Article 13 implementation status facet."""
    return relabel(MEASURE_IMPLEMENTATION_STATUS, value) or value


def exception_type_label(value):
    """``Facet.labeler`` for the Article 14 exception type facet."""
    return relabel(EXCEPTION_TYPE, value) or value
