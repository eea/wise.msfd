# pylint: skip-file
# -*- coding: utf-8 -*-
from __future__ import absolute_import
import json
import logging
from itertools import chain

from sqlalchemy import and_, or_
from sqlalchemy.sql.schema import Table
from zope.interface import provider
from zope.schema.interfaces import IVocabularyFactory
from zope.schema.vocabulary import SimpleTerm, SimpleVocabulary

from wise.msfd.search.utils import (FORMS_ART13, FORMS_ART1318,
                                    FORMS_ART1318_2016, FORMS_ART1318_2024,
                                    FORMS_ART1318_REPORTING, FORMS_ART14)
from wise.msfd.utils import like_pattern

from . import db, sql, sql_extra, sql2018, sql2024
from .labels import COMMON_LABELS, GES_LABELS

MSFD_DATABASE_IS_TIMED_OUT = "MSFD database is timed out"

# from wise.msfd.cache import cache

logger = logging.getLogger('wise.msfd')


def vocab_from_values(values):
    """vocab_from_values"""
    terms = [SimpleTerm(x, x, COMMON_LABELS.get(x, x)) for x in values]
    # TODO fix UnicodeDecodeError
    # Article Indicators, country Lithuania
    try:
        terms.sort(key=lambda t: t.title)
    except UnicodeDecodeError:
        pass
    vocab = SimpleVocabulary(terms)

    return vocab


def vocab_from_values_with_count(values, column):
    """vocab_from_values_with_count"""
    dict_count = dict()

    for x in values:
        col = getattr(x, column)

        if col in dict_count:
            dict_count[col] += 1
        else:
            dict_count[col] = 1

    terms = [
        SimpleTerm(x, x, "{} [{}]".format(COMMON_LABELS.get(x, x),
                                          dict_count[x]))

        for x in dict_count.keys()
    ]
    # TODO fix UnicodeDecodeError
    # Article Indicators, country Lithuania
    try:
        terms.sort(key=lambda t: t.title)
    except UnicodeDecodeError:
        pass
    vocab = SimpleVocabulary(terms)

    return vocab


def db_vocab(table, column, sort_helper=None):
    """ Builds a vocabulary based on unique values in a column table
    """

    sort_helper = sort_helper or (lambda t: t.title)

    if isinstance(table, Table):
        res = db.get_unique_from_table(table, column)
    elif table.__tablename__ == 'MSFD11_MPTypes':
        res = db.get_all_columns_from_mapper(table, column)
        terms = [
            SimpleTerm(x.ID, x.ID, COMMON_LABELS.get(x.Description,
                                                     x.Description))

            for x in res
        ]
        terms.sort(key=sort_helper)
        vocab = SimpleVocabulary(terms)

        return vocab
    else:
        res = db.get_unique_from_mapper(table, column)

    res = [x.strip() for x in res]

    terms = []
    for x in res:
        try:
            simple_term = SimpleTerm(x, x, COMMON_LABELS.get(x, x))
        except Exception:
            # TODO find a way to create a vocab term with accented chars ex.
            # Nordostatlanten (ANS) och Östersjön (BAL)
            continue
            _x = x.encode('utf-8')
            simple_term = SimpleTerm(x, _x, COMMON_LABELS.get(x, x))

        terms.append(simple_term)

    # terms = [SimpleTerm(x, x, COMMON_LABELS.get(x, x)) for x in res]
    try:
        terms.sort(key=sort_helper)
    except Exception:
        pass

    vocab = SimpleVocabulary(terms)

    return vocab


def get_json_subform_data(json_str, field_title):
    """get_json_subform_data"""
    _form_data = [
        field['options']

        for field in json_str['fields']

        if field['label'] == field_title
    ]
    data = [
        x['value']

        for x in _form_data[0]

        if x['checked']
    ]

    return data


def values_to_vocab(values):
    """values_to_vocab"""
    terms = [SimpleTerm(x, x, COMMON_LABELS.get(x, x)) for x in values]
    terms.sort(key=lambda t: t.title)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def ges_component_a132022_vocabulary(context):
    """ges_component_a132022_vocabulary"""
    table = sql2018.t_V_ART13_Measures_2022
    res = db.get_unique_from_table(table, "GEScomponent")
    ges_components = set()

    for ges_comp in res:
        ges_comps = ges_comp.split(';')
        # sometimes GEScomponents are separated by comma too
        # also split by comma
        ges_comps = [d.split(',') for d in ges_comps if d]
        ges_comps = chain.from_iterable(ges_comps)
        ges_comps = set([d.strip() for d in ges_comps])

        ges_components.update(ges_comps)

    # _labels = getattr(GES_LABELS, 'ges_components')
    return values_to_vocab(list(ges_components))


@provider(IVocabularyFactory)
def ges_component_a142022_vocabulary(context):
    """ges_component_a142022_vocabulary"""
    table = sql2018.t_V_ART14_Exceptions_2022
    res = db.get_unique_from_table(table, "GEScomponent")
    ges_components = set()

    for ges_comp in res:
        ges_comps = ges_comp.split(';')
        # sometimes GEScomponents are separated by comma too
        # also split by comma
        ges_comps = [d.split(',') for d in ges_comps if d]
        ges_comps = chain.from_iterable(ges_comps)
        ges_comps = set([d.strip() for d in ges_comps])

        ges_components.update(ges_comps)

    # _labels = getattr(GES_LABELS, 'ges_components')
    return values_to_vocab(list(ges_components))


@provider(IVocabularyFactory)
def get_region_subregions_vb_factory(context):
    """get_region_subregions_vb_factory"""
    return db_vocab(sql.t_MSFD4_GegraphicalAreasID, 'RegionSubRegions')


