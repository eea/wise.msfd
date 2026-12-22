# pylint: skip-file
"""Shared source tables and behaviour for the 2018 Article 13/14 cycle.

The legacy ``V_ART13_Measures_2022`` and ``V_ART14_Exceptions_2022`` views
are not usable against the live 2018 database: their definitions reference
2024 tables. The explorer therefore reads ``ART13_Measures`` and
``ART14_Exceptions`` directly and joins ``ReportedInformation`` for the
country and reported date.
"""
from __future__ import absolute_import

from sqlalchemy import Column, Integer, MetaData, Table, Unicode, func, select

from wise.msfd import sql2018
from wise.msfd.explorer.providers.base import Column as ExplorerColumn

C_2018_REPORTING_EXERCISE = '2018 reporting exercise'

# Injectable source tables. Keeping these definitions local avoids changing
# the generated sql2018 models; tests can replace them with SQLite tables.
metadata = MetaData()

art13_measures = Table(
    'ART13_Measures', metadata,
    Column('Id', Integer, primary_key=True),
    Column('MeasureCode', Unicode),
    Column('MeasureOldCode', Unicode),
    Column('MeasureName', Unicode),
    Column('MeasureDescription', Unicode),
    Column('UpdateType', Unicode),
    Column('MeasureCategory', Unicode),
    Column('PoliciesConventions', Unicode),
    Column('PolicyNational', Unicode),
    Column('ResponsibleCompetentAuthority', Unicode),
    Column('ResponsibleOrganisation', Unicode),
    Column('CoordinationLevel', Unicode),
    Column('RegionalCooperation_countries', Unicode),
    Column('CEA', Unicode),
    Column('CEAreference', Unicode),
    Column('CBA', Unicode),
    Column('CBAreference', Unicode),
    Column('Financing', Unicode),
    Column('RegionSubregion', Unicode),
    Column('SpatialScope', Unicode),
    Column('MarineReportingUnit', Unicode),
    Column('MeasurePurpose', Unicode),
    Column('Pressures', Unicode),
    Column('RelevantKTMs', Unicode),
    Column('RelevantTargets', Unicode),
    Column('RelatedIndicator', Unicode),
    Column('GEScomponent', Unicode),
    Column('Feature', Unicode),
    Column('Element', Unicode),
    Column('ImplementationStatus', Unicode),
    Column('TemporalScope', Unicode),
    Column('ImplementationDelay', Unicode),
    Column('ImplementationReason', Unicode),
    Column('ReasonDescription', Unicode),
    Column('ProgressDescription', Unicode),
    Column('References', Unicode),
    Column('IdReportedInformation', Integer, nullable=False),
)

art14_exceptions = Table(
    'ART14_Exceptions', metadata,
    Column('Id', Integer, primary_key=True),
    Column('Exception_code', Unicode),
    Column('ExceptionOldCode', Unicode),
    Column('Exception_name', Unicode),
    Column('ExceptionType', Unicode),
    Column('ExceptionReason', Unicode),
    Column('GESachieved', Unicode),
    Column('RelevantPressures', Unicode),
    Column('RelevantTarget', Unicode),
    Column('GEScomponent', Unicode),
    Column('RelevantFeatures', Unicode),
    Column('RegionSubregion', Unicode),
    Column('Spatial_scope_geographic_zones', Unicode),
    Column('MarineReportingUnit', Unicode),
    Column('JustificationDescription', Unicode),
    Column('MeasuresAdHoc', Unicode),
    Column('Mitigation', Unicode),
    Column('FurtherInformation', Unicode),
    Column('IdReportedInformation', Integer, nullable=False),
)


def reported_mapper(record, reported):
    """Join one record table to its reported file, with plain column names."""
    return select(
        record,
        reported.c.Id.label('ImportId'),
        reported.c.CountryCode.label('CountryCode'),
        reported.c.ReportingDate.label('ReportingDate'),
    ).select_from(
        record.join(
            reported,
            record.c.IdReportedInformation == reported.c.Id,
        )
    ).subquery()


def columns_for_2018(columns):
    """Reuse the combined explorer columns, excluding 2024-only fields.

    The 2018 base tables have no ``Comment`` column. The static reporting
    period must also be cycle-specific rather than inheriting the 2024 label.
    """
    return tuple(
        ExplorerColumn(
            column.key,
            column.label,
            static=C_2018_REPORTING_EXERCISE,
            min_width=column.min_width,
        ) if column.key == 'ReportingPeriod' else column
        for column in columns
        if column.key != 'Comment'
    )


class Article1314Cycle2018Mixin(object):
    """Latest-report cut shared by the 2018 Article 13 and 14 providers."""

    reported = sql2018.ReportedInformation.__table__

    def base_conditions(self):
        """Keep only the latest reported file of each ``(country, schema)``.

        This mirrors ``db.latest_import_ids_2018`` and the other 2018
        explorer providers.
        """
        inner = self.reported.alias('ri_latest')
        latest = (
            select(func.max(inner.c.Id))
            .group_by(inner.c.CountryCode, inner.c.Schema)
        )

        return [self.mapper.c['ImportId'].in_(latest)]
