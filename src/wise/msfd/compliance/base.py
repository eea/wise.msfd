# pylint: skip-file
from __future__ import absolute_import
import logging
from collections import namedtuple
from datetime import datetime, timezone

import lxml.etree
from sqlalchemy.orm import aliased
from zope.component import getMultiAdapter
from zope.dottedname.resolve import resolve
from zope.interface import implementer

from Acquisition import aq_inner
from wise.msfd.cache import cache
from plone.api import user
from plone.api.content import get_state
from plone.api.portal import get_tool
from plone.api.user import get_roles
from plone.intelligenttext.transforms import convertHtmlToWebIntelligentPlainText

from plone.memoize import ram
from plone.memoize.view import memoize
from Products.CMFCore.utils import getToolByName
from Products.Five.browser import BrowserView
from wise.msfd import db, sql, sql2018, sql2024
from wise.msfd.base import BasePublicPage
from wise.msfd.compliance.scoring import Score  # , compute_score
from wise.msfd.compliance.utils import (get_assessors, ordered_regions_sortkey,
                                        fix_gescomp_2024)
from wise.msfd.compliance.vocabulary import ASSESSED_ARTICLES  # , REGIONS
from wise.msfd.gescomponents import (get_all_descriptors, get_descriptor,
                                     get_features, get_marine_units,
                                     sorted_criterions)
from wise.msfd.translation.interfaces import ITranslationContext
from wise.msfd.utils import (Tab, _parse_files_in_location, current_date,
                             fixedorder_sortkey, natural_sort_key,
                             row_to_dict, timeit)

from . import interfaces
from .interfaces import ICountryDescriptorsFolder

# from time import time


logger = logging.getLogger('wise.msfd')
edw_logger = logging.getLogger('edw.logger')
edw_logger.setLevel('WARNING')


QUESTION_DISPLAY_IDS = {
    "Ad16G": "Ad16H",
    "Ad17G": "Ad17H",
    "Ad18G": "Ad18H",
    "Ad19H": "Ad19I",
    "Ad20H": "Ad20I",
    "Ad21I": "Ad21J",
    "Ad22I": "Ad22J",
    "Ad23J": "Ad23K",
    "Ad24J": "Ad24K",
}


def get_question_display_id(question_id):
    """ the question_id for some questions were changed and we cannot just change
        the question_id as it is used to store the data
        use this only to display a different question_id for the question """

    return QUESTION_DISPLAY_IDS.get(question_id, question_id)


STATUS_ORDER = ("not_started", "in_work", "in_draft_review_tl",
                "in_draft_review", "in_draft_review_com",
                "in_final_review_tl", "in_final_review",
                "in_final_review_com", "approved")

STATUS_COLORS = {
    "approved": "success",
    "not_started": "default",
    "in_work": "danger",
    "in_draft_review_tl": "danger",
    "in_draft_review": "warning",
    "in_draft_review_com": "warning-2",
    "in_final_review_tl": "danger",
    "in_final_review": "primary",
    "in_final_review_com": "success-2",
    "final": "success",
    "draft": "primary",
}

PROCESS_STATUS_COLORS = {
    "notstarted": "default",
    "phase1": "warning",
    "phase2": "primary",
    "phase3": "success",
    # national summary
    "draft": "primary",
    "final": "success",
}