@provider(IVocabularyFactory)
def get_region_subregions_vb_factory_art6(context):
    """get_region_subregions_vb_factory_art6"""
    table = sql.MSFD4RegionalCooperation
    column = 'RegionsSubRegions'
    res = db.get_unique_from_mapper(table, column, raw=True)
    terms = []

    for x in res:
        x = x[0]

        # TODO find a way to create a vocab term with accented chars for ex.:
        # Nordostatlanten (ANS) och Östersjön (BAL)
        # _x = unicodedata.normalize('NFKD', x).encode('ASCII', 'ignore')
        # simple_term = SimpleTerm(_x, _x, COMMON_LABELS.get(x, x))
        simple_term = SimpleTerm(x, x, COMMON_LABELS.get(x, x))
        terms.append(simple_term)

    terms.sort(key=lambda t: t.title)

    vocab = SimpleVocabulary(terms)

    return vocab

    # return db_vocab(sql.MSFD4RegionalCooperation, 'RegionsSubRegions')


@provider(IVocabularyFactory)
# @db.use_db_session('2012')
def get_member_states_vb_factory(context):
    """get_member_states_vb_factory"""
    # conditions = []

    # t = sql.t_MSFD4_GegraphicalAreasID

    # if hasattr(context, 'get_selected_region_subregions'):
    #     regions = context.get_selected_region_subregions()

    #     if regions:
    #         conditions.append(t.c.RegionSubRegions.in_(regions))

    # count, rows = db.get_all_records(
    #     t,
    #     *conditions
    # )
    # return values_to_vocab(set(x[1] for x in rows))

    _labels = getattr(GES_LABELS, 'countries')
    label_keys = [k for k in _labels.keys() if k not in ('AT', 'HU')]
    return values_to_vocab(sorted(label_keys))


@provider(IVocabularyFactory)
@db.use_db_session('2018')
def get_member_states_vb_factory_art4(context):
    """get_member_states_vb_factory_art4"""
    t = sql2018.MRUsPublication
    conditions = [t.Country.not_in(['UK'])]

    if hasattr(context, 'get_selected_region_subregions'):
        regions = context.get_selected_region_subregions()

        if regions:
            conditions.append(t.rZoneId.in_(regions))

    rows = db.get_unique_from_mapper(
        t,
        'Country',
        *conditions
    )

    return values_to_vocab(rows)


@provider(IVocabularyFactory)
@db.use_db_session('2012')
def get_member_states_vb_factory_art6(context):
    """get_member_states_vb_factory_art6"""
    conditions = []

    mci = sql.MSFD4Import
    mcr = sql.MSFD4RegionalCooperation

    if hasattr(context, 'get_selected_region_subregions'):
        regions = context.get_selected_region_subregions()

        if regions:
            conditions.append(mcr.RegionsSubRegions.in_(regions))

    _, rows = db.get_all_records_join(
        [mci.MSFD4_Import_ReportingCountry],
        mcr,
        *conditions
    )
    rows = [x[0].strip() for x in rows]

    if conditions and ('ANS' in regions or 'BAL' in regions):
        rows.append('SE')

    return values_to_vocab(set(rows))


@provider(IVocabularyFactory)
def get_member_states_vb_factory_art7(context):
    """get_member_states_vb_factory_art7"""
    conditions = [
        sql_extra.MSCompetentAuthority.C_CD.not_in(['AT', 'HU', 'UK', 'LU'])
    ]

    res = db.get_unique_from_mapper(
        sql_extra.MSCompetentAuthority,
        'C_CD',
        *conditions
    )

    return vocab_from_values(res)


@provider(IVocabularyFactory)
def get_area_type_vb_factory(context):
    """get_area_type_vb_factory"""
    t = sql.t_MSFD4_GegraphicalAreasID
    member_states = []

    while hasattr(context, 'context'):
        if hasattr(context, 'get_selected_member_states'):
            member_states = context.get_selected_member_states()
            break

        context = context.context

    if member_states:
        _, rows = db.get_all_records(
            t,
            t.c.MemberState.in_(member_states)
        )

        return values_to_vocab(set(x[2] for x in rows))

    return db_vocab(t, 'AreaType')


def mptypes_sort_helper(term):
    """mptypes_sort_helper"""
    title = term.title

    chars = []

    for c in title[1:]:
        if c.isdigit():
            chars.append(c)

        if c == ',' and '.' not in chars:
            chars.append('.')

    title = title.replace(u'\u2013', '-')

    if 'Biodiversity' in title:
        left, right = title.split('Biodiversity -', 1)
        right = right.strip()

        if '.' not in chars:
            chars.append('.')
        chars.append(str(ord(right[0])))

    f = ''.join(chars)

    return float(f)


@provider(IVocabularyFactory)
def monitoring_programme_vb_factory(context):
    """monitoring_programme_vb_factory"""

    return db_vocab(sql.MSFD11MPType, 'ID', mptypes_sort_helper)


