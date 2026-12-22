# pylint: skip-file
"""Combined Article 13/14 summary provider for the 2018 reporting year."""
from __future__ import absolute_import

from wise.msfd.explorer.providers.article13_2018 import (
    Article13Cycle2018Provider,
)
from wise.msfd.explorer.providers.article14_2018 import (
    Article14Cycle2018Provider,
)
from wise.msfd.explorer.providers.article1314_base_2018 import (
    C_2018_REPORTING_EXERCISE,
)
from wise.msfd.explorer.providers.article1314_combined import (
    Article1314SummaryProvider,
)


class Article1314SummaryProvider2018(Article1314SummaryProvider):
    """Build the combined 2018 summary for the active record types."""

    cycle = '2018'
    cycle_label = C_2018_REPORTING_EXERCISE
    cycle_display = C_2018_REPORTING_EXERCISE
    session_name = '2018'

    provider_classes = (
        Article13Cycle2018Provider,
        Article14Cycle2018Provider,
    )
