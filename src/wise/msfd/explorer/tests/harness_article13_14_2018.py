# pylint: skip-file
"""Article 13/14 2018 explorer harness using an in-memory SQLite database.

Run inside the backend container:

    docker exec -i marine-backend-p6 /app/bin/python \
        -m wise.msfd.explorer.tests.harness_article13_14_2018
"""
from __future__ import absolute_import

from datetime import datetime

from sqlalchemy import (Column, Date, Integer, MetaData, Table, Unicode,
                        create_engine)
from sqlalchemy.orm import sessionmaker

from wise.msfd.explorer.providers.article13_2018 import (
    Article13Cycle2018Provider)
from wise.msfd.explorer.providers.article14_2018 import (
    Article14Cycle2018Provider)
from wise.msfd.explorer.providers.article1314_base_2018 import (
    art13_measures, art14_exceptions)
from wise.msfd.explorer.providers.article1314_combined_2018 import (
    Article1314SummaryProvider2018)
from wise.msfd.explorer.providers.registry import get_provider_class

reported_metadata = MetaData()
reported = Table(
    'ReportedInformation', reported_metadata,
    Column('Id', Integer, primary_key=True),
    Column('CountryCode', Unicode(2)),
    Column('Schema', Unicode),
    Column('ReportingDate', Date),
)

engine = create_engine('sqlite://')
art13_measures.metadata.create_all(engine)
reported_metadata.create_all(engine)
session = sessionmaker(bind=engine)()


def seed():
    session.execute(reported.insert(), [
        {'Id': 1, 'CountryCode': 'ES', 'Schema': 'ART13_Measures',
         'ReportingDate': datetime(2018, 1, 1)},
        {'Id': 2, 'CountryCode': 'ES', 'Schema': 'ART13_Measures',
         'ReportingDate': datetime(2018, 2, 1)},
        {'Id': 3, 'CountryCode': 'FI', 'Schema': 'ART13_Measures',
         'ReportingDate': datetime(2018, 3, 1)},
        {'Id': 4, 'CountryCode': 'ES', 'Schema': 'ART14_Exceptions',
         'ReportingDate': datetime(2018, 1, 1)},
        {'Id': 5, 'CountryCode': 'ES', 'Schema': 'ART14_Exceptions',
         'ReportingDate': datetime(2018, 2, 1)},
        {'Id': 6, 'CountryCode': 'FI', 'Schema': 'ART14_Exceptions',
         'ReportingDate': datetime(2018, 3, 1)},
    ])
    measure_rows = [
        {'Id': 1, 'IdReportedInformation': 1, 'MeasureCode': 'OLD-ES'},
        {'Id': 2, 'IdReportedInformation': 2, 'MeasureCode': 'ES-M1',
         'MeasureCategory': 'Category 2', 'UpdateType': 'New measure',
         'ImplementationStatus': 'Measure ongoing',
         'PoliciesConventions': 'PCP;WFD', 'RegionSubregion': 'BAL',
         'MarineReportingUnit': 'BAL-ES-1', 'GEScomponent': 'D10; D5',
         'RelevantKTMs': 'KTM1'},
        {'Id': 3, 'IdReportedInformation': 2, 'MeasureCode': 'ES-M2',
         'MeasureCategory': 'Category 1', 'UpdateType': 'Modified measure',
         'ImplementationStatus': 'Measure implemented',
         'PoliciesConventions': 'OSPC', 'RegionSubregion': 'MAC',
         'MarineReportingUnit': 'MAC-ES-2', 'GEScomponent': 'D6',
         'RelevantKTMs': 'KTM2'},
        {'Id': 4, 'IdReportedInformation': 3, 'MeasureCode': 'FI-M1',
         'MeasureCategory': 'Category 1', 'UpdateType': 'New measure',
         'ImplementationStatus': 'Implementation not started',
         'PoliciesConventions': 'WFD', 'RegionSubregion': 'BAL',
         'MarineReportingUnit': 'BAL-FI-1', 'GEScomponent': 'D5',
         'RelevantKTMs': 'KTM1'},
    ]
    for row in measure_rows:
        session.execute(art13_measures.insert(), row)

    exception_rows = [
        {'Id': 1, 'IdReportedInformation': 4, 'Exception_code': 'OLD-ES'},
        {'Id': 2, 'IdReportedInformation': 5, 'Exception_code': 'ES-E1',
         'ExceptionType': 'Art. 14(1)(b)', 'GESachieved': 'Not GES',
         'GEScomponent': 'D1; D6', 'RegionSubregion': 'BAL',
         'MarineReportingUnit': 'BAL-ES-1'},
        {'Id': 3, 'IdReportedInformation': 5, 'Exception_code': 'ES-E2',
         'ExceptionType': 'Art. 14(1)(e)', 'GEScomponent': 'D6',
         'RegionSubregion': 'BAL', 'MarineReportingUnit': 'BAL-ES-2'},
        {'Id': 4, 'IdReportedInformation': 6, 'Exception_code': 'FI-E1',
         'ExceptionType': 'Art. 14(4)', 'GEScomponent': 'D5',
         'RegionSubregion': 'BAL', 'MarineReportingUnit': 'BAL-FI-1'},
    ]
    for row in exception_rows:
        session.execute(art14_exceptions.insert(), row)
    session.commit()


class SqliteProviderMixin(object):
    """Point a provider at the seeded SQLite session."""

    def _get_session(self):
        return session