@provider(IVocabularyFactory)
def art11_country(context):
    """ vocab w/ filtered countries based on monitoring programs """
    monitoring_programs = context.get_mp_type_ids()

    mon_ids = db.get_unique_from_mapper(
        sql.MSFD11MP,
        'MON',
        sql.MSFD11MP.MPType.in_(monitoring_programs)
    )

    res = db.get_unique_from_mapper(
        sql.MSFD11MON,
        'MemberState',
        sql.MSFD11MON.ID.in_(mon_ids)
    )
    res = [x.strip() for x in res]

    terms = [SimpleTerm(x, x, COMMON_LABELS.get(x, x)) for x in res]
    terms.sort(key=lambda t: t.title)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def art11_country_ms(context):
    """ vocab w/ filtered countries based on monitoring subprograms """

    ctx = context

    if not hasattr(context, 'subform'):
        ctx = context.context

    submonprog_ids = []
    mptypes_subprog = ctx.subform.get_mptypes_subprog()
    mp_type_ids = context.get_mp_type_ids()

    for mid in mp_type_ids:
        submonprog_ids.extend(mptypes_subprog[int(mid)])

    res = db.get_unique_from_mapper(
        sql.MSFD11MONSub,
        'MemberState',
        sql.MSFD11MONSub.SubProgramme.in_(submonprog_ids)
    )
    res = [x.strip() for x in res]

    terms = [SimpleTerm(x, x, COMMON_LABELS.get(x, x)) for x in res]
    terms.sort(key=lambda t: t.title)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def art11_region(context):
    """art11_region"""
    if not hasattr(context, 'subform'):
        mp_type_ids = context.context.get_mp_type_ids()
    else:
        mp_type_ids = context.get_mp_type_ids()

    mon_ids = db.get_unique_from_mapper(
        sql.MSFD11MP,
        'MON',
        sql.MSFD11MP.MPType.in_(mp_type_ids)
    )

    res = db.get_unique_from_mapper(
        sql.MSFD11MON,
        'Region',
        sql.MSFD11MON.ID.in_(mon_ids)
    )
    res = [x.strip() for x in res]

    terms = [SimpleTerm(x, x, COMMON_LABELS.get(x, x)) for x in res]
    terms.sort(key=lambda t: t.title)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def art11_region_ms(context):
    """art11_region_ms"""
    ctx = context

    if not hasattr(context, 'subform'):
        ctx = context.context
    mp_type_ids = ctx.get_mp_type_ids()
    mptypes_subprog = ctx.subform.get_mptypes_subprog()

    submonprog_ids = []

    for x in mp_type_ids:
        submonprog_ids.extend(mptypes_subprog[int(x)])

    res = db.get_unique_from_mapper(
        sql.MSFD11MONSub,
        'Region',
        sql.MSFD11MONSub.SubProgramme.in_(submonprog_ids)
    )
    res = [x.strip() for x in res]

    terms = [SimpleTerm(x, x, COMMON_LABELS.get(x, x)) for x in res]
    terms.sort(key=lambda t: t.title)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def art11_marine_unit_id(context):
    """art11_marine_unit_id"""
    # if not hasattr(context, 'subform'):
    #     json_str = json.loads(context.json())
    # else:
    #     json_str = json.loads(context.subform.json())

    # countries_form_data = [
    #     field['options']
    #
    #     for field in json_str['fields']
    #
    #     if field['label'] == 'Country'
    # ]
    # countries = [
    #     country['value']
    #
    #     for country in countries_form_data[0]
    #
    #     if country['checked']
    # ]
    countries = []
    # regions_form_data = [
    #     field['options']
    #
    #     for field in json_str['fields']
    #
    #     if field['label'] == 'Region'
    # ]
    # regions = [
    #     region['value']
    #
    #     for region in regions_form_data[0]
    #
    #     if region['checked']
    # ]
    regions = []

    if countries and regions:
        mon_ids = db.get_unique_from_mapper(
            sql.MSFD11MON,
            'ID',
            and_(sql.MSFD11MON.MemberState.in_(countries),
                 sql.MSFD11MON.Region.in_(regions))

        )
    elif countries:
        mon_ids = db.get_unique_from_mapper(
            sql.MSFD11MON,
            'ID',
            sql.MSFD11MON.MemberState.in_(countries)
        )
    else:
        mon_ids = db.get_unique_from_mapper(
            sql.MSFD11MON,
            'ID'
        )

    mon_ids = [str(x).strip() for x in mon_ids]

    mon_prog_ids = db.get_unique_from_mapper(
        sql.MSFD11MP,
        'MonitoringProgramme',
        and_(sql.MSFD11MP.MON.in_(mon_ids))
    )
    mon_prog_ids = [x.strip() for x in mon_prog_ids]

    s = sql.MSFD11MonitoringProgrammeMarineUnitID
    _, marine_units = db.get_all_records_outerjoin(
        sql.MSFD11MarineUnitID,
        s,
        s.MonitoringProgramme.in_(mon_prog_ids)
    )

    terms = [SimpleTerm(x.MarineUnitID, x.MarineUnitID, x.MarineUnitID)
             for x in marine_units]
    terms.sort(key=lambda t: t.title)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def art11_marine_unit_id_ms(context):
    """art11_marine_unit_id_ms"""
    ctx = context

    if not hasattr(context, 'subform'):
        ctx = context.context

    mp_type_ids = ctx.get_mp_type_ids()
    mptypes_subprog = ctx.subform.get_mptypes_subprog()

    submonprog_ids = []

    for x in mp_type_ids:
        submonprog_ids.extend(mptypes_subprog[int(x)])

    subprogramme_ids = db.get_unique_from_mapper(
        sql.MSFD11MONSub,
        'SubProgramme',
        sql.MSFD11MONSub.SubProgramme.in_(submonprog_ids)
    )

    subprogramme_ids = [int(x) for x in subprogramme_ids]

    q4g_subprogids_1 = db.get_unique_from_mapper(
        sql.MSFD11SubProgramme,
        'Q4g_SubProgrammeID',
        sql.MSFD11SubProgramme.ID.in_(subprogramme_ids)
    )
    q4g_subprogids_2 = db.get_unique_from_mapper(
        sql.MSFD11SubProgrammeIDMatch,
        'MP_ReferenceSubProgramme',
        sql.MSFD11SubProgrammeIDMatch.Q4g_SubProgrammeID.in_(q4g_subprogids_1)
    )

    mc_ref_sub = sql.MSFD11ReferenceSubProgramme
    mp_from_ref_sub = db.get_unique_from_mapper(
        sql.MSFD11ReferenceSubProgramme,
        'MP',
        or_(mc_ref_sub.SubMonitoringProgrammeID.in_(q4g_subprogids_1),
            mc_ref_sub.SubMonitoringProgrammeID.in_(q4g_subprogids_2)
            )
    )
    mp_from_ref_sub = [int(x) for x in mp_from_ref_sub]

    mon_prog_ids = db.get_unique_from_mapper(
        sql.MSFD11MP,
        'MonitoringProgramme',
        sql.MSFD11MP.ID.in_(mp_from_ref_sub)
    )

    mc_ = sql.MSFD11MonitoringProgrammeMarineUnitID
    _, marine_units = db.get_all_records_outerjoin(
        sql.MSFD11MarineUnitID,
        mc_,
        mc_.MonitoringProgramme.in_(mon_prog_ids)
    )

    terms = [
        SimpleTerm(x.MarineUnitID, x.MarineUnitID, x.MarineUnitID)

        for x in marine_units
    ]
    terms.sort(key=lambda t: t.title)
    vocab = SimpleVocabulary(terms)

    return vocab


