# pylint: skip-file
"""Shared Summary & insights aggregations for Articles 13 and 14.

The combined explorer has one summary panel even though measures and exceptions
are served by different providers.  This module keeps the card and chart
construction in one place; the combined provider uses it to union card values
across the active providers without losing the record-specific charts.
"""
from __future__ import absolute_import

from wise.msfd.explorer.providers.status_labels import (
    exception_type_label,
    measure_status_label,
)
from wise.msfd.explorer.providers.summary import (
    bar_chart,
    card,
    explode_counts,
    group_counts,
    label_points,
)
from wise.msfd.explorer.serializers import glossary_label, to_text

#: The three cards are deliberately the same for both record types.  The
#: combined provider unions their raw values before counting them.
CARD_DEFINITIONS = (
    ('mru_count', 'Marine Reporting Units', 'MarineReportingUnit', 'tint'),
    ('member_states', 'Member States', 'CountryCode', 'flag'),
    ('regions', 'Regions / Subregions', 'RegionSubregion', 'boxes'),
)


def _has_text(value):
    """Whether a database value is a non-blank display value."""
    text = to_text(value)

    return bool(text and text.strip())


def distinct_values(session, provider, column_name):
    """Return normalized, non-blank distinct values for one provider.

    Values are converted to text before being put in the set.  Consequently
    the same code with surrounding whitespace in the two tables is unioned as
    one value, and blank strings do not inflate a card.
    """
    column = provider.mapper.c[column_name]
    rows = (
        session.query(column)
        .select_from(provider.mapper)
        .filter(*provider.data_conditions())
        .distinct()
        .all()
    )

    return {
        to_text(row[0]) for row in rows if _has_text(row[0])
    }


def summary_cards(providers, session):
    """Build the three cards, unioning values across ``providers``.

    Each provider applies its own facet conditions.  Thus shared filters apply
    to both sides, while an Article 13-only filter does not accidentally
    filter Article 14 (and vice versa).
    """
    cards = []

    for key, label, column_name, icon in CARD_DEFINITIONS:
        values = set()

        for provider in providers:
            values.update(distinct_values(session, provider, column_name))

        cards.append(card(
            key,
            label,
            len(values),
            caption='Distinct values matching your selection',
            icon=icon,
        ))

    return cards


def _grouped_points(session, provider, column_name, labeler=glossary_label):
    """Grouped chart points, excluding null and blank categories."""
    rows = group_counts(
        session,
        provider.mapper,
        provider.data_conditions(),
        provider.mapper.c[column_name],
    )
    rows = [row for row in rows if _has_text(row[0])]

    return label_points(rows, labeler)


def measure_charts(provider, session):
    """The four charts exposed by Article 13."""
    mapper = provider.mapper
    conditions = provider.data_conditions()
    policy_counts = explode_counts(
        session,
        mapper,
        conditions,
        mapper.c['PoliciesConventions'],
        separator=';',
    )
    # Keep the chart readable: label_points already orders by descending
    # count (with a stable label tiebreaker), so the first five are the top
    # source policies for the current filters.
    policy_points = label_points(
        policy_counts.items(), glossary_label,
    )[:5]

    return [
        bar_chart(
            'measure_category',
            'Measures by category',
            _grouped_points(session, provider, 'MeasureCategory'),
            orientation='h',
            x_label='Number of measures',
        ),
        bar_chart(
            'implementation_status',
            'Implementation status',
            _grouped_points(
                session, provider, 'ImplementationStatus',
                measure_status_label,
            ),
            orientation='h',
            x_label='Number of measures',
        ),
        bar_chart(
            'update_type',
            'Update type',
            _grouped_points(session, provider, 'UpdateType'),
            orientation='h',
            x_label='Number of measures',
        ),
        bar_chart(
            'source_policy',
            'Source policy',
            policy_points,
            orientation='h',
            x_label='Number of measures',
            hint='A measure with several policies counts once under each '
                 'policy.',
        ),
    ]


def exception_charts(provider, session):
    """The Article 14 exceptions-by-type chart."""
    return [
        bar_chart(
            'exception_type',
            'Exceptions by type',
            _grouped_points(
                session, provider, 'ExceptionType', exception_type_label,
            ),
            orientation='h',
            x_label='Number of exceptions',
        ),
    ]


def build_combined_summary(providers, session):
    """Build one payload for the active Article 13/14 providers.

    A single active provider already has the correct card scope.  With both
    active, replace their separate cards with a union and concatenate the
    record-specific charts in provider order.
    """
    summaries = [provider._build_summary(session) for provider in providers]

    if len(summaries) == 1:
        return summaries[0]

    return {
        'cards': summary_cards(providers, session),
        'charts': [
            chart
            for summary in summaries
            for chart in summary.get('charts', [])
        ],
    }
