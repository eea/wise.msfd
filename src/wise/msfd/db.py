# pylint: skip-file
"""db.py"""

from __future__ import absolute_import
from __future__ import print_function
import logging
import os
import threading
import unicodedata

from collections import defaultdict

from sqlalchemy import create_engine, func, and_, or_, text
from sqlalchemy.orm import scoped_session, sessionmaker
from sqlalchemy.orm.relationships import RelationshipProperty
from zope.sqlalchemy import register

from wise.msfd.cache import cache
import six
from six.moves import zip
from . import sql, sql2018
from .utils import db_result_key, group_query

MSFD_DATABASE_IS_TIMED_OUT = "MSFD database is timed out"


env = os.environ.get
CRESTEDDUCK_HOST = env('CRESTEDDUCK_HOST', '')
CRESTEDDUCK_DOMAIN = env('CRESTEDDUCK_DOMAIN', '')
CRESTEDDUCK_USER = env('CRESTEDDUCK_USER', '')
CRESTEDDUCK_PASSWORD = env('CRESTEDDUCK_PASSWORD', '')
DSN = env('MSFDURI', '')
USE_MOCKSESSION = env('USE_MOCKSESSION', False)
DBS = {
    '2012': env('MSFD_db_default', 'MarineDB_public'),
    '2018': env('MSFD_db_2018', 'MSFD2018_public'),  # has all needed views
    '2024': env('MSFD_db_2024', 'MSFD2024_public')
    # MSFD2018_sandbox_25102018
    # MSFD2018_production_v2
}

# DBS = {
#     'session': env('MSFD_db_default', 'MarineDB'),
#     'session_2018': env('MSFD_db_2018', 'MSFD2018_sandbox')
# }

USE_DB = 'USE {}'

threadlocals = threading.local()

logger = logging.getLogger('wise.msfd')


class MockQuery(list):
    """ Mock query object """

    @staticmethod
    def count():
        return 0

    def filter(self, *args, **kwargs):
        """filter"""
        return self

    def join(self, *args, **kwargs):
        """join"""
        return self

    def distinct(self):
        """distinct"""
        return self

    def order_by(self, *args, **kwargs):
        """order_by"""
        return self


class MockSession(object):
    """ Our code is dependent on the MSFD database availability
        This session is used when the MSFD database is offline
    """

    def __init__(self):
        self._query = MockQuery()
        self.dirty = []

    def flush(self):
        """flush"""
        pass

    # This is used to mimic the session.query call
    def query(self, *args, **kwargs):
        """query"""
        return self._query


def session():
    """session"""
    if USE_MOCKSESSION:
        print("Using MockSession()")

        return MockSession()

    session_name = getattr(threadlocals, 'session_name')

    if not session_name:
        raise ValueError("Please provide a session name for DB.")

    # print "Using session", session_name, DSN
    # print "DBS", DBS

    if hasattr(threadlocals, session_name):
        return getattr(threadlocals, session_name)

    try:
        # import pdb; pdb.set_trace()
        _session = _make_session_crestedduck(DBS[session_name])
        # Connectivity check: force a real connection and confirm the DB is
        # reachable so we can fall back to MockSession if the server is down.
        # The DB context itself is now guaranteed by the DSN (database included
        # in the connection string) in _make_session_crestedduck; this USE is
        # just a ping.
        _session.execute(USE_DB.format(DBS[session_name]))
        print("Session HOST: ", CRESTEDDUCK_HOST)
        print("Session DBS:  ", DBS[session_name])
    except Exception:
        # import pdb; pdb.set_trace()
        # TODO this is a temporary solution
        # Is it possible to switch back to MSFD database when it is online
        # without restarting?
        print("Unable to connect to: ", CRESTEDDUCK_HOST, session_name)
        print("Using MockSession()")

        return MockSession()

    _session.rollback()
    setattr(threadlocals, session_name, _session)

    return _session