def marine_unit_id_vocab(ids):
    """Marine Unit Ids 2012"""
    _, res = db.get_marine_unit_id_names(ids)

    terms = []

    for id, label in res:
        if label:
            label = u'%s (%s)' % (label, id)
        else:
            label = id
        terms.append(SimpleTerm(id, id, label))
        terms.sort(key=lambda t: t.title)

    # in Article 11 there are some Marine Unit IDs which are not found
    # in t_MSFD4_GegraphicalAreasID, append these separately
    terms_found = [x.value for x in terms]
    terms_to_append = list(set(ids) - set(terms_found))

    for term in terms_to_append:
        label = GES_LABELS.get('mrus', term)

        if label != term:
            label = u'%s (%s)' % (label, term)
        else:
            label = term

        terms.append(SimpleTerm(term, term, label))

    terms.sort(key=lambda t: t.title)

    return SimpleVocabulary(terms)


@provider(IVocabularyFactory)
def marine_unit_ids_vocab_factory(context):
    """ A list of MarineUnitIds based on geodata selected
    """

    _, ids = context.get_available_marine_unit_ids()

    return marine_unit_id_vocab(sorted(ids))


@provider(IVocabularyFactory)
def marine_unit_id_vocab_factory(context):
    """ A list of MarineUnitIds based on availability in target results
    """

    # explain why this (calling from subform) is needed
    if hasattr(context, 'subform'):
        _, ids = context.subform.get_available_marine_unit_ids()
    else:
        _, ids = context.get_available_marine_unit_ids()

    return marine_unit_id_vocab(sorted(ids))


@provider(IVocabularyFactory)
def a13_reporting_period(context):
    """a13_reporting_period"""
    terms = [SimpleTerm(v, k, v.title) for k, v in FORMS_ART13.items()]
    terms.sort(key=lambda t: t.title, reverse=True)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def a14_reporting_period(context):
    """a14_reporting_period"""
    terms = [SimpleTerm(v, k, v.title) for k, v in FORMS_ART14.items()]
    terms.sort(key=lambda t: t.title, reverse=True)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def a1314_reporting_period(context):
    """a1314_reporting_period"""
    terms = [SimpleTerm(v, k, v.title)
             for k, v in FORMS_ART1318_REPORTING.items()]
    terms.sort(key=lambda t: t.title, reverse=True)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def a2016_report_types(context):
    """a2016_report_types"""
    terms = [SimpleTerm(v, k, v.title)
             for k, v in FORMS_ART1318_2016.items()]
    terms.sort(key=lambda t: t.title)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def a1314_report_types(context):
    """a1314_report_types"""
    terms = [SimpleTerm(v, k, v.title) for k, v in FORMS_ART1318.items()]
    terms.sort(key=lambda t: t.title)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def a2024_report_types(context):
    """a2024_report_types"""
    terms = [SimpleTerm(v, k, v.title)
             for k, v in FORMS_ART1318_2024.items()]
    terms.sort(key=lambda t: t.title)
    vocab = SimpleVocabulary(terms)

    return vocab


@provider(IVocabularyFactory)
def a1314_regions(context):
    """a1314_regions"""
    return db_vocab(sql.MSFD13ReportingInfo, 'Region')


@provider(IVocabularyFactory)
def a1314_member_states(context):
    """a1314_member_states"""
    regions = context.get_selected_region_subregions()

    if hasattr(context, 'report_type'):
        report_type = context.report_type
    else:
        klass = context.context.data['report_type']
        report_type = klass.report_type

    mc = sql.MSFD13ReportingInfo

    if regions:
        mc_join = sql.MSFD13ReportingInfoMemberState
        _, rows = db.get_all_records_join(
            [mc_join.MemberState],
            mc,
            mc.Region.in_(regions),
            mc.ReportType == report_type
        )

        return values_to_vocab(set(x[0].strip() for x in rows))

    return db_vocab(mc, 'MemberState')


@provider(IVocabularyFactory)
def a1314_unique_codes(context):
    """a1314_unique_codes"""
    codes = context.data.get('unique_codes')
    terms = [
        SimpleTerm(code, code, u'%s - %s' % (code, name))

        for code, name in codes
    ]
    terms.sort(key=lambda t: t.title)

    return SimpleVocabulary(terms)


@provider(IVocabularyFactory)
def a2018_marine_reporting_unit(context):
    """a2018_marine_reporting_unit"""
    # context_orig = context

    if hasattr(context, 'subform'):
        context = context.subform

    try:
        json_str = json.loads(context.json())
        countries = get_json_subform_data(json_str, 'Country')  # Country Code
    except Exception:
        countries = []

    mapper_class = context.context.context.mapper_class

    def get_res():
        mc_countries = sql2018.ReportedInformation
        conditions = []

        if countries:
            conditions.append(mc_countries.CountryCode.in_(countries))

        _, res = db.get_all_records_outerjoin(
            mapper_class,
            mc_countries,
            *conditions
        )

        res = set([x.MarineReportingUnit for x in res])

        return res

    res = get_res()
    vocab = vocab_from_values(res)

    return vocab