MAIN_FORMS = [Tab(*x) for x in [
    # view name, (title, explanation)
    ('@@landingpage',
     'compliance-start',    # section name
     'Assessment Module',
     'Start Page',
     '',
     '',
     lambda view: True,
     ),
    ('national-descriptors-assessments/@@nat-desc-start',
     'national-descriptors',
     'Descriptor - national',
     'Member states reports and Commission assessments',
     '',
     '',
     lambda view: True,
     ),
    ('regional-descriptors-assessments/@@reg-desc-start',
     'regional-descriptors',
     'Descriptor - regional',
     'Member states reports and Commission assessments',
     '',
     '',
     lambda view: True,
     ),
    ('national-summaries/@@nat-summary-start',
     'national-summaries',
     'Summary - national',
     'Overview for a Member state',
     '',
     '',
     lambda view: True,
     ),
    ('regional-summaries/@@reg-summary-start',
     'regional-summaries',
     'Summary - regional',
     'Overview for all Member states in a region',
     '',
     '',
     lambda view: True,
     ),

    ('help',
     'help-section',
     '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-question-circle-fill" viewBox="0 0 16 16"> <path d="M16 8A8 8 0 1 1 0 8a8 8 0 0 1 16 0M5.496 6.033h.825c.138 0 .248-.113.266-.25.09-.656.54-1.134 1.342-1.134.686 0 1.314.343 1.314 1.168 0 .635-.374.927-.965 1.371-.673.489-1.206 1.06-1.168 1.987l.003.217a.25.25 0 0 0 .25.246h.811a.25.25 0 0 0 .25-.25v-.105c0-.718.273-.927 1.01-1.486.609-.463 1.244-.977 1.244-2.056 0-1.511-1.276-2.241-2.673-2.241-1.267 0-2.655.59-2.75 2.286a.237.237 0 0 0 .241.247m2.325 6.443c.61 0 1.029-.394 1.029-.927 0-.552-.42-.94-1.029-.94-.584 0-1.009.388-1.009.94 0 .533.425.927 1.01.927z"/></svg>',
     '<span>&nbsp;</span>',
     'manage-users',
     '',
     lambda view: True,
     ),

    ('@@compliance-admin',
     'compliance-admin',
     '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-gear" viewBox="0 0 16 16"> <path d="M8 4.754a3.246 3.246 0 1 0 0 6.492 3.246 3.246 0 0 0 0-6.492M5.754 8a2.246 2.246 0 1 1 4.492 0 2.246 2.246 0 0 1-4.492 0"/> <path d="M9.796 1.343c-.527-1.79-3.065-1.79-3.592 0l-.094.319a.873.873 0 0 1-1.255.52l-.292-.16c-1.64-.892-3.433.902-2.54 2.541l.159.292a.873.873 0 0 1-.52 1.255l-.319.094c-1.79.527-1.79 3.065 0 3.592l.319.094a.873.873 0 0 1 .52 1.255l-.16.292c-.892 1.64.901 3.434 2.541 2.54l.292-.159a.873.873 0 0 1 1.255.52l.094.319c.527 1.79 3.065 1.79 3.592 0l.094-.319a.873.873 0 0 1 1.255-.52l.292.16c1.64.893 3.434-.902 2.54-2.541l-.159-.292a.873.873 0 0 1 .52-1.255l.319-.094c1.79-.527 1.79-3.065 0-3.592l-.319-.094a.873.873 0 0 1-.52-1.255l.16-.292c.893-1.64-.902-3.433-2.541-2.54l-.292.159a.873.873 0 0 1-1.255-.52zm-2.633.283c.246-.835 1.428-.835 1.674 0l.094.319a1.873 1.873 0 0 0 2.693 1.115l.291-.16c.764-.415 1.6.42 1.184 1.185l-.159.292a1.873 1.873 0 0 0 1.116 2.692l.318.094c.835.246.835 1.428 0 1.674l-.319.094a1.873 1.873 0 0 0-1.115 2.693l.16.291c.415.764-.42 1.6-1.185 1.184l-.291-.159a1.873 1.873 0 0 0-2.693 1.116l-.094.318c-.246.835-1.428.835-1.674 0l-.094-.319a1.873 1.873 0 0 0-2.692-1.115l-.292.16c-.764.415-1.6-.42-1.184-1.185l.159-.291A1.873 1.873 0 0 0 1.945 8.93l-.319-.094c-.835-.246-.835-1.428 0-1.674l.319-.094A1.873 1.873 0 0 0 3.06 4.377l-.16-.292c-.415-.764.42-1.6 1.185-1.184l.292.159a1.873 1.873 0 0 0 2.692-1.115z"/> </svg>',
     '<span>&nbsp;</span>',
     'manage-users',
     '',
     lambda view: view.is_search and view.check_permission(
         'wise.msfd: Manage Compliance')
     )
]
]

Target = namedtuple('Target', ['id', 'title', 'definition', 'year'])
DescriptorOption = namedtuple('Descriptor', ['id', 'title', 'is_primary'])


def target_ascii_id(value):
    """ Make a target id safe to be used as a form field name.

    Target codes are used to build the names of the assessment form fields
    (e.g. ``Art10_A10Ad2_<TargetCode>``). z3c.form widget names must be
    ASCII (``IWidget['name']`` and ``IHTMLFormElement['id']`` are
    ASCIILine fields), so any non-ASCII characters (some countries, e.g.
    SE, report target codes with 'å', 'ä', 'ö' characters) have to be
    stripped, otherwise rendering the edit form raises
    ``zope.schema.InvalidValue``.

    The stripping matches the pre-python3 behavior
    (``value.encode('ascii', errors='ignore')``), so previously saved
    assessment data keeps working.
    """
    if not value:
        return value

    return value.encode('ascii', 'ignore').decode('ascii')


def _get_secondary_articles():
    articles = [
        'Art3',
        'Art4',
        'Art7',
        'Art8esa'
    ]

    return articles


def is_row_relevant_for_descriptor(row, descriptor, ok_features,
                                   blacklist_features, ges_comps):
    # Get all rows if targets linked to current descriptor,
    # regardless of whether associated features include relevant
    # features for current descriptor
    if descriptor in ges_comps:
        return True

    ges_comps_2018 = ['D1.1', 'D1.2', 'D1.3', 'D1.4', 'D1.5', 'D1.6']

    # other_ges_comps_2018 = [v for v in ges_comps_2018 if v != descriptor]
    # if ges_comps.intersection(set(other_ges_comps_2018)):
    #     return False
    _feats = []
    if hasattr(row, 'Features'):
        _feats = row.Features
    elif hasattr(row, 'Feature'):
        _feats = row.Feature

    feats = set(_feats.split(','))

    # Get row if one of the features is associated with relevant features
    # for current descriptor
    if feats.intersection(ok_features):
        return True

    # DO NOT get row if has features which is relevant for another descriptor
    if feats.intersection(blacklist_features):
        return False

    # Targets assigned to D1 with OTHER features (relevant to all D1.x or
    # not relevant at all for any descriptor)
    # are also assigned to every D1.x

    if ('D1' in ges_comps
            and not ges_comps.intersection(set(ges_comps_2018))):
        return True

    return False


