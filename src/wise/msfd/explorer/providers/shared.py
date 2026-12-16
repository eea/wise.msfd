# pylint: skip-file
"""Facets shared by the combined Article 13 / 14 explorer.

Articles 13 (Programmes of Measures) and 14 (Exceptions) are served on one
combined page: a single Filters panel drives both result lists, so the
facets that exist on **both** tables are declared once here and imported by
both providers. Declaring them per provider would let the two copies drift
(their names, labels and groups all have to match for the frontend to merge
the payloads into one panel).

The shared columns are ``CountryCode``, ``RegionSubregion``, ``GEScomponent``
and ``MarineReportingUnit``; they carry the same meaning in both tables, so
one selection filters both sections at once. ``RelevantKTMs`` is measures
only, which is why the KTM facet stays in the Article 13 provider.
"""
from __future__ import absolute_import

from wise.msfd.explorer.providers.base import Facet, MultiValueFacet, TextFacet
from wise.msfd.explorer.providers.groups import ASSESSMENT, LOCATION
from wise.msfd.explorer.serializers import country_label, glossary_label

#: facets both the measures and the exceptions tables expose, in panel order.
SHARED_FACETS = (
    Facet(
        'member_states',
        'Country',
        'CountryCode',
        labeler=country_label,
        group=LOCATION,
    ),
    Facet(
        'region_subregions',
        'Region and Subregion',
        'RegionSubregion',
        labeler=glossary_label,
        group=LOCATION,
    ),
    # ``GEScomponent`` may pack several codes into one cell joined by ``;``,
    # hence the multi-value facet (it also matches single values).
    MultiValueFacet(
        'descriptor',
        'Descriptor',
        'GEScomponent',
        separator=';',
        group=ASSESSMENT,
    ),
    # The mockup renders the marine reporting unit filter as a single
    # free-text search field ("Search...").
    TextFacet(
        'mru',
        'Marine reporting unit',
        'MarineReportingUnit',
        placeholder='Search by marine reporting unit...',
        group=ASSESSMENT,
    ),
)