@provider(IVocabularyFactory)
def a2018_ges_component_art9(context):
    """a2018_ges_component_art9"""
    mapper_class = context.mapper_class

    mc_countries = sql2018.ReportedInformation
    conditions = []

    countries = context.data.get('member_states')
    if countries:
        conditions.append(mc_countries.CountryCode.in_(countries))

    _, res = db.get_all_records_outerjoin(
        mapper_class,
        mc_countries,
        *conditions
    )
    res = set([x.GESComponent for x in res])

    return vocab_from_values(res)


@provider(IVocabularyFactory)
def a2018_feature_art9(context):
    """a2018_feature_art9"""
    parent = context.context
    mapper_class = parent.mapper_class
    features_mc = parent.features_mc
    determination_mc = parent.determination_mc

    countries = parent.data.get('member_states')
    ges_components = context.data.get('ges_component')

    mc_countries = sql2018.ReportedInformation
    conditions = list()

    if countries:
        conditions.append(mc_countries.CountryCode.in_(countries))

    if ges_components:
        conditions.append(mapper_class.GESComponent.in_(ges_components))

    _, id_marine_units = db.get_all_records_outerjoin(
        mapper_class,
        mc_countries,
        *conditions
    )
    id_ges_components = [int(x.Id) for x in id_marine_units]

    _, ids_ges_determination = db.get_all_records_join(
        [determination_mc.IdGESComponent,
         features_mc.Feature],
        features_mc,
        determination_mc.IdGESComponent.in_(id_ges_components)
    )
    res = [x.Feature for x in ids_ges_determination]
    res = tuple(set(res))

    return vocab_from_values(res)


@provider(IVocabularyFactory)
def a2018_feature_art81c(context):
    """a2018_feature_art81c"""
    mapper_class = context.mapper_class
    features_mc = context.features_mc

    countries = context.data.get('member_states')

    mc_countries = sql2018.ReportedInformation
    conditions = list()

    if countries:
        conditions.append(mc_countries.CountryCode.in_(countries))

    _, id_marine_units = db.get_all_records_outerjoin(
        mapper_class,
        mc_countries,
        *conditions
    )
    id_marine_units = [int(x.Id) for x in id_marine_units]

    res = db.get_unique_from_mapper(
        features_mc,
        'Feature',
        features_mc.IdMarineUnit.in_(id_marine_units)
    )

    return vocab_from_values(res)


@provider(IVocabularyFactory)
def a2018_feature(context):
    """# Art10 and Art8ab both use this vocab
    # the main class is not at the same level"""
    if not hasattr(context, 'mapper_class'):
        context = context.context

    mapper_class = context.mapper_class
    features_mc = context.features_mc
    features_rel_col = context.features_relation_column
    target_mc = context.target_mc

    countries = context.data.get('member_states', [])
    mc_countries = sql2018.ReportedInformation
    conditions = []

    if countries:
        conditions.append(mc_countries.CountryCode.in_(countries))

    latest_import_ids_2018 = db.latest_import_ids_2018()
    if latest_import_ids_2018:
        conditions.append(mc_countries.Id.in_(latest_import_ids_2018))

    _, id_marine_units = db.get_all_records_outerjoin(
        mapper_class,
        mc_countries,
        *conditions
    )
    id_marine_units = [int(x.Id) for x in id_marine_units]

    id_targets = db.get_unique_from_mapper(
        target_mc,
        'Id',
        target_mc.IdMarineUnit.in_(id_marine_units)
    )

    res = db.get_unique_from_mapper(
        features_mc,
        'Feature',
        getattr(features_mc, features_rel_col).in_(id_targets)
    )

    return vocab_from_values(res)


@provider(IVocabularyFactory)
def a2018_ges_component(context):
    """a2018_ges_component"""
    parent = context

    if not hasattr(context, 'ges_components_mc'):
        parent = context.context

    mapper_class = parent.mapper_class
    features_mc = parent.features_mc
    features_rel_col = parent.features_relation_column
    ges_components_mc = parent.ges_components_mc
    ges_comp_rel_col = parent.ges_components_relation_column
    target_mc = parent.target_mc

    countries = parent.data.get('member_states', [])
    features = context.data.get('feature', [])

    mc_countries = sql2018.ReportedInformation
    conditions = []

    if countries:
        conditions.append(mc_countries.CountryCode.in_(countries))

    _, id_marine_units = db.get_all_records_outerjoin(
        mapper_class,
        mc_countries,
        *conditions
    )
    id_marine_units = [int(x.Id) for x in id_marine_units]

    conditions = []
    conditions.append(target_mc.IdMarineUnit.in_(id_marine_units))

    if features:
        id_features = db.get_unique_from_mapper(
            features_mc,
            features_rel_col,
            features_mc.Feature.in_(features)
        )
        conditions.append(target_mc.Id.in_(id_features))

    id_targets = db.get_unique_from_mapper(
        target_mc,
        'Id',
        *conditions
    )

    res = db.get_unique_from_mapper(
        ges_components_mc,
        'GESComponent',
        getattr(ges_components_mc, ges_comp_rel_col).in_(id_targets)
    )

    return vocab_from_values(res)


@provider(IVocabularyFactory)
def a2018_ges_component_ind(context):
    """a2018_ges_component_ind"""
    mapper_class = context.mapper_class
    ges_comp_mc = context.ges_components_mc

    countries = context.data.get('member_states')

    mc_countries = sql2018.ReportedInformation
    conditions = []

    if countries:
        conditions.append(mc_countries.CountryCode.in_(countries))

    _, ids_indicator = db.get_all_records_outerjoin(
        mapper_class,
        mc_countries,
        *conditions
    )
    ids_indicator = [int(x.Id) for x in ids_indicator]

    res = db.get_unique_from_mapper(
        ges_comp_mc,
        'GESComponent',
        ges_comp_mc.IdIndicatorAssessment.in_(ids_indicator)
    )

    return vocab_from_values(res)