class Container(object):
    """ A container can render its children forms and views
    """

    def __init__(self, context, request):
        self.context = context
        self.request = request
        self.children = []

    def __call__(self):
        self.update()

        return self.render()

    def update(self):
        # Default no-op: subclasses with children data override this.
        pass

    def render(self):
        lines = []

        for child in self.children:
            lines.append(child())

        # TODO: maybe use a template for this?

        return u'\n'.join(lines)


def report_data_cache_key(func, self, *args, **kwargs):
    _args = args

    if not _args:
        region = getattr(self, 'country_region_code',
                         ''.join(getattr(self, 'regions', '')))

        country = self.country_code
        year = self.year
    else:
        country = _args[0]
        region = _args[1]
        year = _args[2]

    res = '_cache_' + func.__name__ + '_'.join([country, region, year])
    res += current_date()
    res = res.replace('.', '').replace('-', '')

    return res


class SecurityMixin:

    def get_object_by_path(self, path):
        if path.startswith('/'):
            path = path[1:]

        portal = getToolByName(self.context, 'portal_url').getPortalObject()
        _obj = portal.unrestrictedTraverse(path)

        return _obj

    def check_permission(self, permission, context=None):

        tool = get_tool('portal_membership')

        if context is None:
            context = self.context

        return bool(tool.checkPermission(permission, aq_inner(context)))

    @property
    def read_only_access(self):
        can_edit = self.check_permission('wise.msfd: Edit Assessment')

        return not can_edit

    def can_change_process_state(self, context=None):
        return self.check_permission('wise.msfd: Change Process State', context)

    def can_manage(self):
        return self.check_permission('wise.msfd: Manage Compliance')

    def can_view_assessment_data(self, context=None):
        return self.check_permission('wise.msfd: View Assessment Data',
                                     context)

    def can_edit_assessment_data(self, context=None):
        return self.check_permission('wise.msfd: Edit Assessment', context)

    def can_view_edit_assessment_data(self, context=None):
        return self.check_permission('wise.msfd: View Assessment Edit Page',
                                     context)