def reset_session(session_name=None):
    """Invalidate cached session, forcing recreation on next use."""
    if session_name is None:
        session_name = getattr(threadlocals, 'session_name', None)
    if session_name and hasattr(threadlocals, session_name):
        old_session = getattr(threadlocals, session_name)
        try:
            old_session.rollback()
            old_session.close()
        except Exception:
            pass
        delattr(threadlocals, session_name)


def switch_session(func):
    """ Decorator to save the session name and switch back after function runs
    """

    def inner(*args, **kwargs):
        saved_session = getattr(threadlocals, 'session_name', None)

        res = func(*args, **kwargs)

        threadlocals.session_name = saved_session

        return res

    return inner


def use_db_session(session_name):
    """ A decorator factory that will switch the session based on provided name
    """

    def wrapped(func):
        """ Decorator to save the session name and switch back after function runs
        """

        def inner(*args, **kwargs):
            saved_session = getattr(threadlocals, 'session_name', None)
            threadlocals.session_name = session_name

            try:
                return func(*args, **kwargs)
            except Exception:
                try:
                    sess = getattr(threadlocals, session_name, None)
                    if sess and not isinstance(sess, MockSession):
                        sess.rollback()
                except Exception:
                    pass
                raise
            finally:
                threadlocals.session_name = saved_session

        return inner

    return wrapped


def _make_session(dsn):
    """_make_session"""
    print("#USING onager")
    engine = create_engine(dsn,  # , encoding="utf8"
                           pool_recycle=1800,
                           pool_pre_ping=True,
                           connect_args={'timeout': 60}
                           )
    Session = scoped_session(sessionmaker(bind=engine))
    Session.expire_on_commit = False
    register(Session, keep_session=True)

    return Session()


def _make_session_crestedduck(db_name=None):
    print("#USING crestedduck")

    dsn = ("mssql+pymssql://{}\\{}:{}@{}:1433".format(
        CRESTEDDUCK_DOMAIN,
        CRESTEDDUCK_USER,
        CRESTEDDUCK_PASSWORD,
        CRESTEDDUCK_HOST)
    )

    # Append the database to the DSN so every new physical connection (initial
    # connect, pool_recycle, pool_pre_ping reconnect) opens in the correct
    # database. Without this, recycled/reconnected connections land in the
    # login's default DB and queries fail with SQL error 208 "Invalid object
    # name" (e.g. 2012 tables like MSFD10_Targets / MSFD10_Imports).
    if db_name:
        dsn = dsn + '/' + db_name

    # Create SQLAlchemy engine
    engine = create_engine(
        dsn,
        pool_recycle=1800,
        pool_pre_ping=True,
        connect_args={'timeout': 60}
    )

    Session = scoped_session(sessionmaker(bind=engine))
    Session.expire_on_commit = False
    register(Session, keep_session=True)

    # Return the session
    session = Session()

    return session


@cache(db_result_key)
def get_unique_from_table(table, column):
    """ Retrieves unique values for a column table
    """
    col = getattr(table.c, column)

    sess = session()
    try:
        res = sess.query(col)\
            .filter(and_(col != '', col != None))\
            .distinct()\
            .order_by(col)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    return sorted([x[0] for x in res])


@cache(db_result_key)
def get_unique_from_mapper(mapper_class, column, *conditions, **kwargs):
    """ Retrieves unique values for a mapper class
    """
    raw = kwargs.pop('raw', False)
    col = getattr(mapper_class, column)

    sess = session()
    try:
        res = sess.query(col)\
            .filter(*conditions)\
            .distinct()\
            .order_by(col)

        res_unicode = [six.text_type(x[0]).strip() for x in res]
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    if raw:
        return res

    return res_unicode


# @cache(db_result_key)
def get_unique_from_mapper_join(
        mapper_class,
        column,
        klass_join,
        order_field,
        *conditions,
        **kwargs):
    """ Retrieves unique values for a mapper class
    """
    page = kwargs.get('page', 0)
    col = getattr(mapper_class, column)

    sess = session()
    try:
        q = sess.query(col).join(klass_join).filter(
            *conditions
        ).order_by(order_field)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    total = q.count()
    item = q.offset(page).limit(1).first()

    return [total, item]