@provider(IVocabularyFactory)
def a2018_feature_ind(context):
    """a2018_feature_ind"""
    parent = context.context

    mapper_class = parent.mapper_class
    ges_comp_mc = parent.ges_components_mc
    features_mc = parent.features_mc

    countries = parent.data.get('member_states')
    ges_components = context.data.get('ges_component')

    mc_countries = sql2018.ReportedInformation

    conditions = []

    if countries:
        conditions.append(mc_countries.CountryCode.in_(countries))

    _, ids_indicator = db.get_all_records_outerjoin(
        mapper_class,
        mc_countries,
        *conditions
    )
    ids_indicator = [int(x.Id) for x in ids_indicator]

    conditions = list()
    conditions.append(ges_comp_mc.IdIndicatorAssessment.in_(ids_indicator))

    if ges_components:
        conditions.append(ges_comp_mc.GESComponent.in_(ges_components))

    ids_ges_comp = db.get_unique_from_mapper(
        ges_comp_mc,
        'Id',
        *conditions
    )
    ids_ges_comp = [int(x) for x in ids_ges_comp]

    res = db.get_unique_from_mapper(
        features_mc,
        'Feature',
        features_mc.IdGESComponent.in_(ids_ges_comp)
    )

    return vocab_from_values(res)


@provider(IVocabularyFactory)
def a2018_mru_ind(context):
    """a2018_mru_ind"""
    if not hasattr(context, 'mapper_class'):
        context = context.context

    json_str = json.loads(context.json())
    json_str_subform = json.loads(context.subform.json())
    mapper_class = context.mapper_class
    ges_comp_mc = context.ges_components_mc
    features_mc = context.features_mc
    marine_mc = context.marine_mc

    countries = get_json_subform_data(json_str, 'Country')  # Country Code
    ges_components = get_json_subform_data(json_str_subform, 'GES Component')
    features = get_json_subform_data(json_str_subform, 'Feature')  # Feature

    mc_countries = sql2018.ReportedInformation

    def get_res():
        """get_res"""
        conditions = []

        if countries:
            conditions.append(mc_countries.CountryCode.in_(countries))

        _, ids_indicator = db.get_all_records_outerjoin(
            mapper_class,
            mc_countries,
            *conditions
        )
        ids_indicator = [int(x.Id) for x in ids_indicator]

        conditions = list()

        if features:
            conditions.append(features_mc.Feature.in_(features))

        if ges_components:
            conditions.append(ges_comp_mc.GESComponent.in_(ges_components))
        _, ids_ind_ass = db.get_all_records_outerjoin(
            ges_comp_mc,
            features_mc,
            *conditions
        )
        ids_ind_ass = [int(x.IdIndicatorAssessment) for x in ids_ind_ass]

        ids_indicator = tuple(set(ids_indicator) & set(ids_ind_ass))

        _, marine_units = db.get_all_records_join(
            [mapper_class.Id, marine_mc.MarineReportingUnit],
            marine_mc,
            mapper_class.Id.in_(ids_indicator),
        )
        res = [x.MarineReportingUnit for x in marine_units]
        res = tuple(set(res))
        # res = ['MarineReportingUnit%s' % x for x in range(0, 10)]

        return res

    res = get_res()

    return vocab_from_values(res)


@provider(IVocabularyFactory)
@db.use_db_session('2018')
def a2018_country(context):
    """a2018_country"""
    mapper_class = context.subform.mapper_class

    _, res = db.get_all_records_outerjoin(
        sql2018.ReportedInformation,
        mapper_class
    )

    res = [x.CountryCode for x in res] + ['EL']
    res = sorted(list(set(res)))

    return vocab_from_values(res)


@provider(IVocabularyFactory)
def a2018_country_art9(context):
    """a2018_country_art9"""
    mapper_class = sql2018.ART9GESGESComponent
    mc_countries = sql2018.ReportedInformation
    conditions = []

    # This became the first form in the chain, we no longer filter

    # ges_components = context.data.get('ges_component')
    # if ges_components:
    #     conditions.append(mapper_class.GESComponent.in_(ges_components))

    _, res = db.get_all_records_join(
        [mapper_class.GESComponent, mc_countries.CountryCode],
        mc_countries,
        *conditions
    )

    res = [x.CountryCode for x in res]
    res = list(set(res))

    return vocab_from_values(res)


@provider(IVocabularyFactory)
def a2012_ges_components_art9(context):
    """a2012_ges_components_art9"""
    mc = sql.MSFD9Descriptor
    conditions = []

    mrus = context.subform.get_form_data_by_key(context, 'marine_unit_ids')

    if mrus:
        conditions.append(mc.MarineUnitID.in_(mrus))

    res = db.get_unique_from_mapper(
        mc,
        'ReportingFeature',
        *conditions
    )

    return vocab_from_values(res)


@provider(IVocabularyFactory)
def a2012_ges_components_art10(context):
    """a2012_ges_components_art10"""
    t = sql.t_MSFD10_DESCrit
    mc = sql.MSFD10Target

    conditions = []

    mrus = context.get_form_data_by_key(context, 'marine_unit_ids')

    if mrus:
        conditions.append(mc.MarineUnitID.in_(mrus))

    sess = db.session()
    try:
        q = sess.query(t.c.GESDescriptorsCriteriaIndicators).\
            join(mc, mc.MSFD10_Target_ID == t.c.MSFD10_Target).\
            filter(*conditions)

        res = set([x[0] for x in q])
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(res)


@provider(IVocabularyFactory)
@db.use_db_session('2018')
def a18_ges_component(context):
    """ Vocabulary for article 18 Ges components
    """

    ges_components = context.get_ges_components()

    return vocab_from_values(ges_components)


# Article 11 2020
@provider(IVocabularyFactory)
@db.use_db_session('2018')
def region_art112020(context):
    """region_art112020"""
    data = db.A11_REGIONS_COUNTRIES

    regions = []
    for row in data:
        regions.append(row.Region)

    return vocab_from_values(set(regions))


