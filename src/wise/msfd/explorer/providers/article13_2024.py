# pylint: skip-file
"""Provider for Article 13 (Programmes of Measures), 2024-2030 exercise.

The data source is the ``data.ART13_Measure_OLD`` table the legacy
``search`` form reads: one row per reported measure, with the measure code,
its category, the update type, the implementation status and the full
policy/financing/MRU description columns. The table carries the
``RegionSubregion`` and ``MarineReportingUnit`` directly, so no join is
needed to filter or display them.

The explorer shares one combined page with Article 14 (exceptions); this
provider only knows about measures. The shared facets (country, region,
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
)
from wise.msfd.explorer.providers.article1314_summary import (
    measure_charts,
    summary_cards,
)
from wise.msfd.explorer.providers.groups import (
    ASSESSMENT,
    PROGRAMMES_OF_MEASURES,
)
from wise.msfd.explorer.providers.shared import SHARED_FACETS
from wise.msfd.explorer.providers.status_labels import (
    MEASURE_IMPLEMENTATION_STATUS,
    measure_status_label,
)

C_2024_REPORTING_EXERCISE = '2024 reporting exercise'


class Article13Cycle2024Provider(BaseProvider):
    """Measures reported under Article 13 for the 2024-2030 exercise."""

    article = '13'
    article_slug = 'programmes-of-measures-progress-of-pom'
    cycle = '2024'
    cycle_label = C_2024_REPORTING_EXERCISE
    cycle_display = C_2024_REPORTING_EXERCISE
    record_title = 'Article 13 (Programmes of Measures)'
    session_name = '2024'

    mapper = sql2024.t_ART13_Measure_OLD

    order_by = ('CountryCode', 'MeasureCode')

    #: free text / already human readable fields whose value must be shown as
    #: reported instead of run through the glossary label lookup.
    blacklist_labels = (
        'MeasureName',
        'MeasureDescription',
        'MarineReportingUnit',
        'PolicyNational',
        'RegionalCooperation_countries',
        'ResponsibleOrganisation',
        'ReasonDescription',
        'ProgressDescription',
        'References',
        'Comment',
    )

    columns = (
        Column('CountryCode', 'Country', 'CountryCode'),
        Column('MeasureCode', 'Measure code', 'MeasureCode', min_width=150),
        Column('MeasureName', 'Measure name', 'MeasureName',
               expandable=True, min_width=240),
        Column('MeasureCategory', 'Measure category', 'MeasureCategory',
               min_width=160),
        Column('UpdateType', 'Update type', 'UpdateType', min_width=140),
        Column('ImplementationStatus', 'Implementation status',
               'ImplementationStatus', min_width=170,
               labels=MEASURE_IMPLEMENTATION_STATUS),
        Column('GEScomponent', 'Descriptor (GES component)', 'GEScomponent',
               format='multi', separator=';', min_width=160),
        Column('RelevantKTMs', 'KTM / typology', 'RelevantKTMs',
               format='multi', separator=';', min_width=160),
        Column('MarineReportingUnit', 'Marine reporting unit',
               'MarineReportingUnit', min_width=180),
        Column('RegionSubregion', 'Region / Subregion', 'RegionSubregion',
               min_width=160),
        Column('MeasureDescription', 'Measure description',
               'MeasureDescription', expandable=True, min_width=280),
        Column('PoliciesConventions', 'Policies / Conventions',
               'PoliciesConventions', format='multi', separator=';',
               min_width=180),
        Column('PolicyNational', 'National policy', 'PolicyNational',
               min_width=160),
        Column('MeasurePurpose', 'Measure purpose', 'MeasurePurpose',
               min_width=160),
        Column('Pressures', 'Pressures', 'Pressures', format='multi',
               separator=';', min_width=160),
        Column('RelevantTargets', 'Relevant targets', 'RelevantTargets',
               format='multi', separator=';', min_width=160),
        Column('RelatedIndicator', 'Related indicator', 'RelatedIndicator',
               format='multi', separator=';', min_width=160),
        Column('Feature', 'Feature(s)', 'Feature', format='multi',
               separator=';', min_width=160),
        Column('Element', 'Element', 'Element', min_width=140),
        Column('SpatialScope', 'Spatial scope', 'SpatialScope',
               format='multi', separator=';', min_width=150),
        Column('TemporalScope', 'Temporal scope', 'TemporalScope',
               min_width=150),
        Column('ImplementationDelay', 'Implementation delay',
               'ImplementationDelay'),
        Column('ImplementationReason', 'Implementation reason',
               'ImplementationReason', min_width=180),
        Column('ReasonDescription', 'Reason description',
               'ReasonDescription', expandable=True, min_width=240),
        Column('ProgressDescription', 'Progress description',
               'ProgressDescription', expandable=True, min_width=240),
        Column('ResponsibleCompetentAuthority',
               'Responsible competent authority',
               'ResponsibleCompetentAuthority',
               format='multi', separator=';', min_width=220),
        Column('ResponsibleOrganisation', 'Responsible organisation',
               'ResponsibleOrganisation', min_width=200),
        Column('CoordinationLevel', 'Coordination level', 'CoordinationLevel',
               min_width=160),
        Column('RegionalCooperation_countries',
               'Regional cooperation countries',
               'RegionalCooperation_countries', min_width=220),
        Column('CEA', 'CEA', 'CEA'),
        Column('CEAreference', 'CEA reference', 'CEAreference',
               min_width=160),
        Column('CBA', 'CBA', 'CBA'),
        Column('CBAreference', 'CBA reference', 'CBAreference',
               min_width=160),
        Column('Financing', 'Financing', 'Financing', min_width=140),
        Column('References', 'References', 'References', expandable=True,
               min_width=200),
        Column('ReportingDate', 'Reported date', 'ReportingDate',
               format='date'),
        Column('Comment', 'Comment', 'Comment', expandable=True,
               min_width=200),
        Column(
            'ReportingPeriod',
            'Reporting period',
            static=C_2024_REPORTING_EXERCISE,
            min_width=160,
        ),
    )

    # Facets are declared in group order: the Filters panel renders one band
    # per group (see ``providers/groups.py``). The country, region, descriptor
    # and marine reporting unit facets come from ``shared.py`` (Article 14
    # declares the same ones); the rest are measures only.
    facets = SHARED_FACETS + (
        MultiValueFacet(
            'ktm_typology',
            'KTM / typology',
            'RelevantKTMs',
            separator=';',
            group=ASSESSMENT,
        ),
        Facet(
            'measure_category',
            'Measure category',
            'MeasureCategory',
            group=PROGRAMMES_OF_MEASURES,
        ),
        Facet(
            'implementation_status',
            'Implementation status',
            'ImplementationStatus',
            labeler=measure_status_label,
            group=PROGRAMMES_OF_MEASURES,
        ),
        Facet(
            'update_type',
            'Update type',
            'UpdateType',
            group=PROGRAMMES_OF_MEASURES,
        ),
        # the cell packs several policy codes joined by ``;``
        MultiValueFacet(
            'source_policy',
            'Source policy',
            'PoliciesConventions',
            separator=';',
            group=PROGRAMMES_OF_MEASURES,
        ),
    )

    def _build_summary(self, session):
        """Filter-aware cards and measure charts for Summary & insights."""
        return {
            'cards': summary_cards([self], session),
            'charts': measure_charts(self, session),
        }
