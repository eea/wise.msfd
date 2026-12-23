# pylint: skip-file
"""Provider for Article 14 (Exceptions), 2018 reporting year.

The source is the base ``ART14_Exceptions`` table joined to
``ReportedInformation``. This avoids the broken legacy 2018 view, which
references 2024 tables. All facets, result columns and summary aggregations
are shared with the 2024 combined explorer; only the source and cycle differ.
"""
from __future__ import absolute_import

from wise.msfd.explorer.providers.article14_2024 import (
    Article14Cycle2024Provider,
)
from wise.msfd.explorer.providers.article1314_base_2018 import (
    C_2018_REPORTING_EXERCISE,
    Article1314Cycle2018Mixin,
    art14_exceptions,
    columns_for_2018,
    reported_mapper,
)


class Article14Cycle2018Provider(
    Article1314Cycle2018Mixin, Article14Cycle2024Provider
):
    """Exceptions reported under Article 14 for the 2018 reporting year."""

    cycle = '2018'
    cycle_label = C_2018_REPORTING_EXERCISE
    cycle_display = C_2018_REPORTING_EXERCISE
    session_name = '2018'

    exception = art14_exceptions

    columns = columns_for_2018(Article14Cycle2024Provider.columns)

    def __init__(self, *args, **kwargs):
        self.mapper = reported_mapper(self.exception, self.reported)

        super(Article14Cycle2018Provider, self).__init__(*args, **kwargs)
