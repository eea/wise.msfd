# pylint: skip-file
"""Article 13/14 explorer harness.

Exercises the two 2024 providers (Programmes of Measures and Exceptions)
end to end against an in-memory SQLite database seeded with representative
rows, so the risky logic (the shared facet selections, the multi valued
descriptor facet, the marine reporting unit text search and the result
grain) is covered without a database server.

Run it inside the backend container, where the package (and its label data)
imports:

    docker exec -i marine-backend-p6 /app/bin/python \
        -m wise.msfd.explorer.tests.harness_article13_14
"""
from __future__ import absolute_import

from datetime import datetime

from sqlalchemy import (Column, DateTime, Integer, MetaData, Table, Unicode,
                        create_engine)
from sqlalchemy.orm import sessionmaker

from wise.msfd.explorer.providers.article13_2024 import (
    Article13Cycle2024Provider)
from wise.msfd.explorer.providers.article14_2024 import (
    Article14Cycle2024Provider)
from wise.msfd.explorer.providers.article1314_combined import (
    Article1314SummaryProvider)
from wise.msfd.explorer.providers.registry import (
    available_providers, get_provider_class)

# ---------------------------------------------------------------------------
# schema + fixtures
# ---------------------------------------------------------------------------
metadata = MetaData()

art13_measure = Table(
    'ART13_Measure_OLD', metadata,
    Column('row_id', Integer, primary_key=True),
    Column('CountryCode', Unicode(2)),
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
    Column('ImplementationDelay', Integer),
    Column('ImplementationReason', Unicode),
    Column('ReasonDescription', Unicode),
    Column('ProgressDescription', Unicode),
    Column('References', Unicode),
    Column('SnapshotId', Integer),
    Column('ReportingDate', DateTime),
    Column('Comment', Unicode),
)

art14_exceptions = Table(
    'ART14_Exceptions_OLD', metadata,
    Column('row_id', Integer, primary_key=True),
    Column('CountryCode', Unicode(2)),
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
    Column('SnapshotId', Integer),
    Column('ReportingDate', DateTime),
    Column('Comment', Unicode),
)

engine = create_engine('sqlite://')
metadata.create_all(engine)
session = sessionmaker(bind=engine)()


def seed():
    session.execute(art13_measure.insert(), [
        # packed descriptor cell, with a stray space after the delimiter
        {'row_id': 1, 'CountryCode': 'ES', 'MeasureCode': 'ES-D10-M007',
         'MeasureName': 'Reduce single-use plastics',
         'UpdateType': 'New measure', 'MeasureCategory': 'Category 2',
         'PoliciesConventions': 'PCP', 'RegionSubregion': 'BAL',
         'MarineReportingUnit': 'BAL-ES-SE-1', 'GEScomponent': 'D10; D5',
         'RelevantKTMs': 'KTM1', 'ImplementationStatus': 'Implemented',
         'ReportingDate': datetime(2024, 5, 1)},
        {'row_id': 2, 'CountryCode': 'ES', 'MeasureCode': 'ES-D6-M014',
         'MeasureName': 'Protect vulnerable seabed habitats',
         'UpdateType': 'Modified measure', 'MeasureCategory': 'Category 1',
         'PoliciesConventions': 'OSPC', 'RegionSubregion': 'MAC',
         'MarineReportingUnit': 'MAC-ES-1', 'GEScomponent': 'D6',
         'RelevantKTMs': 'KTM2; KTM3', 'ImplementationStatus': 'Ongoing',
         'ReportingDate': None},
        {'row_id': 3, 'CountryCode': 'FI', 'MeasureCode': 'FI-WFD20',
         'MeasureName': 'Nutrient reduction measures',
         'UpdateType': 'New measure', 'MeasureCategory': 'Category 1',
         'PoliciesConventions': 'WFD', 'RegionSubregion': 'BAL',
         'MarineReportingUnit': 'BAL-FI-1', 'GEScomponent': 'D5',
         'RelevantKTMs': 'KTM1', 'ImplementationStatus': 'Implemented',
         'ReportingDate': datetime(2024, 6, 2)},
    ])

    session.execute(art14_exceptions.insert(), [
        {'row_id': 1, 'CountryCode': 'ES', 'Exception_code': 'ES-E01-ABI',
         'Exception_name': 'Delayed recovery of benthic habitats',
         'ExceptionType': 'Art 14(1)', 'GESachieved': 'Not GES',
         'ExceptionReason': 'Storm damage', 'GEScomponent': 'D1; D6',
         'RegionSubregion': 'BAL', 'MarineReportingUnit': 'BAL-ES-1',
         'ReportingDate': datetime(2024, 5, 3)},
        {'row_id': 2, 'CountryCode': 'FI', 'Exception_code': 'FI-E02-ABI',
         'Exception_name': 'Storm-related habitat impacts',
         'ExceptionType': 'Art 14(1)', 'GESachieved': 'GES expected 2042',
         'ExceptionReason': None, 'GEScomponent': 'D6',
         'RegionSubregion': 'BAL', 'MarineReportingUnit': 'BAL-FI-2',
         'ReportingDate': None},
    ])
    session.commit()