class BaseComplianceView(BrowserView, BasePublicPage, SecurityMixin):
    """ Base class for compliance views
    """

    tabs_type = 'tab'
    main_forms = MAIN_FORMS
    _translatables = None
    status_colors = STATUS_COLORS
    process_status_colors = PROCESS_STATUS_COLORS
    ARTICLE_ORDER = ('Art9', 'Art8', 'Art10')
    skip_articles = ('Art11', 'Art13', 'Art14', 'Art18')

    def get_articles(self, desc):

        return [desc[a.lower()] for a in self.ARTICLE_ORDER]

    def get_articles_part2(self, desc):
        order = ['art13', 'art14', 'art18']

        return order

    def get_report_year(self, year, article=None):
        report_years = {
            'Art11': {'2012': '2014', '2018': '2020'},
            'Art13': {'2012': '2016', '2018': '2022'},
            'Art14': {'2012': '2016', '2018': '2022'},
            'Art18': {'2012': '2018', '2018': '2024'},
            'Art1314CrossCutting': {'2012': '2016', '2018': '2022'},
            'Art13Completeness': {'2012': '2016', '2018': '2022'},
            'Art14Completeness': {'2012': '2016', '2018': '2022'}
        }

        if not article:
            article = self.article

        if article not in report_years:
            return year

        return report_years.get(article).get(year)

    def get_current_user_roles(self, context=None):
        current_user = user.get_current().getId()
        params = {
            "username": current_user
        }

        if context:
            params['obj'] = context

        roles = get_roles(**params)

        return roles

    def _get_user_group(self, user):
        """ Returns the color according to the role of the user, EC or TL
        """

        try:
            roles = get_roles(username=user, obj=self.context)
        except Exception:
            return 'light'

        if 'Editor' in roles:
            return 'dark'

        return 'light'

    @property
    def can_comment(self):
        return self.check_permission('Add portal content', self.context)

    @property
    def assessor_list(self):
        assessors = get_assessors()

        if not assessors:
            return []

        assessors_list = [x.strip() for x in assessors.split(',')]

        return assessors_list

    @property
    def json_map_url(self):
        return self.root_url() + '/@@json-map'

    _descriptor = None      # can be overriden

    @property
    def colspan(self):
        return 42

    @property
    def country_name(self):
        """ Get country name based on country code

        :return: ex: 'Latvia'
        """

        return self._country_folder.Title()

    # @property
    # def desc_label(self):
    #     """ Get the label(text) for a descriptor
    #
    #     :return: 'D5 Eutrophication'
    #     """
    #
    #     res = self._descriptor_folder.Title()
    #
    #     return res

    @property
    def descriptor_label(self):
        # same as desc_label

        return self._descriptor_folder.Title()

    @property
    @db.use_db_session('2012')
    def regions(self):
        """ Get all regions and subregions for a country

        :return: ['BAL', 'ANS']

        TODO: do we need a 2018 compatible version?
        """

        t = sql.t_MSFD4_GegraphicalAreasID
        count, res = db.get_all_records(
            t,
            t.c.MemberState == self.country_code
        )

        res = [row_to_dict(t, r) for r in res]
        regions = set([x['RegionSubRegions'] for x in res])

        return regions

    @property
    @timeit
    @cache(report_data_cache_key)
    def muids(self):
        """ Get all Marine Units for a country

        :return: ['BAL- LV- AA- 001', 'BAL- LV- AA- 002', ...]
        """

        return get_marine_units(self.country_code,
                                self.country_region_code,
                                self.year)

    def get_parent_by_iface(self, iface):
        for parent in self.request.other['PARENTS']:
            if iface.providedBy(parent):
                return parent

        raise ValueError('Parent not found: {}'.format(iface))

    def root_url(self):
        root = self.get_parent_by_iface(interfaces.IComplianceModuleFolder)

        return root and root.absolute_url() or ''

    @property
    def _article_assessment(self):
        return self.get_parent_by_iface(
            interfaces.INationalDescriptorAssessment
        )

    @property
    def article(self):
        return self._article_assessment.getId().capitalize()

    @property
    def is_primary_article(self):
        """ Check if the assessment has IDescriptorFolder as parent,
            if does not have it means the assessment belongs to
            a "secondary" article (Art 3-4, 7, 8ESA)

        :return: True or False
        """
        iface = interfaces.IDescriptorFolder

        for parent in self.request.other['PARENTS']:
            if iface.providedBy(parent):
                return True

        return False

    def get_secondary_article_folders(self):
        contents = self._country_folder.contentValues()
        filtered_contents = [
            c
            for c in contents
            if c.title in _get_secondary_articles()
        ]

        return sorted(filtered_contents, key=lambda c: c.title)

    @property
    def _descriptor_folder(self):
        return self.get_parent_by_iface(
            interfaces.IDescriptorFolder
        )

    @property
    def descriptor(self):
        if self._descriptor:        # can be bypassed for D1
            return self._descriptor

        return self._descriptor_folder.getId().upper()

    @property
    def _country_folder(self):
        return self.get_parent_by_iface(
            interfaces.ICountryDescriptorsFolder
        )

    @property
    def country_code(self):
        return self._country_folder.getId().upper()

    @property
    def country_title(self):
        return self._country_folder.title

    @property
    def country_date_assessed(self):
        if not hasattr(self._country_folder, 'date_assessed'):
            return None

        return getattr(self._country_folder, 'date_assessed')

    @property
    def _countryregion_folder(self):
        return self.get_parent_by_iface(
            interfaces.INationalRegionDescriptorFolder
        )

    @property
    def country_region_code(self):
        return self._countryregion_folder.getId().upper()

    @property
    def country_region_name(self):
        # return REGIONS[self.country_region_code]

        return self._countryregion_folder.title

    def article_name(self, article=None):
        if not article:
            article = self.article

        art_name = [x[1] for x in ASSESSED_ARTICLES if x[0] == article]

        if art_name:
            return art_name[0]

        return article

    @property       # TODO: memoize
    def descriptor_obj(self):
        return get_descriptor(self.descriptor)

    @property
    def descriptor_title(self):
        return self.descriptor_obj.template_vars['title']

    @property
    def _national_descriptors_folder(self):
        return self.get_parent_by_iface(
            interfaces.INationalDescriptorsFolder
        )

    @property
    def _compliance_folder(self):
        return self.get_parent_by_iface(
            interfaces.IComplianceModuleFolder
        )

    def get_region_folders(self, country_folder=None):
        if not country_folder:
            country_folder = self._country_folder

        region_folders = self.filter_contentvalues_by_iface(
            country_folder, interfaces.INationalRegionDescriptorFolder
        )

        region_folders_sorted = sorted(
            region_folders, key=lambda i: ordered_regions_sortkey(i.id.upper())
        )

        return region_folders_sorted

    def get_descr_folders(self, region_folder):
        contents = self.filter_contentvalues_by_iface(
            region_folder, interfaces.IDescriptorFolder
        )

        # D1 Biodiversity is redundant as assessments are all at finer level
        filtered_contents = [x for x in contents if x.id != 'd1']

        return filtered_contents

    def get_article_folders(self, descr_folder):
        article_folders = self.filter_contentvalues_by_iface(
            descr_folder, interfaces.INationalDescriptorAssessment
        )

        article_folders = [
            art for art in article_folders
            if art.title not in self.skip_articles
        ]

        article_folders = sorted(
            article_folders,
            key=lambda i: fixedorder_sortkey(i.title, self.ARTICLE_ORDER)
        )

        return article_folders

    def filter_contentvalues_by_iface(self, folder, interface):
        res = [
            f for f in folder.contentValues()
            if interface.providedBy(f)
        ]

        return res

    def get_all_wf_states(self, context=None):
        if context is None:
            context = self.context

        wftool = get_tool('portal_workflow')
        wf = wftool.getWorkflowsFor(context)[0]        # assumes one wf

        states = [k for k, v in wf.states.items()]
        states_sorted = sorted(
            states, key=lambda i: fixedorder_sortkey(i, STATUS_ORDER)
        )
        titles = [wf.states[s].title for s in states_sorted]

        return titles

    def _get_current_wf_state(self, context=None):
        if context is None:
            context = self.context

        state = get_state(context)
        wftool = get_tool('portal_workflow')
        wf = wftool.getWorkflowsFor(context)[0]        # assumes one wf
        wf_state = wf.states[state]

        return state, wf_state

    def get_wf_state_id(self, context=None):
        state, wf_state = self._get_current_wf_state(context)
        wf_state_id = wf_state.id or state

        return wf_state_id

    def process_phase(self, context=None):
        state, wf_state = self._get_current_wf_state(context)
        title = wf_state.title.strip() or state

        return state, title

    def get_status_color(self, context=None):
        state, wf_state = self._get_current_wf_state(context)
        wf_state_id = wf_state.id or state

        return self.status_colors.get(wf_state_id, "secondary")

    def get_status(self, context=None):
        state, wf_state = self._get_current_wf_state(context)
        title = wf_state.title.strip() or state

        return title

    # @cache(key=lambda ast: '/'.join(ast.getPhysicalPath()),
    #        dependencies='')
    def has_new_comments(self, assessment):
        """ Returns True/False/None if assessment has new comments.

        True: has new comments
        False: doesn't have new comments
        None: this assessment has never been seen
        """

        token = '-'.join(assessment.getPhysicalPath())
        token = 's-' + token

        last_seen = self.request.cookies.get(token)

        if not last_seen:
            return None

        last_seen = float(last_seen[:10] + '.' + last_seen[10:])
        dt = datetime.fromtimestamp(last_seen, tz=timezone.utc)

        latest_from_folders = []

        for folder_id in ('tl', 'ec'):
            q_folders = assessment[folder_id].contentValues()

            if q_folders:
                # TODO: we rely on ordered folders, not sure if correct
                latest = [
                    folder.contentValues()[-1].modification_date.utcdatetime()

                    for folder in q_folders

                    if folder.contentValues()
                ]
                latest = latest and max(latest) or None
                latest_from_folders.append(latest)

        try:
            latest = latest_from_folders and max(latest_from_folders) or None
        except Exception:
            logger.exception("Error in getting latest seen")
            latest = None

        if not latest:
            return None

        # utcdatetime() returns a naive datetime in UTC; make it aware
        # so it can be compared with dt
        if latest.tzinfo is None:
            latest = latest.replace(tzinfo=timezone.utc)

        return latest > dt

    def get_transitions(self, context=None):
        if not context:
            context = self.context

        wftool = get_tool('portal_workflow')
        transitions = wftool.listActionInfos(object=context)

        return [t for t in transitions if t['allowed']]

    @memoize
    def translate_view(self):
        return getMultiAdapter((self.context, self.request),
                               name="translation-view")

    def translate_value(self, fieldname, value, source_lang):
        is_translatable = fieldname in self.TRANSLATABLES
        v = self.translate_view()

        return v.translate(source_lang=source_lang,
                           value=value,
                           is_translatable=is_translatable)

    @property
    def national_report_art12(self):
        portal_type = 'national_summary'
        code = self.country_code
        obj = self._get_report_art12(portal_type, code)

        return obj

    @property
    def regional_report_art12(self):
        portal_type = 'wise.msfd.regionalsummaryfolder'
        code = self.country_region_code
        obj = self._get_report_art12(portal_type, code)

        return obj

    def _get_report_art12(self, portal_type, code):
        portal_catalog = get_tool('portal_catalog')
        brains = portal_catalog.searchResults(
            portal_type=portal_type
        )

        for brain in brains:
            obj = brain.getObject()

            if obj.id != code.lower():
                continue

            return obj