@provider(IVocabularyFactory)
@db.use_db_session('2018')
def country_art112020(context):
    """country_art112020"""
    data = db.A11_REGIONS_COUNTRIES
    regions = context.get_form_data_by_key(context, 'region_subregions')

    if regions:
        data = [x for x in data if x.Region in regions]

    countries = ['EL']
    for row in data:
        countries.append(row.CountryCode)

    return vocab_from_values(sorted(set(countries)))


@provider(IVocabularyFactory)
@db.use_db_session('2018')
def ges_component_art112020(context):
    """ges_component_art112020"""
    data = db.A11_REGIONS_COUNTRIES
    data_descr = db.A11_DESCR_PROG_CODES

    regions = context.get_form_data_by_key(context, 'region_subregions')
    countries = context.get_form_data_by_key(context, 'member_states')

    if regions:
        data = [x for x in data if x.Region in regions]

    if countries:
        data = [x for x in data if x.CountryCode in countries]

    programme_codes = [x.ProgrammeCode for x in data]
    descriptors = set([
        x.Descriptor
        for x in data_descr
        if x.MonitoringProgrammes in programme_codes
    ])

    return vocab_from_values(descriptors)


# Article 8 2024 reporting cycle
@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_country_a8(context):
    """Country vocabulary for Article 8 2024"""
    t = sql2024.t_ART8_GES_OverallStatus

    sess = db.session()
    try:
        res = sess.query(t.c.CountryCode).distinct().order_by(t.c.CountryCode)
        countries = [row[0] for row in res if row[0]]
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(countries)


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_ges_component_a8(context):
    """GES Component vocabulary for Article 8 2024"""
    parent = context

    if not hasattr(context, 'mapper_class'):
        parent = context.context

    countries = parent.data.get('member_states', [])

    t = sql2024.t_ART8_GES_OverallStatus

    conditions = []

    if countries:
        conditions.append(t.c.CountryCode.in_(countries))

    sess = db.session()
    try:
        q = sess.query(t.c.GEScomponent).filter(*conditions).distinct()
        all_components = set()

        for row in q:
            if row[0]:
                for comp in row[0].split(';'):
                    comp = comp.strip()
                    if comp:
                        all_components.add(comp)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(all_components)


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_feature_a8(context):
    """Feature vocabulary for Article 8 2024"""
    parent = context
    if not hasattr(parent, 'mapper_class'):
        parent = context.context

    countries = parent.data.get('member_states', [])
    ges_components = context.data.get('ges_component', [])

    t = sql2024.t_ART8_GES_OverallStatus

    conditions = []

    if countries:
        conditions.append(t.c.CountryCode.in_(countries))

    if ges_components:
        conditions.append(t.c.GEScomponent.in_(ges_components))

    sess = db.session()
    try:
        q = sess.query(t.c.Feature).filter(*conditions).distinct()
        features = sorted([row[0] for row in q if row[0]])
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(features)


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_marine_reporting_unit_a8(context):
    """Marine Reporting Unit vocabulary for Article 8 2024"""
    if hasattr(context, 'subform'):
        context = context.subform

    data = context.get_flattened_data(context)

    countries = data.get('member_states', [])
    ges_components = data.get('ges_component', [])
    features = data.get('feature', [])

    t = sql2024.t_ART8_GES_OverallStatus

    conditions = []

    if countries:
        conditions.append(t.c.CountryCode.in_(countries))

    if ges_components:
        conditions.append(t.c.GEScomponent.in_(ges_components))

    if features:
        conditions.append(t.c.Feature.in_(features))

    sess = db.session()
    try:
        q = sess.query(t.c.MarineReportingUnit).filter(*conditions).distinct()
        mrus = sorted([row[0] for row in q if row[0]])
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(mrus)


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_country_a9(context):
    """Country vocabulary for Article 9 2024"""
    t = sql2024.t_ART9_GES_GEScomponent

    sess = db.session()
    try:
        res = sess.query(t.c.CountryCode).distinct().order_by(t.c.CountryCode)
        countries = [row[0] for row in res if row[0]]
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(countries)


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_ges_component_a9(context):
    """GES Component vocabulary for Article 9 2024"""
    parent = context

    if not hasattr(context, 'mapper_class'):
        parent = context.context

    countries = parent.data.get('member_states', [])

    t = sql2024.t_ART9_GES_GEScomponent

    conditions = []

    if countries:
        conditions.append(t.c.CountryCode.in_(countries))

    sess = db.session()
    try:
        q = sess.query(t.c.GEScomponent).filter(*conditions).distinct()
        all_components = set()

        for row in q:
            if row[0]:
                for comp in row[0].split(';'):
                    comp = comp.strip()
                    if comp:
                        all_components.add(comp)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(all_components)


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_feature_a9(context):
    """Feature vocabulary for Article 9 2024"""
    parent = context
    if not hasattr(parent, 'mapper_class'):
        parent = context.context

    countries = parent.data.get('member_states', [])
    ges_components = context.data.get('ges_component', [])

    t = sql2024.t_ART9_GES_GEScomponent

    conditions = []

    if countries:
        conditions.append(t.c.CountryCode.in_(countries))

    if ges_components:
        or_conditions = [
            t.c.GEScomponent.like(like_pattern(gc))
            for gc in ges_components
        ]
        conditions.append(or_(*or_conditions))

    sess = db.session()
    try:
        q = sess.query(t.c.Feature).filter(*conditions).distinct()
        all_features = set()

        for row in q:
            if row[0]:
                for feat in row[0].split(';'):
                    feat = feat.strip()
                    if feat:
                        all_features.add(feat)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(sorted(all_features))


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_marine_reporting_unit_a9(context):
    """Marine Reporting Unit vocabulary for Article 9 2024"""
    if hasattr(context, 'subform'):
        context = context.subform

    data = context.get_flattened_data(context)

    countries = data.get('member_states', [])
    ges_components = data.get('ges_component', [])
    features = data.get('feature', [])

    t = sql2024.t_V_ART9_GES_2024

    conditions = []

    if countries:
        conditions.append(t.c.CountryCode.in_(countries))

    if ges_components:
        conditions.append(t.c.GEScomponent.in_(ges_components))

    if features:
        conditions.append(t.c.Feature.in_(features))

    sess = db.session()
    try:
        q = sess.query(t.c.MarineReportingUnit).filter(*conditions).distinct()
        mrus = sorted([row[0] for row in q if row[0]])
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(mrus)


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_country_a10(context):
    """Country vocabulary for Article 10 2024"""
    t = sql2024.t_ART10_Targets_Target

    sess = db.session()
    try:
        res = sess.query(t.c.CountryCode).distinct().order_by(t.c.CountryCode)
        countries = [row[0] for row in res if row[0]]
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(countries)


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_country_a18(context):
    """Country vocabulary for Article 18 2024"""
    t = sql2024.t_ART18_Measures

    sess = db.session()
    try:
        res = sess.query(t.c.CountryCode)\
            .distinct().order_by(t.c.CountryCode)
        countries = [row[0] for row in res if row[0]]
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(countries)


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_ges_component_a10(context):
    """GES Component vocabulary for Article 10 2024"""
    parent = context

    if not hasattr(context, 'mapper_class'):
        parent = context.context

    countries = parent.data.get('member_states', [])

    t = sql2024.t_ART10_Targets_Target

    conditions = []

    if countries:
        conditions.append(t.c.CountryCode.in_(countries))

    sess = db.session()
    try:
        q = sess.query(t.c.GEScomponent).filter(*conditions).distinct()
        all_components = set()

        for row in q:
            if row[0]:
                for comp in row[0].split(';'):
                    comp = comp.strip()
                    if comp:
                        all_components.add(comp)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(all_components)


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_feature_a10(context):
    """Feature vocabulary for Article 10 2024"""
    parent = context
    if not hasattr(parent, 'mapper_class'):
        parent = context.context

    countries = parent.data.get('member_states', [])
    ges_components = context.data.get('ges_component', [])

    t = sql2024.t_ART10_Targets_Target

    conditions = []

    if countries:
        conditions.append(t.c.CountryCode.in_(countries))

    if ges_components:
        or_conditions = [
            t.c.GEScomponent.like(like_pattern(gc))
            for gc in ges_components
        ]
        conditions.append(or_(*or_conditions))

    sess = db.session()
    try:
        q = sess.query(t.c.Feature).filter(*conditions).distinct()
        all_features = set()

        for row in q:
            if row[0]:
                for feat in row[0].split(';'):
                    feat = feat.strip()
                    if feat:
                        all_features.add(feat)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(sorted(all_features))


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_marine_reporting_unit_a10(context):
    """Marine Reporting Unit vocabulary for Article 10 2024"""
    if hasattr(context, 'subform'):
        context = context.subform

    data = context.get_flattened_data(context)

    countries = data.get('member_states', [])
    ges_components = data.get('ges_component', [])
    features = data.get('feature', [])

    t = sql2024.t_V_ART10_Targets_2024

    conditions = []

    if countries:
        conditions.append(t.c.CountryCode.in_(countries))

    if ges_components:
        conditions.append(t.c.GEScomponent.in_(ges_components))

    if features:
        conditions.append(t.c.Feature.in_(features))

    sess = db.session()
    try:
        q = sess.query(t.c.MarineReportingUnit).filter(*conditions).distinct()
        mrus = sorted([row[0] for row in q if row[0]])
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(mrus)