class SqliteProviderMixin(object):
    """Point a provider at the seeded SQLite session."""

    def _get_session(self):
        return session


class P13(SqliteProviderMixin, Article13Cycle2024Provider):
    mapper = art13_measure


class P14(SqliteProviderMixin, Article14Cycle2024Provider):
    mapper = art14_exceptions


class PCombined(SqliteProviderMixin, Article1314SummaryProvider):
    provider_classes = (P13, P14)


# ---------------------------------------------------------------------------
# assertions
# ---------------------------------------------------------------------------
def options(provider, name):
    filters = {facet['name']: facet for facet in provider.build_filters()}
    return {option['value']: option for option in filters[name]['options']}


def codes(provider):
    data = provider.build_data()
    key = 'MeasureCode' if provider.article == '13' else 'Exception_code'
    return [row[key]['raw'] for row in data['rows']]


def test_registry_lists_both_providers():
    providers = available_providers()
    by_article = {
        p['article']: p for p in providers if p['article'] in ('13', '14')
    }
    assert set(by_article) == {'13', '14'}
    assert by_article['13']['articleSlug'] == (
        'programmes-of-measures-progress-of-pom')
    assert by_article['14']['articleSlug'] == 'exceptions'
    assert get_provider_class('13', '2024') is Article13Cycle2024Provider
    assert get_provider_class('14', '2024') is Article14Cycle2024Provider


def test_registry_includes_combined_summary_provider():
    assert get_provider_class('13/14', '2024') is Article1314SummaryProvider


def test_facets_travel_with_their_group():
    expected_groups = {
        'member_states': 'location',
        'region_subregions': 'location',
        'descriptor': 'assessment',
        'ktm_typology': 'assessment',
        'mru': 'assessment',
        'measure_category': 'programmes-of-measures',
        'implementation_status': 'programmes-of-measures',
        'update_type': 'programmes-of-measures',
        'source_policy': 'programmes-of-measures',
    }

    for facet in P13().build_filters():
        assert facet['group']['key'] == expected_groups[facet['name']], (
            facet['name'])

    expected_groups['exception_type'] = 'exceptions'

    for facet in P14().build_filters():
        assert facet['group']['key'] == expected_groups[facet['name']], (
            facet['name'])


def test_country_and_region_filters():
    assert codes(P13(selections={'member_states': ['ES']}, page=0,
                     page_size=10)) == ['ES-D10-M007', 'ES-D6-M014']
    assert codes(P13(selections={'region_subregions': ['BAL']}, page=0,
                     page_size=10)) == ['ES-D10-M007', 'FI-WFD20']
    assert codes(P14(selections={'member_states': ['FI']}, page=0,
                     page_size=10)) == ['FI-E02-ABI']


def test_descriptor_matches_whole_tokens():
    # row 1 packs 'D10; D5': a selection of either token matches the whole
    # cell, and D1 does not match D10.
    assert codes(P13(selections={'descriptor': ['D5']}, page=0,
                     page_size=10)) == ['ES-D10-M007', 'FI-WFD20']
    assert codes(P13(selections={'descriptor': ['D10']}, page=0,
                     page_size=10)) == ['ES-D10-M007']
    assert codes(P13(selections={'descriptor': ['D1']}, page=0,
                     page_size=10)) == []
    assert codes(P14(selections={'descriptor': ['D1']}, page=0,
                     page_size=10)) == ['ES-E01-ABI']


def test_mru_text_search():
    # case insensitive contains match on the MarineReportingUnit column
    assert codes(P13(selections={'mru': ['bal-es']}, page=0,
                     page_size=10)) == ['ES-D10-M007']
    assert codes(P14(selections={'mru': ['BAL-FI']}, page=0,
                     page_size=10)) == ['FI-E02-ABI']
    assert codes(P13(selections={'mru': ['nothing matches']}, page=0,
                     page_size=10)) == []


def test_measure_facets():
    assert codes(P13(selections={'measure_category': ['Category 2']},
                     page=0, page_size=10)) == ['ES-D10-M007']
    assert codes(P13(selections={'update_type': ['New measure']}, page=0,
                     page_size=10)) == ['ES-D10-M007', 'FI-WFD20']
    assert codes(P13(selections={'source_policy': ['OSPC']}, page=0,
                     page_size=10)) == ['ES-D6-M014']
    assert codes(P13(selections={'implementation_status': ['Ongoing']},
                     page=0, page_size=10)) == ['ES-D6-M014']