def _a10_ids_cachekey(method, self, descriptor, **kwargs):
    muids = [m.id for m in kwargs['muids']]
    key = '{}-{}-{}'.format(
        method.__name__, descriptor.id, ','.join(muids)
    )

    return key


def _a10_ids_cachekey_2024(method, self, descriptor, **kwargs):
    muids = [m.id for m in kwargs['muids']]
    key = '{}-{}-{}'.format(
        method.__name__, descriptor.id, ','.join(muids)
    )

    return key


def get_weights_from_xml(node):
    """ Initialize with values from questions xml
    """

    score_weights = {}

    for wn in node.iterchildren('score-weight'):
        desc = wn.get('descriptor')
        weight = wn.get('value')
        score_weights[desc] = weight

    return score_weights


class AssessmentQuestionDefinition:
    """ A definition for a single assessment question.

    Pass an <assessment-question> node to initialize it
    """

    def __init__(self, article, node, root, position):
        # self.node = node
        self.article = article
        self.id = node.get('id')
        self.klass = node.get('class')
        self.use_criteria = node.get('use-criteria')
        self.definition = u"{}: {}".format(
            # get_question_display_id(self.id),
            self.id,
            node.find('definition').text.strip())
        self.answers = [x.strip()
                        for x in node.xpath('answers/option/text()')]
        self.scores = [s.strip()
                       for s in node.xpath('answers/option/@score')]
        self.score_weights = get_weights_from_xml(node)

        sn = node.find('scoring')
        self.score_method = resolve(sn.get('determination-method'))
        # self.source_info = convertWebIntelligentPlainTextToHtml(
        #     getattr(node.find('source-info'), 'text', '').strip())
        self.source_info = convertHtmlToWebIntelligentPlainText(
            getattr(node.find('source-info'), 'text', '').strip()
            .replace('\n\n', '; '))
        self.q_heading = getattr(node.find('heading'), 'text', '').strip()

    def calculate_score(self, descriptor, values, country_code=None):
        score_obj = Score(self, descriptor, values, country_code)

        # if all options are 'Not relevant' return None, so the question will
        # behave like not answered and it will not count towards overall score
        # if score_obj.max_score == 0:
        #     return None

        return score_obj

    def _art_89_ids(self, descriptor, **kwargs):
        return sorted_criterions(descriptor.criterions)

    def _art_89_ids_2024(self, descriptor, **kwargs):
        descriptor.definition = descriptor.title
        descriptor.is_primary = lambda x: False

        return [descriptor] + sorted_criterions(descriptor.criterions)

    @db.use_db_session('2012')
    def __get_a10_2012_targets(self, ok_ges_ids, muids):
        sess = db.session()

        T = sql.MSFD10Target
        dt = sql.t_MSFD10_DESCrit

        try:
            D_q = sess.query(dt).join(T)
            D_a = aliased(dt, alias=D_q.subquery())

            targets = sess\
                .query(T)\
                .order_by(T.ReportingFeature)\
                .filter(T.MarineUnitID.in_(muids))\
                .filter(T.Topic == 'EnvironmentalTarget')\
                .join(D_a)\
                .filter(D_a.c.GESDescriptorsCriteriaIndicators.in_(ok_ges_ids))\
                .distinct()\
                .all()

            res = [Target(target_ascii_id(
                r.ReportingFeature.replace(' ', '_').lower()),
                r.ReportingFeature,
                r.Description,
                '2012')

                for r in targets]
        except Exception:
            sess.rollback()
            logger.exception("MSFD database is timed out")
            return []

        # sort Targets and make them distinct
        res_sorted = sorted(set(res), key=lambda _x: natural_sort_key(_x.id))

        return res_sorted

    def __get_a10_2018_targets(self, descr_obj, ok_ges_ids, muids):
        # This method filters the targets from the assessment edit and
        # assessment overview pages

        # Get all targets without filtering by feature
        # targets = self.__get_a10_2018_targets_from_table(ok_ges_ids, muids)

        # Get targets filtered by feature, Only relevant for D1.x
        targets = self.__get_a10_2018_targets_from_view(
            descr_obj, ok_ges_ids, muids
        )

        res = [Target(target_ascii_id(t.TargetCode),
                      t.TargetCode,
                      t.Description,
                      '2018')

               for t in targets]

        if not res:
            res = [Target('NoTargetsReported',
                          'NoTargetsReported',
                          'No targets reported',
                          '2018')]

        # sort Targets and make them distinct
        res_sorted = sorted(set(res), key=lambda _x: natural_sort_key(_x.id))

        return res_sorted

    def __get_a10_2024_targets(self, descr_obj, ok_ges_ids, muids):
        # This method filters the targets from the assessment edit and
        # assessment overview pages

        # Get all targets without filtering by feature
        # targets = self.__get_a10_2018_targets_from_table(ok_ges_ids, muids)

        # Get targets filtered by feature, Only relevant for D1.x
        targets = self.__get_a10_2024_targets_from_view(
            descr_obj, ok_ges_ids, muids
        )

        res = [Target(target_ascii_id(t.TargetCode),
                      t.TargetCode,
                      t.TargetDescription,
                      '2024')

               for t in targets]

        if not res:
            res = [Target('NoTargetsReported',
                          'NoTargetsReported',
                          'No targets reported',
                          '2024')]

        # sort Targets and make them distinct
        res_sorted = sorted(set(res), key=lambda _x: natural_sort_key(_x.id))

        return res_sorted

    @db.use_db_session('2018')
    def __get_a10_2018_targets_from_table(self, ok_ges_ids, muids):
        T = sql2018.ART10TargetsTarget
        MU = sql2018.ART10TargetsMarineUnit
        t_MRU = T.ART10_Targets_MarineUnit
        G = sql2018.ART10TargetsTargetGESComponent
        sess = db.session()

        try:
            q = sess \
                .query(T) \
                .filter(t_MRU.has(MU.MarineReportingUnit.in_(muids))) \
                .join(G) \
                .filter(G.GESComponent.in_(ok_ges_ids))

            res = [x for x in q]
        except Exception:
            sess.rollback()
            logger.exception("MSFD database is timed out")
            return []

        return res

    @db.use_db_session('2018')
    def __get_a10_2018_targets_from_view(self, descr_obj, ok_ges_ids, muids):
        t = sql2018.t_V_ART10_Targets_2018
        descriptor = descr_obj.id

        # use db.get_all_records because of caching
        # sess = db.session()
        # q = sess.query(t).filter(t.c.MarineReportingUnit.in_(muids))

        _count, q = db.get_all_records(
            t,
            t.c.MarineReportingUnit.in_(muids)
        )

        ges_filtered = []

        for row in q:
            ges_comps = getattr(row, 'GESComponents', ())
            ges_comps = set([g.strip() for g in ges_comps.split(',')])

            if ges_comps.intersection(ok_ges_ids):
                ges_filtered.append(row)

        if descriptor.startswith('D1.'):
            feature_filtered = []
            ok_features = set([f.name for f in get_features(descriptor)])
            blacklist_descriptors = ['D1.1', 'D1.2', 'D1.3', 'D1.4', 'D1.5',
                                     'D1.6', 'D4', 'D6']
            blacklist_descriptors.remove(descriptor)
            blacklist_features = []

            for _desc in blacklist_descriptors:
                blacklist_features.extend([
                    f.name for f in get_features(_desc)
                ])

            blacklist_features = set(blacklist_features)

            for row in ges_filtered:
                ges_comps = getattr(row, 'GESComponents', ())
                ges_comps = set([g.strip() for g in ges_comps.split(',')])

                row_needed = is_row_relevant_for_descriptor(
                    row, descriptor, ok_features, blacklist_features, ges_comps
                )

                if row_needed:
                    feature_filtered.append(row)

            ges_filtered = feature_filtered

        return ges_filtered

    @db.use_db_session('2024')
    def __get_a10_2024_targets_from_view(self, descr_obj, ok_ges_ids, muids):
        t = sql2024.t_ART10_Targets_Target
        # descriptor = descr_obj.id

        # use db.get_all_records because of caching
        # sess = db.session()
        # q = sess.query(t).filter(t.c.MarineReportingUnit.in_(muids))

        _, q = db.get_all_records(
            t,
            t.c.MarineReportingUnit.in_(muids)
        )

        ges_filtered = []

        for row in q:
            ges_comps = getattr(row, 'GEScomponent', ())
            ges_comps = set([
                fix_gescomp_2024(g.strip())
                for g in ges_comps.split(';')
            ])

            if ges_comps.intersection(ok_ges_ids):
                ges_filtered.append(row)

        # if descriptor.startswith('D1.'):
        #     feature_filtered = []
        #     ok_features = set([f.name for f in get_features(descriptor)])
        #     blacklist_descriptors = ['D1.1', 'D1.2', 'D1.3', 'D1.4', 'D1.5',
        #                              'D1.6', 'D4', 'D6']
        #     blacklist_descriptors.remove(descriptor)
        #     blacklist_features = []

        #     for _desc in blacklist_descriptors:
        #         blacklist_features.extend([
        #             f.name for f in get_features(_desc)
        #         ])

        #     blacklist_features = set(blacklist_features)

        #     for row in ges_filtered:
        #         ges_comps = getattr(row, 'GEScomponent', ())
        #         ges_comps = set([g.strip() for g in ges_comps.split(',')])

        #         row_needed = is_row_relevant_for_descriptor(
        #             row, descriptor, ok_features, blacklist_features, ges_comps
        #         )

        #         if row_needed:
        #             feature_filtered.append(row)

        #     ges_filtered = feature_filtered

        return ges_filtered

    @ram.cache(_a10_ids_cachekey)
    def _art_10_ids(self, descriptor, **kwargs):
        muids = [x.id for x in kwargs['muids']]
        ok_ges_ids = descriptor.all_ids()

        if descriptor.id.startswith('D1.'):
            ok_ges_ids.add('D1')

        targets_2018 = self.__get_a10_2018_targets(descriptor, ok_ges_ids,
                                                   muids)
        # targets_2012 = self.__get_a10_2012_targets(ok_ges_ids, muids)
        targets_all = targets_2018

        return targets_all

    @ram.cache(_a10_ids_cachekey_2024)
    def _art_10_ids_2024(self, descriptor, **kwargs):
        muids = [x.id for x in kwargs['muids']]
        ok_ges_ids = descriptor.all_ids()

        if descriptor.id.startswith('D1.'):
            ok_ges_ids.add('D1')

        targets_2024 = self.__get_a10_2024_targets(descriptor, ok_ges_ids,
                                                   muids)
        # targets_2012 = self.__get_a10_2012_targets(ok_ges_ids, muids)
        targets_all = targets_2024

        return targets_all

    def _art_34_ids(self, descriptor, **kwargs):
        # TODO what to return here
        country_name = kwargs.get('country_name', 'Country')
        country_code = kwargs.get('country_code', '')
        res = Target(country_name, country_code, '', '2012')

        return [res]

    def _art_4_ids(self, descriptor, **kwargs):
        """ Return all descriptors """

        descriptors = get_all_descriptors()
        res = []

        for descriptor in descriptors:
            descr_id = descriptor[0]
            if descr_id == 'D1':
                continue

            descr_title = descriptor[1]
            descriptor_obj = get_descriptor(descr_id)
            alternate_id = descriptor_obj.template_vars['title']

            descr_opt = DescriptorOption(id=alternate_id, title=descr_title,
                                         is_primary=lambda _: True)

            res.append(descr_opt)

        return res

    def get_assessed_elements(self, descriptor, **kwargs):
        """ Get a list of filtered assessed elements for this question.
        """

        res = self.get_all_assessed_elements(descriptor, **kwargs)

        if self.article in ['Art8', 'Art9', 'Art11', 'Art8-2024', 'Art9-2024']:
            res = filtered_criterias(res, self, descriptor)
        if self.article in ['Art10', 'Art10-2024']:
            res = filtered_targets(res, self)
        if self.article in ['Art3', 'Art4']:
            res = filtered_descriptors(res, self)
        if self.article in ['Art13', 'Art14', 'Art1314CrossCutting',
                            'Art13Completeness', 'Art14Completeness']:
            res = filtered_descriptors(res, self)

        return sorted_criterions(res)

    def get_all_assessed_elements(self, descriptor, **kwargs):
        """ Get a list of unfiltered assessed elements for this question.

        For Articles 8, 9 it returns a list of criteria elements
        For Article 10 it returns a list of targets

        Return a list of identifiable elements that need to be assessed.
        """
        impl = {
            'Art8': self._art_89_ids,
            'Art8-2024': self._art_89_ids_2024,
            'Art9': self._art_89_ids,
            'Art9-2024': self._art_89_ids,
            'Art10': self._art_10_ids,
            'Art10-2024': self._art_10_ids_2024,
            'Art3': self._art_34_ids,
            'Art4': self._art_4_ids,
            'Art7': self._art_34_ids,
            'Art8esa': self._art_34_ids,
            'Art11': self._art_89_ids,
            'Art13': self._art_89_ids,
            'Art14': self._art_89_ids,
            'Art1314CrossCutting': lambda d, **kwargs: ['All'],
            'Art13Completeness': lambda d, **kwargs: ['All'],
            'Art14Completeness': lambda d, **kwargs: ['All'],
        }

        return impl[self.article](descriptor, **kwargs)