# Article 19.3 - 2024 Indicators vocabularies

@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_country_a19_ind(context):
    """Country vocabulary for Article 19.3 Indicators 2024"""
    t = sql2024.t_Indicators_IndicatorAssessment

    sess = db.session()
    try:
        res = sess.query(t.c.CountryCode)\
            .distinct().order_by(t.c.CountryCode)
        countries = [row[0] for row in res if row[0]]
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(countries)


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_ges_component_a19_ind(context):
    """GES Component vocabulary for Article 19.3 Indicators 2024"""
    parent = context

    if not hasattr(context, 'mapper_class'):
        parent = context.context

    countries = parent.data.get('member_states', [])

    t = sql2024.t_Indicators_Feature

    conditions = []

    if countries:
        conditions.append(t.c.CountryCode.in_(countries))

    sess = db.session()
    try:
        q = sess.query(t.c.GEScomponent).filter(*conditions).distinct()
        all_components = set()

        for row in q:
            if row[0]:
                for comp in row[0].replace('; ', ';').split(';'):
                    comp = comp.strip()
                    if comp:
                        all_components.add(comp)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(sorted(all_components))


@provider(IVocabularyFactory)
@db.use_db_session('2024')
def a2024_feature_a19_ind(context):
    """Feature vocabulary for Article 19.3 Indicators 2024"""
    parent = context

    if not hasattr(context, 'mapper_class'):
        parent = context.context

    data = context.get_flattened_data(context)

    countries = data.get('member_states', [])
    ges_components = data.get('ges_component', [])

    t = sql2024.t_Indicators_Feature

    conditions = []

    if countries:
        conditions.append(t.c.CountryCode.in_(countries))

    if ges_components:
        or_conditions = [
            t.c.GEScomponent.like(like_pattern(gc))
            for gc in ges_components
        ]
        conditions.append(or_(*or_conditions))

    sess = db.session()
    try:
        q = sess.query(t.c.Feature).filter(*conditions).distinct()
        all_features = set()

        for row in q:
            if row[0]:
                for feat in row[0].replace('; ', ';').split(';'):
                    feat = feat.strip()
                    if feat:
                        all_features.add(feat)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return vocab_from_values([])

    return vocab_from_values(sorted(all_features))