def test_exception_type_facet():
    facet = options(P14(), 'exception_type')
    assert set(facet) == {'Art 14(1)'}
    assert codes(P14(selections={'exception_type': ['Art 14(1)']}, page=0,
                     page_size=10)) == ['ES-E01-ABI', 'FI-E02-ABI']


def test_unknown_selection_is_ignored():
    # the frontend sends the shared selections to both providers; a facet
    # the other provider does not declare (ktm_typology on Article 14) must
    # not fail the request.
    assert codes(P14(selections={'ktm_typology': ['KTM1']}, page=0,
                     page_size=10)) == ['ES-E01-ABI', 'FI-E02-ABI']


def test_ordering_and_pagination():
    # default order: country, then code
    assert codes(P13(selections={}, page=0, page_size=10)) == [
        'ES-D10-M007', 'ES-D6-M014', 'FI-WFD20',
    ]
    data = P13(selections={}, page=1, page_size=2).build_data()
    assert [row['MeasureCode']['raw'] for row in data['rows']] == [
        'FI-WFD20']
    assert data['pagination'] == {
        'page': 1, 'pageSize': 2, 'pageCount': 2, 'total': 3,
        'truncated': False,
    }


def test_result_columns():
    data = P13(selections={}, page=0, page_size=10).build_data()
    keys = [column['key'] for column in data['columns']]
    assert 'SnapshotId' not in keys
    assert 'MeasureCode' in keys
    row = data['rows'][0]
    # static reporting period column
    assert row['ReportingPeriod']['raw'] == '2024 reporting exercise'
    # the reported date is formatted, not raw
    assert row['ReportingDate']['text'].startswith('2024')
    assert data['meta']['recordTitle'] == 'Article 13 (Programmes of Measures)'

    data = P14(selections={}, page=0, page_size=10).build_data()
    keys = [column['key'] for column in data['columns']]
    assert 'SnapshotId' not in keys
    assert 'Exception_code' in keys


def test_html_transform_cells_serialize_as_plain_items():
    # the legacy TRANSFORMS return ItemList rows whose string form is
    # `<em title="code">label</em>`; the serialized cells must carry plain
    # items instead of markup
    import re

    html = re.compile(r'<[a-zA-Z]')

    for provider in (P13, P14):
        data = provider(selections={}, page=0, page_size=10).build_data()

        for column in data['columns']:
            for row in data['rows']:
                text = row[column['key']].get('text') or ''

                assert not html.search(text), (
                    '{} {}: {}'.format(provider.article, column['key'],
                                       text))


def test_packed_columns_serialize_items():
    data = P13(selections={}, page=0, page_size=10).build_data()
    row = data['rows'][0]

    # row 1 packs 'D10; D5' in GEScomponent. The value goes through the
    # legacy glossary transform, so the items are the human labels while the
    # codes are kept in the cell text/tooltip.
    cell = row['GEScomponent']
    assert cell['items']
    assert all('<' not in item for item in cell['items'])
    assert 'D10' in cell['tooltip']
    assert 'D5' in cell['tooltip']

    # the source policy facet splits on the semicolon too
    policies = options(P13(), 'source_policy')
    assert 'PCP' in policies and 'WFD' in policies
    assert codes(P13(selections={'source_policy': ['WFD']}, page=0,
                     page_size=10)) == ['FI-WFD20']


def test_measure_and_exception_summaries():
    measures = P13(selections={}).build_summary()
    assert [item['key'] for item in measures['cards']] == [
        'mru_count', 'member_states', 'regions',
    ]
    assert [item['value'] for item in measures['cards']] == [3, 2, 2]
    assert all(item['valueOf'] is None for item in measures['cards'])
    assert [chart['key'] for chart in measures['charts']] == [
        'measure_category', 'implementation_status', 'update_type',
        'source_policy',
    ]
    policies = {
        point['label']: point['value']
        for point in measures['charts'][-1]['points']
    }
    assert policies == {'PCP': 1, 'OSPC': 1, 'WFD': 1}

    exceptions = P14(selections={}).build_summary()
    assert [item['value'] for item in exceptions['cards']] == [2, 2, 1]
    assert [chart['key'] for chart in exceptions['charts']] == [
        'exception_type',
    ]


def test_combined_summary_unions_cards_and_filters_charts_by_record_type():
    both = PCombined(selections={'record_types': ['13', '14']}).build_summary()
    assert [item['value'] for item in both['cards']] == [5, 2, 2]
    assert [chart['key'] for chart in both['charts']] == [
        'measure_category', 'implementation_status', 'update_type',
        'source_policy', 'exception_type',
    ]

    measures = PCombined(selections={'record_types': ['13']}).build_summary()
    assert [item['value'] for item in measures['cards']] == [3, 2, 2]
    assert len(measures['charts']) == 4

    exceptions = PCombined(selections={'record_types': ['14']}).build_summary()
    assert [item['value'] for item in exceptions['cards']] == [2, 2, 1]
    assert [chart['key'] for chart in exceptions['charts']] == [
        'exception_type',
    ]


