# pylint: skip-file
"""
Registry of explorer data providers, keyed by article and reporting cycle.
"""
from __future__ import absolute_import

from wise.msfd.explorer.providers.article4_2012 import (
    Article4Cycle2012Provider)
from wise.msfd.explorer.providers.article4_2018 import (
    Article4Cycle2018Provider)
from wise.msfd.explorer.providers.article4_2024 import (
    Article4Cycle2024Provider)
from wise.msfd.explorer.providers.article7_2012 import (
    Article7Cycle2012Provider)
from wise.msfd.explorer.providers.article9_2012 import (
    Article9Cycle2012Provider)
from wise.msfd.explorer.providers.article9_2018 import (
    Article9Cycle2018Provider)
from wise.msfd.explorer.providers.article9_2024 import (
    Article9Cycle2024Provider)
from wise.msfd.explorer.providers.article13_2018 import (
    Article13Cycle2018Provider)
from wise.msfd.explorer.providers.article13_2024 import (
    Article13Cycle2024Provider)
from wise.msfd.explorer.providers.article14_2018 import (
    Article14Cycle2018Provider)
from wise.msfd.explorer.providers.article14_2024 import (
    Article14Cycle2024Provider)
from wise.msfd.explorer.providers.article1314_combined import (
    Article1314SummaryProvider)
from wise.msfd.explorer.providers.article1314_combined_2018 import (
    Article1314SummaryProvider2018)
from wise.msfd.explorer.providers.article19_2012 import (
    Article19Cycle2012Provider)
from wise.msfd.explorer.providers.article19_2018 import (
    Article19Cycle2018Provider)
from wise.msfd.explorer.providers.article19_2020 import (
    Article19Cycle2020Provider)
from wise.msfd.explorer.providers.article19_2024 import (
    Article19Cycle2024Provider)

PROVIDERS = (
    Article4Cycle2012Provider,
    Article4Cycle2018Provider,
    Article4Cycle2024Provider,
    Article7Cycle2012Provider,
    Article9Cycle2012Provider,
    Article9Cycle2018Provider,
    Article9Cycle2024Provider,
    Article13Cycle2024Provider,
    Article13Cycle2018Provider,
    Article14Cycle2024Provider,
    Article14Cycle2018Provider,
    Article19Cycle2012Provider,
    Article19Cycle2018Provider,
    Article19Cycle2020Provider,
    Article19Cycle2024Provider,
)

# block ``article_select`` slug -> article number
ARTICLE_ALIASES = {}

for _provider in PROVIDERS:
    if _provider.article_slug:
        ARTICLE_ALIASES[_provider.article_slug] = _provider.article

_BY_KEY = {
    (provider.article, provider.cycle): provider
    for provider in PROVIDERS
}
# Synthetic combined provider is summary-only and intentionally not listed in
# available_providers(): the two real articles remain the public provider
# catalogue.
_BY_KEY[(Article1314SummaryProvider.article,
         Article1314SummaryProvider.cycle)] = Article1314SummaryProvider
_BY_KEY[(Article1314SummaryProvider2018.article,
         Article1314SummaryProvider2018.cycle)] = (
    Article1314SummaryProvider2018
)


def normalize_article(article):
    if article is None:
        return None

    article = str(article)

    return ARTICLE_ALIASES.get(article, article)


def get_provider_class(article, cycle):
    if article is None or cycle is None:
        return None

    return _BY_KEY.get((normalize_article(article), str(cycle)))


def available_providers():
    """Introspection helper, useful for the frontend and for tests."""
    return [
        {
            'article': provider.article,
            'articleSlug': provider.article_slug,
            'cycle': provider.cycle,
            'cycleLabel': provider.cycle_label,
            'recordTitle': provider.record_title,
        }
        for provider in PROVIDERS
    ]