@cache(db_result_key)
def get_all_columns_from_mapper(mapper_class, column, *conditions, **kw):
    """ Retrieves all columns for a mapper class
    """
    col = getattr(mapper_class, column)

    sess = session()
    try:
        res = sess.query(mapper_class).filter(*conditions).order_by(col)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    return_value = [x for x in res]

    return return_value


def get_marine_unit_ids(**data):
    """ Return a list of available MarineUnitIDs for the query
    """
    table = sql.t_MSFD4_GegraphicalAreasID
    col = table.c.MarineUnitID

    sess = session()

    conditions = []

    if 'member_states' in data:
        conditions.append(table.c.MemberState.in_(data['member_states']))

    if 'marine_unit_ids' in data:
        return len(data['marine_unit_ids']), data['marine_unit_ids']

    # This condition was commented, but it should be active
    # we need to filter by regions
    if 'region_subregions' in data:
        conditions.append(table.c.RegionSubRegions.in_(
            data['region_subregions']))

    if 'area_types' in data and data['area_types']:
        conditions.append(table.c.AreaType.in_(data['area_types']))

    try:
        query = sess.query(col).filter(
            *conditions
            # table.c.RegionSubRegions.in_(data['region_subregions']),
            # table.c.AreaType.in_(data['area_types']),
        )
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    l = sorted([x[0] for x in query])

    return (query.count(), l)


# def group(l, p):
#     res = defaultdict(list)
#
#     for row in l:
#         pass
#
#     return l


# @cache(db_result_key)
def _collapsed_columns(mapper_class, collapses):
    """Return the mapper columns that are not part of the collapsed fields"""

    blacklist = []

    for d in collapses:
        for k, v in d.items():
            blacklist.append(k)
            blacklist.extend(v)

    cols = []

    for name, var in vars(mapper_class).items():
        if name in blacklist:
            continue

        if name.startswith('_'):
            continue

        if getattr(var, 'primary_key', False) is True:
            continue

        prop = var.property

        if isinstance(prop, RelationshipProperty):
            continue

        cols.append(name)

    return cols


def _collapsed_extra_data(sess, mapper_class, collapses,
                          collapse_conditions):
    """Return the collapsed extra data, or None on database errors"""

    extra_data = {}

    try:
        for d in collapses:
            for k, cs in d.items():
                cols = [k] + cs
                c_cols = [getattr(mapper_class, c) for c in cols]
                q = sess.query(*c_cols).filter(*collapse_conditions)
                extra_data[k] = group_query(q, k)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return None

    return extra_data


def get_collapsed_item(mapper_class, klass_join, order_field, collapses,
                       *conditions, **kwargs):
    """ Group items
    """
    page = kwargs.get('page', 0)
    mc_join_cols = kwargs.get('mc_join_cols', [])
    sess = session()

    order_field = getattr(mapper_class, order_field)
    cols = _collapsed_columns(mapper_class, collapses)

    mapped_cols_join = [getattr(klass_join, n) for n in mc_join_cols]
    mapped_cols = [getattr(mapper_class, n) for n in cols]
    all_cols = mapped_cols + mapped_cols_join

    try:
        q = sess.query(*all_cols).join(klass_join).filter(*
                                                          conditions).distinct()
        all_items = q.all()
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    total = len(all_items)
    item_values = all_items[page]
    # print("Item values", item_values)
    # item = q.offset(page).limit(1).first()
    # total = q.count()

    collapse_conditions = [mc == v for mc, v in zip(mapped_cols, item_values)]
    # item = mapper_class(**{c: v for c, v in zip(cols, item_values)})
    item = item_values

    extra_data = _collapsed_extra_data(
        sess, mapper_class, collapses, collapse_conditions)

    if extra_data is None:
        return []

    return [total, item, extra_data]