class P13(SqliteProviderMixin, Article13Cycle2018Provider):
    measure = art13_measures
    reported = reported


class P14(SqliteProviderMixin, Article14Cycle2018Provider):
    exception = art14_exceptions
    reported = reported


class PCombined(SqliteProviderMixin, Article1314SummaryProvider2018):
    provider_classes = (P13, P14)


def codes(provider):
    data = provider.build_data()
    key = 'MeasureCode' if provider.article == '13' else 'Exception_code'

    return [row[key]['raw'] for row in data['rows']]


def facet_options(provider, name):
    filters = {facet['name']: facet for facet in provider.build_filters()}

    return filters[name]['options']


def test_blank_facet_values_are_omitted():
    # Add blank values to the latest reported rows, then remove them after
    # the assertion so the other fixture-based tests keep their counts.
    session.execute(art13_measures.insert(), {
        'Id': 5, 'IdReportedInformation': 2, 'MeasureCode': 'BLANK-M',
        'ImplementationStatus': '', 'UpdateType': '   ',
    })
    session.execute(art14_exceptions.insert(), {
        'Id': 5, 'IdReportedInformation': 5, 'Exception_code': 'BLANK-E',
        'ExceptionType': '',
    })
    session.commit()

    try:
        for provider, name in (
            (P13(), 'implementation_status'),
            (P13(), 'update_type'),
            (P14(), 'exception_type'),
        ):
            values = [option['value']
                      for option in facet_options(provider, name)]
            assert '' not in values
            assert '   ' not in values

        assert 'Measure ongoing' in [
            option['value']
            for option in facet_options(P13(), 'implementation_status')
        ]
        assert 'Art. 14(1)(b)' in [
            option['value']
            for option in facet_options(P14(), 'exception_type')
        ]
    finally:
        session.execute(
            art13_measures.delete().where(art13_measures.c.Id == 5)
        )
        session.execute(
            art14_exceptions.delete().where(art14_exceptions.c.Id == 5)
        )
        session.commit()


def test_registry_and_cycle_labels():
    assert get_provider_class('13', '2018') is Article13Cycle2018Provider
    assert get_provider_class('14', '2018') is Article14Cycle2018Provider
    assert get_provider_class('13/14', '2018') is (
        Article1314SummaryProvider2018
    )
    assert P13().cycle_label == '2018 reporting exercise'
    assert P14().cycle_label == '2018 reporting exercise'


def test_latest_reported_file_cut():
    # The rows linked to reported files 1 and 4 are superseded and must not
    # appear. The remaining rows are ordered by country and record code.
    assert codes(P13(selections={}, page=0, page_size=10)) == [
        'ES-M1', 'ES-M2', 'FI-M1',
    ]
    assert codes(P14(selections={}, page=0, page_size=10)) == [
        'ES-E1', 'ES-E2', 'FI-E1',
    ]


def test_shared_and_article_specific_filters():
    assert codes(P13(selections={'member_states': ['ES']},
                     page=0, page_size=10)) == ['ES-M1', 'ES-M2']
    assert codes(P13(selections={'descriptor': ['D5']},
                     page=0, page_size=10)) == ['ES-M1', 'FI-M1']
    assert codes(P13(selections={'descriptor': ['D1']},
                     page=0, page_size=10)) == []
    assert codes(P13(selections={'implementation_status': [
        'Measure ongoing'
    ]}, page=0, page_size=10)) == ['ES-M1']
    assert codes(P13(selections={'source_policy': ['OSPC']},
                     page=0, page_size=10)) == ['ES-M2']
    assert codes(P14(selections={'exception_type': ['Art. 14(1)(b)']},
                     page=0, page_size=10)) == ['ES-E1']
    assert codes(P14(selections={'mru': ['BAL-FI']},
                     page=0, page_size=10)) == ['FI-E1']


def test_result_columns_use_the_2018_cycle():
    measures = P13(selections={}, page=0, page_size=10).build_data()
    exceptions = P14(selections={}, page=0, page_size=10).build_data()

    assert 'Comment' not in [column['key'] for column in measures['columns']]
    assert 'Comment' not in [column['key'] for column in exceptions['columns']]
    assert measures['rows'][0]['ReportingPeriod']['raw'] == (
        '2018 reporting exercise'
    )
    assert exceptions['rows'][0]['ReportingPeriod']['raw'] == (
        '2018 reporting exercise'
    )
    assert measures['rows'][0]['ReportingDate']['text'].startswith('2018')


def test_independent_and_combined_summaries():
    measures = P13(selections={}).build_summary()
    exceptions = P14(selections={}).build_summary()
    combined = PCombined(selections={
        'record_types': ['13', '14']
    }).build_summary()

    assert [item['value'] for item in measures['cards']] == [3, 2, 2]
    assert [item['value'] for item in exceptions['cards']] == [3, 2, 1]
    assert [item['value'] for item in combined['cards']] == [4, 2, 2]
    assert [chart['key'] for chart in combined['charts']] == [
        'measure_category', 'implementation_status', 'update_type',
        'source_policy', 'exception_type',
    ]


def test_article_specific_summary_filters_stay_scoped():
    summary = PCombined(selections={
        'record_types': ['13', '14'],
        'measure_category': ['Category 2'],
    }).build_summary()

    category = summary['charts'][0]
    exception_type = summary['charts'][-1]

    assert sum(point['value'] for point in category['points']) == 1
    assert sum(point['value'] for point in exception_type['points']) == 3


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