def test_combined_summary_keeps_article_specific_filters_scoped():
    summary = PCombined(selections={
        'record_types': ['13', '14'],
        'measure_category': ['Category 2'],
    }).build_summary()

    # The measure chart is narrowed, while the exception chart still uses all
    # exceptions because measure_category is not an Article 14 facet.
    category = summary['charts'][0]
    assert sum(point['value'] for point in category['points']) == 1
    exception_type = summary['charts'][-1]
    assert sum(point['value'] for point in exception_type['points']) == 2


def test_summary_omits_blank_groups_and_counts_policy_tokens():
    # Use a transaction so this extra row cannot affect the other harness
    # assertions, which intentionally share the seeded session.
    session.execute(art13_measure.insert(), {
        'row_id': 99,
        'CountryCode': 'ES',
        'MeasureCode': 'TEMP-SUMMARY',
        'MeasureCategory': '',
        'UpdateType': '',
        'ImplementationStatus': '',
        'PoliciesConventions': (
            'PCP;WFD;PCP;POL1;POL2;POL3;POL4;POL5;POL6'
        ),
        'RegionSubregion': '',
        'MarineReportingUnit': '',
    })
    session.flush()

    try:
        summary = P13(selections={}).build_summary()
        for chart in summary['charts']:
            assert all(point['label'] for point in chart['points'])

        policy_points = summary['charts'][-1]['points']
        assert len(policy_points) == 5
        assert [point['value'] for point in policy_points] == sorted(
            (point['value'] for point in policy_points), reverse=True
        )
        policies = {
            point['label']: point['value'] for point in policy_points
        }
        # PCP occurs in the seeded first row and twice in the temporary row;
        # a repeated token in one cell still contributes only once.
        assert policies['PCP'] == 2
        assert policies['WFD'] == 2
    finally:
        session.rollback()


def test_all_rows_download():
    data = P13(selections={'member_states': ['ES']}, page=0, page_size=10,
               all_rows=True).build_data()
    assert data['pagination']['total'] == 2
    assert len(data['rows']) == 2


def test_status_labels_shorten_reported_values():
    from wise.msfd.explorer.providers.base import BaseProvider, Column
    from wise.msfd.explorer.providers.status_labels import (
        EXCEPTION_TYPE,
        MEASURE_IMPLEMENTATION_STATUS,
        exception_type_label,
        measure_status_label,
    )

    def cell(raw):
        return {'raw': raw, 'text': raw, 'tooltip': None, 'empty': False}

    status_column = Column(
        'ImplementationStatus', 'Implementation status',
        labels=MEASURE_IMPLEMENTATION_STATUS)
    type_column = Column(
        'ExceptionType', 'Exception type', labels=EXCEPTION_TYPE)

    # the long 2024 phrases are shortened, the reported value stays as tooltip
    out = BaseProvider.apply_column_labels(
        cell('Implementation not started'), status_column)
    assert out['text'] == 'Not started'
    assert out['tooltip'] == 'Implementation not started'
    assert out['raw'] == 'Implementation not started'

    assert BaseProvider.apply_column_labels(
        cell('Art. 14(1)(e)'), type_column)['text'] == 'Natural conditions'

    # trailing whitespace does not defeat the lookup
    assert BaseProvider.apply_column_labels(
        cell('Measure ongoing '), status_column)['text'] == 'Ongoing'

    # an unknown value is shown exactly as reported
    unmapped = cell('Something new')
    assert BaseProvider.apply_column_labels(
        unmapped, status_column) is unmapped

    # a column without a map is untouched
    plain = cell('Anything')
    assert BaseProvider.apply_column_labels(
        plain, Column('Other', 'Other')) is plain

    # the facet labelers use the same short text, so the filter option and
    # the card badge agree
    assert measure_status_label('Measure implemented') == 'Implemented'
    assert exception_type_label('Art. 14(1)(b)') == 'Natural causes'
    assert exception_type_label('Unmapped') == 'Unmapped'


def main():
    seed()
    tests = [value for name, value in sorted(globals().items())
             if name.startswith('test_') and callable(value)]
    failures = 0

    for test in tests:
        try:
            test()
            print('ok   - {}'.format(test.__name__))
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print('FAIL - {}: {}'.format(test.__name__, exc))

    print('\n{} passed, {} failed'.format(len(tests) - failures, failures))

    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