# @cache(db_result_key)
def get_item_by_conditions(mapper_class, order_field, *conditions, **kwargs):
    """Paged retrieval of items based on conditions
        Use for mapper class
    """
    page = kwargs.get('page', 0)
    sess = session()
    order_field = getattr(mapper_class, order_field)

    if kwargs.get('reverse', False) is True:
        order_field = order_field.desc()

    try:
        q = sess.query(mapper_class).filter(
            *conditions
        ).order_by(order_field)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    total = q.count()
    # Laci disabled: sometimes gives unpredictable result,
    # might be the first() which brokes it?
    # item = q.offset(page).limit(1).first()
    if not total:
        return [0, {}]

    item = q[page]

    return [total, item]


def get_item_by_conditions_table(table, order_field, *conditions, **kwargs):
    """Paged retrieval of items based on conditions
        Used for table
    """
    page = kwargs.get('page', 0)
    sess = session()
    order_field = getattr(table.c, order_field)

    if kwargs.get('reverse', False) is True:
        order_field = order_field.desc()

    try:
        q = sess.query(table).filter(
            *conditions
        ).order_by(order_field)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    total = q.count()
    # Laci disabled: sometimes gives unpredictable result,
    # might be the first() which brokes it?
    # item = q.offset(page).limit(1).first()
    if not total:
        return [0, {}]

    item = q[page]

    return [total, item]


# @cache(db_result_key)
def get_item_by_conditions_joined(
        mapper_class,
        klass_join,
        order_field,
        *conditions,
        **kwargs):
    """get_item_by_conditions_joined"""
    # Paged retrieval of items based on conditions with joining two tables
    page = kwargs.get('page', 0)
    sess = session()
    order_field = getattr(mapper_class, order_field)
    try:
        q = sess.query(mapper_class).join(klass_join).filter(
            *conditions
        ).order_by(order_field)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    total = q.count()
    item = q.offset(page).limit(1).first()

    return [total, item]


def get_item_by_conditions_art_6(
        columns,
        klass_join,
        order_field,
        *conditions,
        **kwargs):
    """get_item_by_conditions_art_6"""
    # Paged retrieval of items based on conditions with joining two tables
    page = kwargs.get('page', 0)
    r_codes = kwargs.get('r_codes', [])
    sess = session()
    try:
        q = sess.query(*columns).join(klass_join).filter(
            *conditions
        ).order_by(order_field)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    q = [x for x in q]

    filtered_coops = []

    for row in q:
        row_is_needed = False

        try:
            row_is_needed = any(region in unicodedata.normalize(
                'NFKD', row.RegionsSubRegions).encode('ASCII', 'ignore')
                for region in r_codes)
        except TypeError:
            row_is_needed = any(region in row.RegionsSubRegions
                                for region in r_codes)

        if row_is_needed:

            filtered_coops.append(row)

    # item = q.offset(page).limit(1).first()
    item = filtered_coops[page]
    total = len(filtered_coops)

    return [total, item]


# @cache(db_result_key)
def get_table_records(columns, *conditions, **kwargs):
    """get_table_records"""
    order_by = kwargs.get('order_by')
    sess = session()
    try:
        q = sess.query(*columns).filter(*conditions)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    if order_by:
        q = q.order_by(order_by)

    total = q.count()

    return total, q


@cache(db_result_key)
def get_available_marine_unit_ids(marine_unit_ids, klass):
    """ Returns a list of which muid is available, of the ones provided
    """
    sess = session()
    try:
        q = sess.query(klass.MarineUnitID).filter(
            klass.MarineUnitID.in_(marine_unit_ids)
        ).order_by(klass.MarineUnitID).distinct()
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    q = [x for x in q]
    total = len(q)

    return [total, q]