def filtered_questions(questions, phase):
    """ Get the questions appropriate for the phase
    """

    if phase == 'phase3':
        res = [q for q in questions if q.klass == 'coherence']
    else:
        res = [q for q in questions if q.klass != 'coherence']

    return res


def filtered_criterias(criterias, question, descriptor):
    crits = []

    if question.use_criteria == 'primary':
        crits = [c for c in criterias if c.is_primary(descriptor) is True]

    if question.use_criteria == 'secondary':
        crits = [c for c in criterias if c.is_primary(descriptor) is False]

    if question.use_criteria in ('all', 'all-and-descriptor'):
        crits = criterias

    # for Art8 2024 questions
    if ((question.id.startswith('A08Q') or question.id.startswith('A0809Q6'))
            and question.use_criteria != 'all-and-descriptor'):
        crits = [c for c in criterias if c.is_descriptor() is False]

    if question.use_criteria == 'none':
        crits = []

    # we would need to have the criteria D1C1, D1C3, D1C4 and D1C5
    # listed under both question A09Ad1. And A09Ad2.
    # C1-C3 are primary for commercial fish species;
    # C4-C5 are primary for HD fish
    if descriptor.id == 'D1.4' and question.id == 'A09Ad2':
        crits = [c for c in criterias if c.id != 'D1C2']

    return sorted_criterions(crits)


