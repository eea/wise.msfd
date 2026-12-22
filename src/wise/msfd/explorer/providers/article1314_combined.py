# pylint: skip-file
"""Combined Article 13/14 summary provider.

The regular Article 13 and Article 14 endpoints remain useful on their own.
The combined explorer uses the synthetic ``13/14`` article only for its summary
request.  ``record_types`` contains the active article ids (``13`` and/or
``14``), allowing the same endpoint to produce the exact card union and chart
set for the current Record type toggles.
"""
from __future__ import absolute_import

from wise.msfd.explorer.providers.article13_2024 import (
    Article13Cycle2024Provider,
)
from wise.msfd.explorer.providers.article14_2024 import (
    Article14Cycle2024Provider,
)
from wise.msfd.explorer.providers.article1314_summary import (
    build_combined_summary,
)
from wise.msfd.explorer.providers.base import BaseProvider


class Article1314SummaryProvider(BaseProvider):
    """Build the combined summary for the active record types."""

    article = '13/14'
    article_slug = None
    cycle = '2024'
    cycle_label = '2024 reporting exercise'
    cycle_display = '2024 reporting exercise'
    record_title = 'Articles 13 & 14 (Programmes of Measures & Exceptions)'
    session_name = '2024'
    summary_only = True

    provider_classes = (
        Article13Cycle2024Provider,
        Article14Cycle2024Provider,
    )

    def _build_summary(self, session):
        requested = set(self.selected('record_types'))
        providers = [
            provider_class(selections=self.selections)
            for provider_class in self.provider_classes
            if not requested or provider_class.article in requested
        ]

        # An absent or wholly invalid record_types parameter is safest as the
        # full combined summary.  The frontend always sends a valid non-empty
        # list, and the last visible record type cannot be switched off.
        if not providers:
            providers = [
                provider_class(selections=self.selections)
                for provider_class in self.provider_classes
            ]

        return build_combined_summary(providers, session)