def count_items(primary, *conditions):
    """ Return number of records found with conditions
    """

    sess = session()
    fc = func.count(primary)
    try:
        count = sess.query(fc).filter(*conditions)[0][0]
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    return count


@cache(db_result_key)
@use_db_session('2012')
def get_marine_unit_id_names(marine_unit_ids):
    """ Returns tuples of (id, label) based on the marine_unit_ids
    """

    sess = session()
    t = sql.t_MSFD4_GegraphicalAreasID

    try:
        q = sess.query(t.c.MarineUnitID, t.c.MarineUnits_ReportingAreas)\
            .filter(t.c.MarineUnitID.in_(marine_unit_ids))\
            .order_by(t.c.MarineUnits_ReportingAreas)\
            .distinct()
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    q = [x for x in q]
    total = len(q)

    return [total, q]


# @cache(db_result_key)
def get_related_record(klass, column, rel_id):
    """get_related_record"""
    sess = session()

    try:
        q = sess.query(klass).filter(
            getattr(klass, column) == rel_id
        )
        item = q.first()
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    return [q.count(), item]


# @cache(db_result_key)
def get_related_record_join(klass, klass_join, column, rel_id):
    """get_related_record_join"""
    sess = session()
    try:
        q = sess.query(klass).join(klass_join).filter(
            getattr(klass_join, column) == rel_id
        )
        item = q.first()
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return [0, {}]

    return [q.count(), item]


@cache(db_result_key)
def get_all_records(mapper, *conditions, **kw):
    """get_all_records"""
    sess = session()

    try:
        if isinstance(mapper, (list, tuple)):
            q = sess.query(*mapper).filter(*conditions)
        else:
            q = sess.query(mapper).filter(*conditions)

        if 'order_by' in kw:
            order_by = kw.pop('order_by')
            q = q.order_by(order_by)

        q = [x for x in q]
        count = len(q)

    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return [0, []]

    return [count, q]


@cache(db_result_key)
def get_all_specific_columns(columns, *conditions, **kw):
    """get_all_specific_columns"""
    sess = session()
    try:
        q = sess.query(*columns).filter(*conditions).distinct()
        q = [x for x in q]
        count = len(q)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return [0, []]

    return [count, q]


@cache(db_result_key)
def get_all_records_ordered(table, order_cols, *conditions):
    """get_all_records_ordered"""
    sess = session()

    order_by_mru = (hasattr(table.c, 'MarineReportingUnit')
                    and [table.c.MarineReportingUnit] or [])

    order_by = order_by_mru + [getattr(table.c, c)for c in order_cols]

    try:
        q = sess.query(table).filter(*conditions).\
            order_by(*order_by).distinct()
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    # print q
    q = [x for x in q]
    count = len(q)

    return [count, q]


@cache(db_result_key)
def get_all_records_distinct_ordered(table, order_col, exclude, *conditions):
    """get_all_records_distinct_ordered"""
    sess = session()

    col = getattr(table.c, order_col)
    needed = set(table.columns.keys()) - set(exclude)
    col_needed = [getattr(table.c, c) for c in needed]

    try:
        # asd = sess.query(table).with_entities(*col_needed).distinct()

        q = sess.query(table).filter(*conditions).\
            order_by(table.c.MarineReportingUnit, col)

        q_unique = q.with_entities(*col_needed).distinct()
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    q_unique = [x for x in q_unique]

    exclude_data = {}

    for field in exclude:
        exclude_data[field] = ','.join(set([getattr(x, field) for x in q]))

    return [exclude_data, q_unique]


@cache(db_result_key)
def get_all_records_outerjoin(mapper_class, klass_join, *conditions, **kw):
    """get_all_records_outerjoin"""
    sess = session()
    try:
        res = sess.query(mapper_class).outerjoin(
            klass_join).filter(*conditions)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    res = [x for x in res]
    count = len(res)

    return [count, res]