def filtered_targets(targets, question):
    _targets = []

    if question.use_criteria == 'all-targets':
        _targets = targets

    if question.use_criteria == '2018-targets':
        _targets = [t for t in targets if t.year == '2018']

    if question.use_criteria == 'none':
        _targets = []

    return _targets


def filtered_descriptors(descriptors, question):
    if question.use_criteria == 'all':
        return descriptors

    return []


def parse_question_file(fpath):
    res = []

    root = lxml.etree.parse(fpath).getroot()
    article_id = root.get('article')

    for i, qn in enumerate(root.iterchildren('assessment-question')):
        q = AssessmentQuestionDefinition(article_id, qn, root, i)
        res.append(q)

    return article_id, res


def get_questions(location='compliance/nationaldescriptors/data'):
    def check_filename(fname):
        return fname.startswith('questions_')

    return _parse_files_in_location(location,
                                    check_filename, parse_question_file)


NAT_DESC_QUESTIONS = get_questions('compliance/nationaldescriptors/data')
REG_DESC_QUESTIONS = get_questions('compliance/regionaldescriptors/data')


class BaseArticle2012(BrowserView):

    def __init__(self, context, request, country_code, region_code,
                 descriptor, article, muids):

        BrowserView.__init__(self, context, request)

        self.country_code = country_code
        self.region_code = region_code
        self.descriptor = descriptor
        self.article = article
        self.muids = muids


@implementer(ITranslationContext)
class TranslationContext(object):

    def __init__(self, context):
        self.context = context

    @property
    def language(self):
        for context in self.context.REQUEST.PARENTS:
            if ICountryDescriptorsFolder.providedBy(context):
                return context.getId().upper()

        return 'EN'
