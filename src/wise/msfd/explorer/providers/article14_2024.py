# pylint: skip-file
"""Provider for Article 14 (Exceptions), 2024-2030 exercise.

The data source is the ``data.ART14_Exceptions_OLD`` table the legacy
``search`` form reads: one row per reported exception, with the exception
code, its type and reason, the achieved GES, the ad-hoc measures and the
mitigation. The table carries the ``RegionSubregion`` and
``MarineReportingUnit`` directly, so no join is needed to filter or display
them.

The explorer shares one combined page with Article 13 (measures); this
provider only knows about exceptions. The shared facets (country, region,
descriptor, KTM, marine reporting unit) exist on both tables and receive the
same selections from the frontend.
"""
from __future__ import absolute_import

from wise.msfd import sql2024
from wise.msfd.explorer.providers.base import (
    BaseProvider,
    Column,
    Facet,
    MultiValueFacet,
    TextFacet,
)
from wise.msfd.explorer.providers.groups import (
    ASSESSMENT,
    EXCEPTIONS,
    LOCATION,
)
from wise.msfd.explorer.serializers import country_label, glossary_label


class Article14Cycle2024Provider(BaseProvider):
    """Exceptions reported under Article 14 for the 2024-2030 exercise."""

    article = '14'
    article_slug = 'exceptions'
    cycle = '2024'
    cycle_label = '2024 reporting exercise'
    cycle_display = '2024 reporting exercise'
    record_title = 'Article 14 (Exceptions)'
    session_name = '2024'

    mapper = sql2024.t_ART14_Exceptions_OLD

    order_by = ('CountryCode', 'Exception_code')

    #: free text / already human readable fields whose value must be shown as
    #: reported instead of run through the glossary label lookup.
    blacklist_labels = (
        'Exception_name',
        'ExceptionReason',
        'MarineReportingUnit',
        'JustificationDescription',
        'MeasuresAdHoc',
        'Mitigation',
        'FurtherInformation',
        'Comment',
    )

    columns = (
        Column('CountryCode', 'Country', 'CountryCode'),
        Column('Exception_code', 'Exception code', 'Exception_code',
               min_width=150),
        Column('Exception_name', 'Exception name', 'Exception_name',
               expandable=True, min_width=240),
        Column('ExceptionType', 'Exception type', 'ExceptionType',
               min_width=170),
        Column('GESachieved', 'GES achieved', 'GESachieved', min_width=160),
        Column('ExceptionReason', 'Exception reason', 'ExceptionReason',
               expandable=True, min_width=240),
        Column('GEScomponent', 'Descriptor (GES component)', 'GEScomponent',
               format='multi', separator=';', min_width=160),
        Column('MarineReportingUnit', 'Marine reporting unit',
               'MarineReportingUnit', min_width=180),
        Column('RegionSubregion', 'Region / Subregion', 'RegionSubregion',
               min_width=160),
        Column('Spatial_scope_geographic_zones', 'Spatial scope',
               'Spatial_scope_geographic_zones', min_width=180),
        Column('RelevantPressures', 'Relevant pressures',
               'RelevantPressures', format='multi', separator=';',
               min_width=160),
        Column('RelevantTarget', 'Relevant target', 'RelevantTarget',
               format='multi', separator=';', min_width=160),
        Column('RelevantFeatures', 'Feature(s)', 'RelevantFeatures',
               format='multi', separator=';', min_width=160),
        Column('JustificationDescription', 'Justification description',
               'JustificationDescription', expandable=True, min_width=280),
        Column('MeasuresAdHoc', 'Ad-hoc measures', 'MeasuresAdHoc',
               expandable=True, min_width=220),
        Column('Mitigation', 'Mitigation', 'Mitigation', expandable=True,
               min_width=220),
        Column('FurtherInformation', 'Further information',
               'FurtherInformation', expandable=True, min_width=220),
        Column('ReportingDate', 'Reported date', 'ReportingDate',
               format='date'),
        Column('Comment', 'Comment', 'Comment', expandable=True,
               min_width=200),
        Column(
            'ReportingPeriod',
            'Reporting period',
            static='2024 reporting exercise',
            min_width=160,
        ),
    )

    # Facets are declared in group order: the Filters panel renders one band
    # per group (see ``providers/groups.py``). The descriptor, KTM and marine
    # reporting unit facets are shared with the Article 13 provider and
    # receive the same selections.
    facets = (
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
        # ``GEScomponent`` may pack several codes into one cell joined by
        # ``;``, hence the multi-value facet (it also matches single values).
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
        Facet(
            'exception_type',
            'Exception type',
            'ExceptionType',
            group=EXCEPTIONS,
        ),
    )