@cache(db_result_key)
def get_all_records_join(columns, klass_join, *conditions, **kw):
    """get_all_records_join"""
    sess = session()
    try:
        q = sess.query(*columns).join(klass_join).filter(*conditions)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    q = [x for x in q]
    count = len(q)

    return [count, q]


def compliance_art8_join(columns, mc_join1, mc_join2, *conditions):
    """compliance_art8_join"""
    sess = session()
    try:
        q = sess.query(*columns).outerjoin(mc_join1).outerjoin(mc_join2).filter(
            *conditions
        )
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    q = [x for x in q]
    count = len(q)

    return [count, q]


@cache(db_result_key)
def latest_import_ids_2018():
    """latest_import_ids_2018"""
    mc = sql2018.ReportedInformation
    mc_v = sql2018.t_V_ReportedInformation

    # condition removed because Latvia does not have any envelopeStatus
    # with 'End' value
    conditions = [
        # mc_v.c.EnvelopeStatus == 'End'
    ]

    sess = session()
    try:
        res = sess.query(mc).join(mc_v, mc.Id == mc_v.c.Id).filter(*conditions)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    groups = defaultdict(int)

    for row in res:
        country_code = row.CountryCode
        schema = row.Schema
        rowid = row.Id
        k = (country_code, schema)

        if rowid >= groups[k]:
            groups[k] = rowid

    latest_ids = [v for _k, v in groups.items()]

    return latest_ids


@cache(db_result_key)
def get_competent_auth_data(*conditions, **kw):
    """get_competent_auth_data"""
    mc = sql.t_MS_CompetentAuthorities
    sess = session()
    try:
        query = sess.query(mc).filter(*conditions).order_by(mc.c.C_CD)
        data = [x for x in query]
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    filtered_data = []
    last_rep_dates = {}

    # get the last reported date for each country
    for row in data:
        country = row.C_CD
        rep_date = row.ReportingDate

        # we do not have a max rep date yet so insert it
        if country not in last_rep_dates:
            last_rep_dates[country] = rep_date
            continue

        # update the reported date for the country if we have a newer rep date
        if rep_date > last_rep_dates[country]:
            last_rep_dates[country] = rep_date

    # filter the data
    for row in data:
        country = row.C_CD
        rep_date = row.ReportingDate

        if last_rep_dates[country] == rep_date:
            filtered_data.append(row)

    cnt = len(filtered_data)

    return cnt, filtered_data


# MSFD Search article 11 2020 specific queries
@use_db_session('2018')
def get_a11_regions_countries():
    """get_a11_regions_countries"""
    try:
        t = sql2018.ART11ProgrammesMonitoringProgrammeMarineReportingUnit
        mp = sql2018.ART11ProgrammesMonitoringProgramme
        t_mru = sql2018.MarineReportingUnit
        rep = sql2018.ReportedInformation

        columns = [
            # t.MarineReportingUnit,
            t.IdMonitoringProgramme,
            t_mru.Region,
            t_mru.CountryCode,
            mp.ProgrammeCode,
        ]

        sess = session()

        try:
            q = sess.query(*columns) \
                .join(mp, mp.Id == t.IdMonitoringProgramme) \
                .join(rep, rep.Id == mp.IdReportedInformation) \
                .join(t_mru,
                      and_(t.MarineReportingUnit == t_mru.MarineReportingUnitId,
                           rep.CountryCode == t_mru.CountryCode)) \
                .distinct()
        except Exception:
            sess.rollback()
            logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
            return []

        res = [x for x in q]

    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    return res


A11_REGIONS_COUNTRIES = get_a11_regions_countries()


@use_db_session('2018')
def get_a11_descr_prog_code():
    """get_a11_descr_prog_code"""
    strat = sql2018.ART11StrategiesMonitoringStrategy
    strat_mp = sql2018.ART11StrategiesMonitoringStrategyMonitoringProgramme

    sess = session()
    columns = [strat.Descriptor, strat_mp.MonitoringProgrammes]
    try:
        q = sess.query(*columns).join(strat_mp)
        res = [x for x in q]
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    return res


A11_DESCR_PROG_CODES = get_a11_descr_prog_code()


@use_db_session('2018')
def get_all_data_from_view_Art8(country_code):
    """get_all_data_from_view_Art8"""
    sess = session()
    t = sql2018.t_V_ART8_GES_2018

    conditions = [
        t.c.CountryCode == country_code
    ]

    # Handle the case of Romania that submitted duplicate data,
    # where Element is empty, but Criteria has data
    if country_code != 'RO':
        conditions.append(
            or_(t.c.Element.isnot(None),
                t.c.Criteria.isnot(None))
        )
    else:
        conditions.append(
            t.c.Element.isnot(None)
        )

    # groupby IndicatorCode
    try:
        q = sess\
            .query(t)\
            .filter(*conditions)\
            .distinct()
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return []

    out = [x for x in q]

    return out


@use_db_session('2018')
def get_all_data_from_view_Art9(country_code):
    """get_all_data_from_view_Art9"""
    t = sql2018.t_V_ART9_GES_2018

    conditions = [
        t.c.CountryCode == country_code
    ]

    _, q = get_all_records_ordered(
        t,
        ('GESComponent', ),
        *conditions
    )

    out = [x for x in q]

    return out


@use_db_session('2018')
def get_all_data_from_view_Art10(country_code):
    """get_all_data_from_view_Art10"""
    t = sql2018.t_V_ART10_Targets_2018

    conditions = [t.c.CountryCode == country_code]

    _, res = get_all_records_ordered(
        t,
        (),
        *conditions
    )

    out = [x for x in res]

    return out


@use_db_session('2018')
def get_all_data_from_view_art11(country_code):
    """get_all_data_from_view_art11"""
    t = sql2018.t_V_ART11_Strategies_Programmes_2020

    conditions = [
        t.c.CountryCode == country_code
    ]

    _, q = get_all_records_ordered(
        t,
        (),
        *conditions
    )

    res = [x for x in q]

    return res


@use_db_session('2018')
def get_all_data_from_view_art13(country_code):
    """get_all_data_from_view_art13"""
    t = sql2018.t_V_ART13_Measures_2022

    conditions = [
        t.c.CountryCode == country_code
    ]

    try:
        _, q = get_all_records_ordered(
            t,
            (),
            *conditions
        )

        res = [x for x in q]
    except Exception:
        return []

    return res


@use_db_session('2018')
def get_all_data_from_view_art14(country_code):
    """get_all_data_from_view_art14"""
    t = sql2018.t_V_ART14_Exceptions_2022

    conditions = [
        t.c.CountryCode == country_code
    ]

    try:
        _, q = get_all_records(
            t,
            *conditions
        )

        res = [x for x in q]
    except Exception:
        return []

    return res


@use_db_session('2018')
def is_art8_report_available_2018(region, country_code, descriptor):
    """is_art8_report_available_2018"""
    mapper = sql2018.t_V_ART8_GES_2018
    sess = session()

    conditions = [
        mapper.c.Region == region.upper(),
        mapper.c.CountryCode == country_code.upper(),
        mapper.c.GESComponent == descriptor.upper()
    ]

    try:
        q = sess.query(mapper).filter(*conditions).limit(1)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return False

    return q.count() > 0


@use_db_session('2018')
def is_art9_report_available_2018(region, country_code, descriptor):
    """is_art9_report_available_2018"""
    mapper = sql2018.t_V_ART8_GES_2018
    sess = session()

    conditions = [
        or_(mapper.c.Region == region.upper(),
            mapper.c.Region == None),
        mapper.c.CountryCode == country_code.upper(),
        mapper.c.GESComponent == descriptor.upper()
    ]

    try:
        q = sess.query(mapper).filter(*conditions).limit(1)
    except Exception:
        sess.rollback()
        logger.exception(MSFD_DATABASE_IS_TIMED_OUT)
        return False

    return q.count() > 0
