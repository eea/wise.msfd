# pylint: skip-file
""" Classes and views for Article assessment overview
"""

from __future__ import absolute_import
from collections import namedtuple
from datetime import datetime
from logging import getLogger
from pkg_resources import resource_filename

import pdfkit
import re

from zope.interface import implementer, alsoProvides

from persistent.list import PersistentList
from plone.intelligenttext.transforms import \
    convertWebIntelligentPlainTextToHtml
from plone.protect.interfaces import IDisableCSRFProtection
from Products.Five.browser.pagetemplatefile import \
    ViewPageTemplateFile as Template
from wise.msfd import db, sql2018
from wise.msfd.compliance.assessment import (ANSWERS_COLOR_TABLE,
                                             ARTICLE_WEIGHTS,
                                             CHANGE_COLOR_TABLE,
                                             CONCLUSION_COLOR_TABLE,
                                             CONCLUSION_COLOR_TABLE_2022,
                                             AssessmentDataMixin,
                                             get_assessment_data_2012_db,
                                             get_assessment_data_2016_art1314,
                                             get_recommendation_data_2016_art1314,
                                             get_assessment_data_2016_art1314_overall,
                                             filter_assessment_data_2012,
                                             summary_fields_2016_cross)
from wise.msfd.compliance.base import (
    get_question_display_id, NAT_DESC_QUESTIONS)
from wise.msfd.compliance.content import AssessmentData
from wise.msfd.compliance.scoring import (
    get_overall_conclusion, get_overall_conclusion_2022,
    get_range_index, get_range_index_2022, OverallScores)
from wise.msfd.data import _extract_pdf_assessments
from wise.msfd.gescomponents import get_descriptor

from wise.msfd.compliance.nationaldescriptors.base import BaseView
from wise.msfd.compliance.interfaces import (
    ICountryStartAssessments)
from wise.msfd.compliance.nationaldescriptors.main import (
    MSFDReportingHistoryMixin, NationalDescriptorCountryOverview)
from wise.msfd.compliance.nationaldescriptors.interfaces import (
    INationaldescriptorArticleView, INationaldescriptorArticleViewCrossCutting,
    INationaldescriptorSecondaryArticleView)

NOT_RELEVANT = 'Not relevant (-)'
WISE_MSFD = 'wise.msfd'
NOT_RELEVANT_2 = 'Not relevant'
NOT_FOUND = 'Not found'
COULD_NOT_GET_ASSESSMENT_DATA_FOR_2012 = "Could not get assessment data for 2012"
NOT_ASSESSED = 'Not assessed'
NOT_ASSESSED_2 = u'Not assessed'
TO_BE_ADDEDD = 'To be addedd...'
WISE_MSFD_EDIT_ASSESSMENT = 'wise.msfd: Edit Assessment'
C_0_5IN = '0.5in'
COMMISSION_TECHNICAL_ASSESSMENT_NATIONAL = 'Commission technical assessment - national'

logger = getLogger(WISE_MSFD)

CROSS_CUTTING_SECTIONS = (
    ("Socio-economic assessment", ["Ad11E", "Ad12E"]),
    ("Impact of climate change", ["Ad13F",]),
    ("Funding of the measures", ["Ad14G", "Ad15G"]),
    ("Links to other policies", ["Ad16G", "Ad17G", "Ad18G"]),
    ("Regional cooperation and transboundary impacts", ["Ad19H", "Ad20H"]),
    ("Public consultation", ["Ad21I", "Ad22I"]),
    ("Administrative processes", ["Ad23J", "Ad24J"]),
)

Assessment = namedtuple('Assessment',
                        [
                            'gescomponents',
                            'answers',
                            'assessment_summary',
                            'recommendations',
                            'phase_overall_scores',
                            'overall_score',
                            'overall_conclusion',
                            'overall_conclusion_color',
                            'progress'
                        ])

AssessmentRow = namedtuple('AssessmentRow',
                           [
                               'question',
                               'summary',
                               'conclusion',
                               'conclusion_color',
                               'score',
                               'values'
                           ])


def _target_crit_val(question, element):
    """Return the criteria value of a question using targets"""

    use_crit = question.use_criteria

    if use_crit == 'all-targets':
        return element.title

    if use_crit == '2018-targets' and element.year == '2018':
        return element.title

    if use_crit == '2024-targets' and element.year == '2024':
        return element.title

    return ''


def _use_crit_val(question, crit, is_prim):
    """Return the criteria id if the question's use_criteria allows it"""

    use_crit = question.use_criteria

    if use_crit in ('all', 'all-and-descriptor'):
        return crit

    if is_prim and use_crit == 'primary':
        return crit

    if not is_prim and use_crit == 'secondary':
        return crit

    return ''


def get_crit_val(question, element, descriptor):
    """ Get the criteria value to be shown in the assessment data 2018 table
    """
    if 'targets' in question.use_criteria:
        return _target_crit_val(question, element)

    if question.id != 'A08Q3' and (
            hasattr(element, 'is_descriptor') and element.is_descriptor()):
        return ''

    is_prim = element.is_primary(descriptor)
    crit = element.id

    # special case for D1.4 A09Ad2 we need to show all crits excluding D1C2
    # and D1C1 see google spreadhseet Assessments 17-07-2020 request
    if question.id == 'A09Ad2' and descriptor.id == 'D1.4' \
            and crit not in ('D1C1', 'D1C2'):
        return crit

    return _use_crit_val(question, crit, is_prim)


def _no_criteria_field_title(article):
    """Return the field title used when a question has no elements"""

    if article in ('Art10-2024', 'Art10'):
        field_title = u'All targets'
    else:
        field_title = u'All criteria'

    if article in ('Art13', 'Art14', 'Art1314CrossCutting',
                   'Art13Completeness', 'Art14Completeness'):
        field_title = u'Response options'

    return field_title


def _no_criteria_value(article, question, data):
    """Return the display value of a question without assessed elements"""

    field_title = _no_criteria_field_title(article)
    choices = dict(enumerate(question.answers))
    q_scores = question.scores
    field_name = '{}_{}'.format(article, question.id)
    color_index = 0
    label = 'Not filled in'
    v = data.get(field_name, None)

    if v is not None:
        label = choices[v]
        color_index = ANSWERS_COLOR_TABLE[q_scores[v]]

    return (label, color_index, field_title)


def _no_criteria_value_2022(article, question, data):
    """Return the 2022 display value of a question without elements"""

    field_title = u'All criteria'

    if article in ('Art13', 'Art14', 'Art1314CrossCutting',
                   'Art13Completeness', 'Art14Completeness'):
        field_title = u'Response options'

    choices = dict(enumerate(question.answers))
    q_scores = question.scores
    field_name = '{}_{}'.format(article, question.id)
    color_index = 0
    label = 'Not filled in'
    v = data.get(field_name, None)

    if v is not None:
        # option no longer exists, we have to default to the last
        # available option
        try:
            label = choices[v]
        except Exception:
            label = choices[-1]

        color_index = ANSWERS_COLOR_TABLE[q_scores[v]]

    return (label, color_index, field_title)


def _element_value(article, question, element, data, descriptor):
    """Return the display value of one assessed element of a question"""

    choices = dict(enumerate(question.answers))
    q_scores = question.scores
    field_name = '{}_{}_{}'.format(article, question.id, element.id)

    color_index = 0
    label = u'{}: Not filled in'.format(element.title)

    v = data.get(field_name, None)

    if v is not None:
        label = u'{}: {}'.format(element.title, choices[v])
        try:
            color_index = ANSWERS_COLOR_TABLE[q_scores[v]]
        except Exception:
            logger.exception('Invalid color table')
            color_index = 0
            # label = 'Invalid color table'

    return (
        label,
        color_index,
        get_crit_val(question, element, descriptor)
    )


def _question_values(article, question, elements, data, descriptor):
    """Return the display values of the questions' answers"""

    if question.use_criteria == 'none':
        return [_no_criteria_value(article, question, data)]

    return [
        _element_value(article, question, element, data, descriptor)
        for element in elements
    ]


def _question_values_2022(article, question, elements, data, descriptor):
    """Return the 2022 display values of the questions' answers"""

    if question.use_criteria == 'none':
        return [_no_criteria_value_2022(article, question, data)]

    return [
        _element_value(article, question, element, data, descriptor)
        for element in elements
    ]


def _question_score(question, data, article, descr_id, phase_overall_scores):
    """Return the (summary, conclusion, color, score) of a question and
    accumulate its score into its phase`

    TODO: improve naming
    """
    summary_title = '{}_{}_Summary'.format(article, question.id)
    summary = getattr(data.get(summary_title), 'output', '') or ''

    sn = '{}_{}_Score'.format(article, question.id)
    score = data.get(sn, {})

    conclusion = getattr(score, 'conclusion', '')
    score_value = getattr(score, 'score_value', 0)

    conclusion_color = CONCLUSION_COLOR_TABLE[score_value]

    weighted_score = getattr(score, 'final_score', 0)
    q_weight = getattr(score, 'weight',
                       float(question.score_weights.get(descr_id, 0)))
    is_not_relevant = getattr(score, 'is_not_relevant', False)

    # is_not_relevant is True if all answered options are 'Not relevant'
    # maximum overall score is incremented if the is_not_relevant is False
    if not is_not_relevant:
        p_score = getattr(phase_overall_scores, question.klass)
        p_score['score'] += weighted_score
        p_score['max_score'] += q_weight

    return summary, conclusion, conclusion_color, score


def _set_phase_scores(phase_overall_scores, phases, article):
    """Set the conclusion and color based on the score for each phase"""

    for phase in phases:
        # set the conclusion and color based on the score for each phase
        phase_scores = getattr(phase_overall_scores, phase)
        phase_score = phase_overall_scores.get_score_for_phase(phase)

        if (phase == 'consistency' and article == 'Art9'
                or phase_scores['max_score'] == 0):
            phase_scores['conclusion'] = ('-', NOT_RELEVANT_2)
            phase_scores['color'] = 0
            continue

        if phase == 'consistency' and phase_scores['score'] == 0:
            phase_scores['conclusion'] = (0, 'Not consistent')
            phase_scores['color'] = 3
            continue

        phase_scores['conclusion'] = get_overall_conclusion(phase_score)
        phase_scores['color'] = \
            CONCLUSION_COLOR_TABLE[get_range_index(phase_score)]


def _set_phase_scores_2022(phase_overall_scores, phases, article):
    """Set the 2022 conclusion and color based on the score of each phase"""

    for phase in phases:
        # set the conclusion and color based on the score for each phase
        phase_scores = getattr(phase_overall_scores, phase)
        phase_score = phase_overall_scores.get_score_for_phase(phase)

        if (phase == 'consistency' and article == 'Art9'
                or phase_scores['max_score'] == 0):
            phase_scores['conclusion'] = ('-', NOT_RELEVANT_2)
            phase_scores['color'] = 0
            continue

        if phase == 'consistency' and phase_scores['score'] == 0:
            phase_scores['conclusion'] = (0, 'Not consistent')
            phase_scores['color'] = 3
            continue

        phase_scores['conclusion'] = get_overall_conclusion_2022(phase_score)
        phase_scores['color'] = \
            CONCLUSION_COLOR_TABLE[get_range_index_2022(phase_score)]


def _override_regional_scores(view, phase_overall_scores, article,
                              completeness=True):
    """Override the coherence score with the regional descriptor score"""

    # for national descriptors and primary articles (Art 8, 9, 10)
    # override the coherence score with the score from regional descriptors
    if view.section != 'national-descriptors' or not view.is_primary_article:
        return

    phase_overall_scores.coherence = view.get_coherence_data(
        view.country_region_code, view.descriptor, article
    )
    if completeness:
        phase_overall_scores.completeness = view.get_completeness_data(
            view.country_code
        )


def format_assessment_data(article, elements, questions, muids, data,
                           descriptor, article_weights, self):
    """ Builds a data structure suitable for display in a template

    This is used to generate the assessment data overview table for 2018

    TODO: this is doing too much. Need to be simplified and refactored.
    """
    answers = []
    phases = article_weights[article].keys()
    phase_overall_scores = OverallScores(article_weights, article)
    descr_id = hasattr(descriptor, 'id') and descriptor.id or descriptor

    for question in questions:
        values = _question_values(
            article, question, elements, data, descriptor)
        summary, conclusion, conclusion_color, score = _question_score(
            question, data, article, descr_id, phase_overall_scores)

        qr = AssessmentRow(question.definition, summary, conclusion,
                           conclusion_color, score, values)
        answers.append(qr)

    # assessment summary and recommendations
    assess_sum = data.get('%s_assessment_summary' % article)
    recommend = data.get('%s_recommendations' % article)

    _set_phase_scores(phase_overall_scores, phases, article)
    _override_regional_scores(
        self, phase_overall_scores, article,
        completeness=self.year != '2024')

    # the overall score and conclusion for the whole article 2018
    overall_score_val, overall_score = phase_overall_scores.\
        get_overall_score(article)
    overall_conclusion = get_overall_conclusion(overall_score)
    overall_conclusion_color = CONCLUSION_COLOR_TABLE.get(overall_score_val, 0)

    assessment = Assessment(
        elements,
        answers,
        assess_sum or '-',
        recommend or '-',
        phase_overall_scores,
        overall_score,
        overall_conclusion,
        overall_conclusion_color,
        ''
    )

    return assessment


def format_assessment_data_2022(article, elements, questions, muids, data,
                                descriptor, article_weights, self):
    """ Builds a data structure suitable for display in a template

    This is used to generate the assessment data overview table for 2018

    TODO: this is doing too much. Need to be simplified and refactored.
    """
    answers = []
    phases = article_weights[article].keys()
    phase_overall_scores = OverallScores(article_weights, article)
    descr_id = hasattr(descriptor, 'id') and descriptor.id or descriptor

    for question in questions:
        values = _question_values_2022(
            article, question, elements, data, descriptor)
        summary, conclusion, conclusion_color, score = _question_score(
            question, data, article, descr_id, phase_overall_scores)

        qr = AssessmentRow(question.definition, summary, conclusion,
                           conclusion_color, score, values)
        answers.append(qr)

    # assessment summary and recommendations
    assess_sum = data.get('%s_assessment_summary' % article)
    recommend = data.get('%s_recommendations' % article)
    progress = data.get('%s_progress' % article)

    _set_phase_scores_2022(phase_overall_scores, phases, article)
    _override_regional_scores(self, phase_overall_scores, article)

    # the overall score and conclusion for the whole article 2018
    overall_score_val, overall_score = phase_overall_scores.\
        get_overall_score(article)
    overall_conclusion = get_overall_conclusion_2022(overall_score)
    overall_conclusion_color = CONCLUSION_COLOR_TABLE.get(overall_score_val, 0)

    assessment = Assessment(
        elements,
        answers,
        assess_sum or '-',
        recommend or '-',
        phase_overall_scores,
        overall_score,
        overall_conclusion,
        overall_conclusion_color,
        progress or '-',
    )

    return assessment

@implementer(INationaldescriptorArticleView)
class NationalDescriptorArticleView(BaseView, AssessmentDataMixin):
    section = 'national-descriptors'

    assessment_data_2012_tpl = Template('./pt/assessment-data-2012.pt')
    assessment_data_2018_tpl = Template('./pt/assessment-data-2018.pt')

    year = '2018'       # used by self.muids
    _questions = NAT_DESC_QUESTIONS
    show_file_version = True
    enable_pdf_download = False

    @property
    def title(self):
        return u"Commission assessment / {} / {} / {} / {} / {} ".format(
            self.article,
            self.year,
            self.descriptor_title,
            self.country_title,
            self.country_region_name,
        )

    @property
    def criterias(self):
        return self.descriptor_obj.sorted_criterions()      # criterions

    @property
    def questions(self):
        qs = self._questions.get(self.article, [])

        return qs

    @db.use_db_session('2018')
    def get_file_version(self, date_assessed):
        """ Given the assessment date, returns the latest file
        """
        edit_url = self._country_folder.absolute_url() + '/edit'
        file_name = 'Date assessed not set'
        file_url = ''
        report_date = NOT_FOUND

        if not self.show_file_version:
            return file_name, edit_url, report_date, edit_url

        if not date_assessed:
            return file_name, edit_url, report_date, edit_url

        t = sql2018.ReportedInformation
        schemas = {
            'Art8': 'ART8_GES',
            'Art9': 'ART9_GES',
            'Art10': 'ART10_Targets',
        }

        if self.article not in schemas:
            return 'File not available', edit_url, report_date, edit_url

        count, data = db.get_all_records(
            t,
            t.CountryCode == self.country_code,
            t.Schema == schemas[self.article],
            order_by=t.ReportingDate
        )

        file_name = 'File not found'

        for row in data:
            if date_assessed >= row.ReportingDate:
                file_url = row.ReportedFileLink
                report_date = row.ReportingDate
            else:
                break

        if file_url:
            file_name = file_url.split('/')[-1]

        return file_name, file_url, report_date, edit_url

    def format_assessment_data(self, article, elements, questions,
                               muids, data, descriptor_obj, article_weights):

        return format_assessment_data(
            article,
            elements,
            questions,
            muids,
            data,
            descriptor_obj,
            article_weights,
            self
        )

    def set_coherence_data(self):
        coherence_data = self.get_coherence_data(
            self.country_region_code, self.descriptor, self.article
        )
        self.assessment.phase_overall_scores.coherence = coherence_data

    def set_completeness_data(self):
        compl_data = self.get_completeness_data(self.country_code)
        self.assessment.phase_overall_scores.completeness = compl_data

    def __call__(self):
        alsoProvides(self.request, IDisableCSRFProtection)

        if 'assessor' in self.request.form:
            assessors = self.request.form['assessor']

            if isinstance(assessors, list):
                assessors = ', '.join(assessors)
            self.context.saved_assessment_data.ass_new = assessors

        # BBB:

        context = self.context

        if not hasattr(context, 'saved_assessment_data') or \
                not isinstance(context.saved_assessment_data, PersistentList):
            context.saved_assessment_data = AssessmentData()

        # Assessment data 2012
        descriptor_criterions = get_descriptor(self.descriptor).criterions

        country_name = self._country_folder.title

        try:
            db_data_2012 = get_assessment_data_2012_db(
                country_name,
                self.descriptor,
                self.article
            )
            assessments_2012 = filter_assessment_data_2012(
                db_data_2012,
                self.country_region_code,       # TODO: this will need refactor
                descriptor_criterions,
            )

            self.assessment_data_2012 = self.assessment_data_2012_tpl(
                data=assessments_2012
            )

            if assessments_2012.get(country_name):
                score_2012 = assessments_2012[country_name].score
                conclusion_2012 = assessments_2012[country_name].overall_ass
            else:       # fallback
                ctry = list(assessments_2012.keys())[0]
                score_2012 = assessments_2012[ctry].score
                conclusion_2012 = assessments_2012[ctry].overall_ass

            report_by, assessors, assess_date, source_file = \
                self.get_assessment_head_data_2012(self.article,
                                                   self.country_region_code,
                                                   self._country_folder.id)
        except Exception:
            logger.exception(COULD_NOT_GET_ASSESSMENT_DATA_FOR_2012)
            self.assessment_data_2012 = ''
            score_2012 = 0
            conclusion_2012 = NOT_FOUND
            report_by, assessors, assess_date, source_file = [
                NOT_FOUND] * 3 + [(NOT_FOUND, '')]

        # Assessment header 2012

        self.assessment_header_2012 = self.assessment_header_template(
            report_by=report_by,
            assessor_list=[],
            assessors=assessors,
            assess_date=assess_date,
            source_file=source_file,
            show_edit_assessors=False,
            show_file_version=False,
        )

        # Assessment data 2018
        data = self.context.saved_assessment_data.last()
        elements = self.questions[0].get_all_assessed_elements(
            self.descriptor_obj,
            muids=self.muids
        )
        article_weights = ARTICLE_WEIGHTS
        self.assessment = self.format_assessment_data(
            self.article,
            elements,
            self.questions,
            self.muids,
            data,
            self.descriptor_obj,
            article_weights
        )
        self.assessment_formatted = self.assessment
        self.progress_assessment = data.get(
            "{}_{}".format(self.article, "progress"), "-")

        # set the coherence and completeness data for national descriptors
        self.set_coherence_data()
        self.set_completeness_data()

        # score_2012 = score_2012
        conclusion_2012_color = CONCLUSION_COLOR_TABLE.get(score_2012, 0)

        change = (
            self.assessment.phase_overall_scores
            .get_range_index_for_phase('adequacy') - score_2012
        )

        # if 2018 adequacy is not relevant, change since 2012 is not relevant
        if self.assessment.phase_overall_scores.adequacy['conclusion'][0] == '-':
            change = NOT_RELEVANT

        self.assessment_data_2018_html = self.assessment_data_2018_tpl(
            assessment=self.assessment,
            score_2012=score_2012,
            conclusion_2012=conclusion_2012,
            conclusion_2012_color=conclusion_2012_color,
            change_since_2012=change,
            can_comment=self.can_comment
        )

        # Assessment header 2018
        report_by_2018 = u'Commission'
        # assessors_2018 = self.context.saved_assessment_data.assessors
        assessors_2018 = getattr(
            self.context.saved_assessment_data, 'ass_new', NOT_ASSESSED
        )
        assess_date_2018 = data.get('assess_date', NOT_ASSESSED_2)
        source_file_2018 = (TO_BE_ADDEDD, '.')

        can_edit = self.check_permission(WISE_MSFD_EDIT_ASSESSMENT)
        show_edit_assessors = self.assessor_list and can_edit

        file_version = self.get_file_version(self.country_date_assessed)

        self.assessment_header_2018_html = self.assessment_header_template(
            report_by=report_by_2018,
            assessor_list=self.assessor_list,
            assessors=assessors_2018,
            assess_date=assess_date_2018,
            source_file=source_file_2018,
            show_edit_assessors=show_edit_assessors,
            show_file_version=self.show_file_version,
            file_version=file_version
        )

        return self.index()


@implementer(INationaldescriptorArticleView)
class NationalDescriptorArticleView2024(NationalDescriptorArticleView):
    """ NationalDescriptorArticleView2024 """
    year = '2024'

    assessment_data_2012_tpl = Template('./pt/assessment-data-2012.pt')
    assessment_data_2018_tpl = Template('./pt/assessment-data-2024.pt')

    def set_completeness_data(self):
        # Completeness data is only collected for the 2012 cycle;
        # nothing to do for assessments without it.
        pass

    def _get_2018_adequacy_score(self):
        """ Get the adequacy range index from the 2018 sibling assessment """
        descriptor_folder = self._descriptor_folder
        art_2018_id = self.context.getId().replace('-2024', '')

        if art_2018_id not in descriptor_folder:
            return 0, NOT_FOUND

        art_2018_folder = descriptor_folder[art_2018_id]

        if not hasattr(art_2018_folder, 'saved_assessment_data'):
            return 0, NOT_FOUND

        data_2018 = art_2018_folder.saved_assessment_data.last()
        if not data_2018:
            return 0, NOT_FOUND

        art_2018 = self.article.replace('-2024', '')
        questions_2018 = NAT_DESC_QUESTIONS.get(art_2018, [])

        if not questions_2018:
            return 0, NOT_FOUND

        elements = questions_2018[0].get_all_assessed_elements(
            self.descriptor_obj,
            muids=self.muids
        )
        article_weights = ARTICLE_WEIGHTS

        assessment_2018 = format_assessment_data(
            art_2018,
            elements,
            questions_2018,
            self.muids,
            data_2018,
            self.descriptor_obj,
            article_weights,
            self
        )

        score_value = assessment_2018.phase_overall_scores.adequacy[
            'conclusion'][0]
        conclusion = assessment_2018.phase_overall_scores.adequacy[
            'conclusion'][1]

        if score_value == '-':
            return 0, NOT_RELEVANT_2

        return score_value, conclusion

    def __call__(self):
        alsoProvides(self.request, IDisableCSRFProtection)

        if 'assessor' in self.request.form:
            assessors = self.request.form['assessor']

            if isinstance(assessors, list):
                assessors = ', '.join(assessors)
            self.context.saved_assessment_data.ass_new = assessors

        context = self.context

        if not hasattr(context, 'saved_assessment_data') or \
                not isinstance(context.saved_assessment_data, PersistentList):
            context.saved_assessment_data = AssessmentData()

        # Assessment data 2012 (kept for compatibility)
        descriptor_criterions = get_descriptor(self.descriptor).criterions
        country_name = self._country_folder.title

        try:
            db_data_2012 = get_assessment_data_2012_db(
                country_name,
                self.descriptor,
                self.article
            )
            assessments_2012 = filter_assessment_data_2012(
                db_data_2012,
                self.country_region_code,
                descriptor_criterions,
            )

            self.assessment_data_2012 = self.assessment_data_2012_tpl(
                data=assessments_2012
            )
        except Exception:
            logger.exception(COULD_NOT_GET_ASSESSMENT_DATA_FOR_2012)
            self.assessment_data_2012 = ''

        # Assessment data 2024
        data = self.context.saved_assessment_data.last()
        elements = self.questions[0].get_all_assessed_elements(
            self.descriptor_obj,
            muids=self.muids
        )
        article_weights = ARTICLE_WEIGHTS
        self.assessment = self.format_assessment_data(
            self.article,
            elements,
            self.questions,
            self.muids,
            data,
            self.descriptor_obj,
            article_weights
        )
        self.assessment_formatted = self.assessment
        self.progress_assessment = data.get(
            "{}_{}".format(self.article, "progress"), "-")

        self.set_coherence_data()
        self.set_completeness_data()

        # Get 2018 adequacy score for comparison
        score_2018, conclusion_2018 = self._get_2018_adequacy_score()
        conclusion_2018_color = CONCLUSION_COLOR_TABLE.get(score_2018, 0)

        change = (
            self.assessment.phase_overall_scores
            .get_range_index_for_phase('completeness') - score_2018
        )

        if self.assessment.phase_overall_scores.completeness['conclusion'][0] == '-':
            change = NOT_RELEVANT

        # Compute change color using CHANGE_COLOR_TABLE
        if isinstance(change, int):
            change_color = CHANGE_COLOR_TABLE.get(
                change, CHANGE_COLOR_TABLE[-2])
        else:
            change_color = 0

        self.assessment_data_2018_html = self.assessment_data_2018_tpl(
            assessment=self.assessment,
            score_2018=score_2018,
            conclusion_2018=conclusion_2018,
            conclusion_2018_color=conclusion_2018_color,
            change_since_2018=change,
            change_color=change_color,
            can_comment=self.can_comment
        )

        # Assessment header 2024
        report_by_2024 = u'Commission'
        assessors_2024 = getattr(
            self.context.saved_assessment_data, 'ass_new', NOT_ASSESSED
        )
        assess_date_2024 = data.get('assess_date', NOT_ASSESSED_2)
        source_file_2024 = (TO_BE_ADDEDD, '.')

        can_edit = self.check_permission(WISE_MSFD_EDIT_ASSESSMENT)
        show_edit_assessors = self.assessor_list and can_edit

        file_version = self.get_file_version(self.country_date_assessed)

        self.assessment_header_2018_html = self.assessment_header_template(
            report_by=report_by_2024,
            assessor_list=self.assessor_list,
            assessors=assessors_2024,
            assess_date=assess_date_2024,
            source_file=source_file_2024,
            show_edit_assessors=show_edit_assessors,
            show_file_version=self.show_file_version,
            file_version=file_version
        )

        return self.index()


@implementer(INationaldescriptorArticleView)
class NationalDescriptorArticleView2022(NationalDescriptorArticleView):
    """ NationalDescriptorArticleView2022 """

    assessment_data_2018_tpl = Template('./pt/assessment-data-2022.pt')
    show_file_version = False
    enable_pdf_download = True

    def format_assessment_data(self, article, elements, questions,
                               muids, data, descriptor_obj, article_weights):

        return format_assessment_data_2022(
            article,
            elements,
            questions,
            muids,
            data,
            descriptor_obj,
            article_weights,
            self
        )


@implementer(INationaldescriptorArticleViewCrossCutting)
class NationalDescriptorArticleViewCrossCutting(NationalDescriptorArticleView):
    assessment_data_2018_tpl = Template(
        './pt/assessment-data-2022-cross-cutting.pt')
    summary_fields = summary_fields_2016_cross
    show_file_version = False
    enable_pdf_download = True

    def get_question_display_id(self, question_id):
        """ the question_id for some questions were changed and we cannot just change
         the question_id as it is used to store the data
          use this only to display a different question_id for the question """

        return get_question_display_id(question_id)

    def pdf_name(self):
        fname = "{}-{}-{}".format(
            self.country_name, self.article, str(datetime.now().date())
        )

        return fname

    def format_assessment_data(self, article, elements, questions,
                               muids, data, descriptor_obj, article_weights):

        return format_assessment_data_2022(
            article,
            elements,
            questions,
            muids,
            data,
            descriptor_obj,
            article_weights,
            self
        )

    def get_rowspan_for_section(self, question_id):
        for _, question_ids in CROSS_CUTTING_SECTIONS:
            if question_id in question_ids:
                return len(question_ids)

        return 1

    def question_is_first_in_section(self, question_id):
        for _, question_ids in CROSS_CUTTING_SECTIONS:
            if question_id == question_ids[0]:
                return True

        return False

    def get_section_score(self, question_id):
        total_score = 0
        total_weight = 0

        section_questions = [
            x[1]
            for x in CROSS_CUTTING_SECTIONS
            if question_id in x[1]
        ]
        for answer in self.assessment_formatted.answers:
            if not answer.score:
                continue

            qcode = answer.question.split(':')[0]

            if qcode not in section_questions[0]:
                continue

            score_achieved = answer.score.score_achieved
            weight = answer.score.weight

            total_score = total_score + (score_achieved * weight)
            total_weight = total_weight + weight

        final_score = total_score / total_weight if total_weight else 0
        score_value, conclusion = get_overall_conclusion_2022(
            final_score * 100)
        conclusion_color = CONCLUSION_COLOR_TABLE_2022.get(score_value, 0)

        for section_name, question_ids in CROSS_CUTTING_SECTIONS:
            if question_id in question_ids:
                return section_name, conclusion, conclusion_color

        return (NOT_FOUND, NOT_RELEVANT_2, '0')

    @property
    def article(self):
        return 'Art1314CrossCutting'

    @property
    def descriptor_title(self):
        return 'CrossCutting'

    @property
    def country_region_code(self):
        return 'DCountryRegion'

    @property
    def descriptor(self):
        return 'DCrossCutting'

    @property
    def descriptor_obj(self):
        return 'DCrossCutting'

    @property
    def muids(self):
        return []

    @property
    def title(self):
        return u"Commission assessment / Cross cutting / 2022 / {}".format(
            self.country_title,
        )

    def __call__(self):
        alsoProvides(self.request, IDisableCSRFProtection)

        if 'assessor' in self.request.form:
            assessors = self.request.form['assessor']

            if isinstance(assessors, list):
                assessors = ', '.join(assessors)
            self.context.saved_assessment_data.ass_new = assessors

        # BBB:

        context = self.context

        if not hasattr(context, 'saved_assessment_data') or \
                not isinstance(context.saved_assessment_data, PersistentList):
            context.saved_assessment_data = AssessmentData()

        # Assessment data 2018
        data = self.context.saved_assessment_data.last()
        elements = self.questions[0].get_all_assessed_elements(
            self.descriptor_obj,
            muids=self.muids
        )

        article_weights = ARTICLE_WEIGHTS
        assessment = self.format_assessment_data(
            self.article,
            elements,
            self.questions,
            self.muids,
            data,
            self.descriptor_obj,
            article_weights
        )

        conclusion_2012 = ''
        score_2012 = 0
        # score_2012 = score_2012
        conclusion_2012_color = CONCLUSION_COLOR_TABLE.get(score_2012, 0)

        change = (
            assessment.phase_overall_scores
            .get_range_index_for_phase('adequacy') - score_2012
        )

        # if 2018 adequacy is not relevant, change since 2012 is not relevant
        if assessment.phase_overall_scores.adequacy['conclusion'][0] == '-':
            change = NOT_RELEVANT

        self.assessment_formatted = assessment
        self.progress_assessment = data.get(
            "{}_{}".format(self.article, "progress"), "-")

        self.assessment_data_2018_html = self.assessment_data_2018_tpl(
            assessment=assessment,
            score_2012=score_2012,
            conclusion_2012=conclusion_2012,
            conclusion_2012_color=conclusion_2012_color,
            change_since_2012=change,
            can_comment=self.can_comment
        )

        # Assessment header 2018
        report_by_2018 = u'Commission'
        # assessors_2018 = self.context.saved_assessment_data.assessors
        assessors_2018 = getattr(
            self.context.saved_assessment_data, 'ass_new', NOT_ASSESSED
        )
        assess_date_2018 = data.get('assess_date', NOT_ASSESSED_2)
        source_file_2018 = (TO_BE_ADDEDD, '.')

        can_edit = self.check_permission(WISE_MSFD_EDIT_ASSESSMENT)
        show_edit_assessors = self.assessor_list and can_edit

        file_version = self.get_file_version(self.country_date_assessed)

        self.assessment_header_2018_html = self.assessment_header_template(
            report_by=report_by_2018,
            assessor_list=self.assessor_list,
            assessors=assessors_2018,
            assess_date=assess_date_2018,
            source_file=source_file_2018,
            show_edit_assessors=show_edit_assessors,
            show_file_version=self.show_file_version,
            file_version=file_version
        )

        return self.index()


@implementer(INationaldescriptorArticleViewCrossCutting)
class NationalDescriptorArticleViewCompleteness(
        NationalDescriptorArticleViewCrossCutting):

    assessment_data_2018_tpl = Template(
        './pt/assessment-data-2022-completeness.pt')
    show_file_version = False
    enable_pdf_download = True

    @property
    def article(self):
        return self.context._article

    @property
    def descriptor_title(self):
        return 'Completeness'

    @property
    def country_region_code(self):
        return 'Completeness'

    @property
    def descriptor(self):
        return 'Completeness'

    @property
    def descriptor_obj(self):
        return 'Completeness'

    @property
    def muids(self):
        return []

    @property
    def title(self):
        return u"Commission assessment / {} / 2022 / {}".format(
            self.article, self.country_title,
        )


class NationalDescriptorArticleView2012(NationalDescriptorArticleView):
    """ NationalDescriptorArticleView2012 """

    @property
    def title(self):
        return u"Commission assessment / {} / 2012 / {} / {} / {} ".format(
            self.article,
            self.descriptor_title,
            self.country_title,
            self.country_region_name,
        )


class NationalDescriptorArticleView2016(NationalDescriptorArticleView):
    """ NationalDescriptorArticleView2016 """

    assessment_header_template = Template('./pt/assessment-header-2016.pt')
    assessment_data_2012_tpl = Template('./pt/assessment-data-2016.pt')
    recommendations_template = Template('./pt/recommendation-data-2016.pt')

    @property
    def title(self):
        return u"Commission assessment / {} / 2016 / {} / {} / {} ".format(
            self.article,
            self.descriptor_title,
            self.country_title,
            self.country_region_name,
        )

    def convertWIPT(self, text):
        return convertWebIntelligentPlainTextToHtml(text)

    def get_conclusion_color(self, score):
        try:
            score = int(score)
        except Exception:
            pass

        conclusion_color = CONCLUSION_COLOR_TABLE.get(score, 0)

        return conclusion_color

    def __call__(self):
        alsoProvides(self.request, IDisableCSRFProtection)

        # Assessment data 2012
        # country_name = self._country_folder.title

        report_type = 'Commission assessment of MS report'
        msfd_article = 'Art. 16 assessment of Art. 13 (2016)'
        ges_descriptor = self.descriptor_obj.title
        report_on_ms = self.country_name
        region_subregion = self.country_region_name
        based_on_report = ('https://cdr.eionet.europa.eu/{}/eu/msfd8910'
                           .format(self.country_code.lower()))
        report_by = 'Milieu'
        report_date = '2018-04-13'

        try:
            assessments_2012 = get_assessment_data_2016_art1314(
                self.country_code,
                self.descriptor_title,
                self.article.replace('Art', ''),
                self.country_region_code
            )
            assessments_overall = get_assessment_data_2016_art1314_overall(
                self.country_code,
                self.descriptor_title,
                self.country_region_code
            )
            self.assessment_data_2016 = self.assessment_data_2012_tpl(
                data=assessments_2012,
                data_overall=assessments_overall
            )
            report_access = assessments_2012[0].SourceFile

        except Exception:
            logger.exception(COULD_NOT_GET_ASSESSMENT_DATA_FOR_2012)
            self.assessment_data_2016 = NOT_FOUND
            report_access = NOT_FOUND

        # Recommendations
        recommendations = get_recommendation_data_2016_art1314(
            self.country_code,
            self.descriptor_title
        )
        general_rec, descr_rec = self._split_recommendations(recommendations)

        self.recommendations_data_2016 = self.recommendations_template(
            general_rec=general_rec,
            descr_rec=descr_rec
        )

        # Recommendation header
        if descr_rec or general_rec:
            self.recommendations_header_2016 = self.assessment_header_template(
                report_type='Commission recommendations to MS',
                msfd_article=msfd_article,
                ges_descriptor=ges_descriptor,
                report_on_ms=report_on_ms,
                region_subregion=region_subregion,
                based_on_report=based_on_report,
                report_by='Commission',
                assess_date='2018-07-31',
                report_access='https://eur-lex.europa.eu/legal-content/PL/TXT/?uri=CELEX:52018SC0393'
            )
        else:
            self.recommendations_header_2016 = ''

        # Assessment header 2016
        self.assessment_header_2016 = self.assessment_header_template(
            report_type=report_type,
            msfd_article=msfd_article,
            ges_descriptor=ges_descriptor,
            report_on_ms=report_on_ms,
            region_subregion=region_subregion,
            based_on_report=based_on_report,
            report_by=report_by,
            assess_date=report_date,
            report_access=report_access
        )

        return self.index()

    def _append_art13_recommendation(self, rec, general_rec, descr_rec):
        """Sort an Art13 recommendation into its list"""

        if rec.Descriptors == 'General':
            general_rec.append(rec)
        elif rec.Descriptors != 'Exceptions':
            descr_rec.append(rec)

    def _split_recommendations(self, recommendations):
        """Split the recommendations in general and descriptor ones"""

        general_rec = []
        descr_rec = []

        for rec in recommendations:
            if self.article == 'Art13':
                self._append_art13_recommendation(
                    rec, general_rec, descr_rec)
            elif self.article == 'Art14' and rec.Descriptors == 'Exceptions':
                general_rec.append(rec)

        return general_rec, descr_rec


@implementer(INationaldescriptorSecondaryArticleView)
class NationalDescriptorSecondaryArticleView(NationalDescriptorArticleView):
    """"""

    assessment_data_2018_tpl = Template(
        './pt/assessment-data-2018-secondary.pt'
    )
    assessment_header_template = Template(
        './pt/assessment-header-secondary.pt'
    )

    pdf_assessments = _extract_pdf_assessments()

    _descriptor = 'Not linked'

    @property
    def country_region_code(self):
        return 'No region'

    @property
    def descriptor_obj(self):
        return 'Not linked'

    @property
    def has_assessment(self):
        """ Article 7 will be not assessed, we do not show the 2018 and
        2012 assessment tables
        """

        if self.article == 'Art7':
            return False

        return True

    def source_pdf_assessment(self):
        for row in self.pdf_assessments:
            country = row[0]
            if country != self.country_code:
                continue

            article = row[1]
            if article != self.article:
                continue

            url = row[2]

            return url

        return None

    def __call__(self):
        alsoProvides(self.request, IDisableCSRFProtection)

        if 'assessor' in self.request.form:
            assessors = self.request.form['assessor']

            if isinstance(assessors, list):
                assessors = ', '.join(assessors)
            self.context.saved_assessment_data.ass_new = assessors

        # BBB:

        context = self.context

        if not hasattr(context, 'saved_assessment_data') or \
                not isinstance(context.saved_assessment_data, PersistentList):
            context.saved_assessment_data = AssessmentData()

        # Assessment data 2012
        # descriptor_criterions = get_descriptor(self.descriptor).criterions
        descriptor_criterions = []

        country_name = self._country_folder.title

        try:
            db_data_2012 = get_assessment_data_2012_db(
                country_name,
                self.descriptor,
                self.article
            )
            assessments_2012 = filter_assessment_data_2012(
                db_data_2012,
                self.country_region_code,
                descriptor_criterions,
            )
            self.assessment_data_2012 = self.assessment_data_2012_tpl(
                data=assessments_2012
            )

            if assessments_2012.get(country_name):
                score_2012 = assessments_2012[country_name].score
                conclusion_2012 = assessments_2012[country_name].overall_ass
            else:       # fallback
                ctry = list(assessments_2012.keys())[0]
                score_2012 = assessments_2012[ctry].score
                conclusion_2012 = assessments_2012[ctry].overall_ass

            report_by, assessors, assess_date, source_file = \
                self.get_assessment_head_data_2012(self.article,
                                                   self.country_region_code,
                                                   self._country_folder.id)
        except Exception:
            logger.exception(COULD_NOT_GET_ASSESSMENT_DATA_FOR_2012)
            self.assessment_data_2012 = ''
            score_2012 = 100
            conclusion_2012 = NOT_FOUND
            report_by, assessors, assess_date, source_file = [
                NOT_FOUND] * 3 + [(NOT_FOUND, '')]

        # Assessment header 2012

        self.assessment_header_2012 = self.assessment_header_template(
            report_by=report_by,
            assessor_list=[],
            assessors=assessors,
            assess_date=assess_date,
            source_file=source_file,
            show_edit_assessors=False,
            show_file_version=False,
        )

        # Assessment data 2018
        data = self.context.saved_assessment_data.last()
        elements = self.questions[0].get_all_assessed_elements(
            self.descriptor_obj,
            country_name=self.country_name,
            country_code=self.country_code
        )
        article_weights = ARTICLE_WEIGHTS
        assessment = format_assessment_data(
            self.article,
            elements,
            self.questions,
            self.muids,
            data,
            self.descriptor_obj,
            article_weights,
            self
        )

        score_2012 = int(round(score_2012))
        conclusion_2012_color = CONCLUSION_COLOR_TABLE.get(score_2012, 0)
        change = int(
            assessment.phase_overall_scores
            .get_range_index_for_phase('adequacy') - score_2012
        )

        self.assessment_data_2018_html = self.assessment_data_2018_tpl(
            assessment=assessment,
            score_2012=score_2012,
            conclusion_2012=conclusion_2012,
            conclusion_2012_color=conclusion_2012_color,
            change_since_2012=change,
            can_comment=self.can_comment
        )

        # Assessment header 2018
        report_by_2018 = u'Commission'
        # assessors_2018 = self.context.saved_assessment_data.assessors
        assessors_2018 = getattr(
            self.context.saved_assessment_data, 'ass_new', NOT_ASSESSED
        )
        assess_date_2018 = data.get('assess_date', NOT_ASSESSED_2)
        source_file_2018 = (TO_BE_ADDEDD, '.')

        can_edit = self.check_permission(WISE_MSFD_EDIT_ASSESSMENT)
        show_edit_assessors = self.assessor_list and can_edit

        self.assessment_header_2018_html = self.assessment_header_template(
            report_by=report_by_2018,
            assessor_list=self.assessor_list,
            assessors=assessors_2018,
            assess_date=assess_date_2018,
            source_file=source_file_2018,
            show_edit_assessors=show_edit_assessors,
            show_file_version=False,
        )

        return self.index()

    @property
    def title(self):
        return u"Commission assessment: {} / {} / 2018".format(
            self.country_title,
            self.article,
        )


RE_REGION_NORM = re.compile(r'^[A-Z]{3}\s')


class AssessmentPDFMixin(object):
    assessment_data_2018_tpl = Template('./pt/assessment-data-2022.pt')
    show_file_version = False
    pdf_template = Template("./pt/assessment-pdf.pt")
    enable_pdf_download = True

    def pdf_name(self):
        fname = "{}-{}-{}-{}-{}".format(
            self.country_name, self.country_region_code, self.descriptor,
            self.article, str(datetime.now().date())
        )

        return fname

    def _get_toc(self):
        xsl_file = resource_filename(WISE_MSFD, 'data/pdf_toc.xsl'),

        toc = {"xsl-style-sheet": xsl_file}

        return toc

    def _get_css(self):
        return [
            resource_filename(WISE_MSFD,
                              'static/wise/dist/css/compliance.css'),
            resource_filename(WISE_MSFD,
                              'static/wise/dist/css/pdf_export.css'),
        ]

    def pdf_html(self):
        return self.pdf_template()

    def download_pdf(self):
        options = {
            'margin-top': C_0_5IN,
            'margin-right': C_0_5IN,
            'margin-bottom': C_0_5IN,
            'margin-left': C_0_5IN,
            'footer-font-size': '7',
            'footer-right': '[page]',
            'encoding': "UTF-8",
            'load-error-handling': 'ignore',
            # 'load-media-error-handling': 'ignore'
        }
        css = self._get_css()
        # cover = ""  # self._get_cover()
        toc = self._get_toc()
        path_wkhtmltopdf = '/plone/instance/parts/wkhtmltopdf/wkhtmltopdf'
        config = pdfkit.configuration(wkhtmltopdf=path_wkhtmltopdf)

        doc = pdfkit.from_string(
            self.pdf_html(), False, options=options,
            cover="",
            toc=toc,
            css=css,
            cover_first=True,
            configuration=config
        )
        sh = self.request.response.setHeader

        sh('Content-Type', 'application/pdf')

        sh('Content-Disposition',
           'attachment; filename=%s.pdf' % self.pdf_name())

        return doc


@implementer(ICountryStartAssessments)
class NatDescCountryOverviewAssessments(NationalDescriptorCountryOverview,
                                        MSFDReportingHistoryMixin,
                                        AssessmentPDFMixin):
    """ Class declaration needed to be able to override HTML head title """

    questions = NAT_DESC_QUESTIONS
    pdf_template = Template("./pt/assessment-pdf.pt")
    pdf_template_cross = Template("./pt/assessment-pdf-cross.pt")
    pdf_template_completeness = Template("./pt/assessment-pdf-completeness.pt")

    def get_url_art12_2012(self):
        article = 'Article 12 (Art.8-9-10)'
        country_code = self.country_code
        report_type = COMMISSION_TECHNICAL_ASSESSMENT_NATIONAL
        task_product = 'Assessment of 2012 Art. 8-9-10 reports'

        return self.get_msfd_url(article, country_code,
                                 report_type, task_product)

    def get_url_art12_2014(self):
        article = 'Article 12 (Art.11)'
        country_code = self.country_code
        report_type = COMMISSION_TECHNICAL_ASSESSMENT_NATIONAL
        task_product = 'Assessment of 2014 Art. 11 reports'

        return self.get_msfd_url(article, country_code,
                                 report_type, task_product)

    def get_url_art12_2016(self):
        article = 'Article 16 (Art.13-14)'
        country_code = self.country_code
        report_type = COMMISSION_TECHNICAL_ASSESSMENT_NATIONAL
        task_product = 'Assessment of 2016 Art. 13-14 reports'

        return self.get_msfd_url(article, country_code,
                                 report_type, task_product)

    def pdf_name(self):
        fname = "{}-{}".format(
            self.country_name, str(datetime.now().date())
        )

        return fname

    def descriptor_obj(self, descriptor):
        from wise.msfd.gescomponents import get_descriptor
        return get_descriptor(descriptor.upper())

    def pdf_html(self):
        result = []

        region_folder = self.get_regions()[0]

        result.append(
            "<h1>{} - Assessment of PoM</h1>".format(self.country_name))

        # cross cutting here
        result.append("<h2>1. {}</h2>".format("Cross cutting"))
        cross_cutting_folder = self.context['cross-cutting-2022']

        data = cross_cutting_folder.saved_assessment_data.last()
        elements = self.questions['Art1314CrossCutting'][0].get_all_assessed_elements(
            'DCrossCutting',
            muids=[]  # self.muids
        )

        article_weights = ARTICLE_WEIGHTS
        self.section = ''
        assessment = format_assessment_data_2022(
            'Art1314CrossCutting',
            elements,
            self.questions['Art1314CrossCutting'],
            [],
            data,
            'DCrossCutting',
            article_weights,
            self
        )
        assessment_formatted = assessment
        progress_assessment = data.get(
            "{}_{}".format('Art1314CrossCutting', "progress"), "-")

        result.append(self.pdf_template_cross(
            assessment_formatted=assessment_formatted,
            progress_assessment=progress_assessment))

        # art13 completeness here
        result.append("<h2>2. {}</h2>".format("Article 13 completeness"))

        completeness_folder = self.context['art13-completeness-2022']

        data = completeness_folder.saved_assessment_data.last()
        elements = self.questions['Art13Completeness'][0].get_all_assessed_elements(
            'Completeness',
            muids=[]  # self.muids
        )

        article_weights = ARTICLE_WEIGHTS
        self.section = ''
        assessment = format_assessment_data_2022(
            'Art13Completeness',
            elements,
            self.questions['Art13Completeness'],
            [],
            data,
            'Completeness',
            article_weights,
            self
        )
        assessment_formatted = assessment
        structure = data.get(
            "{}_{}".format('Art13Completeness', "structure"), "-")

        result.append(self.pdf_template_completeness(
            assessment_formatted=assessment_formatted,
            article='Art13Completeness',
            structure=structure))

        # art 13 per descriptor
        result.append("<h2>3. {}</h2>".format("Article 13 per descriptor"))

        for descr_id, descriptor_folder in region_folder.contentItems():
            if descr_id == 'd1':
                continue

            result.append("<h3>{}</h3>".format(descr_id.upper()))
            if descr_id.startswith('d1.'):
                art13_folder = region_folder['d1.1']['art13']
            else:
                art13_folder = descriptor_folder['art13']

            data = art13_folder.saved_assessment_data.last()

            elements = self.questions['Art13'][0].get_all_assessed_elements(
                self.descriptor_obj(descr_id),
                muids=[]  # self.muids
            )

            article_weights = ARTICLE_WEIGHTS
            self.section = ''
            assessment = format_assessment_data_2022(
                'Art13',
                elements,
                self.questions['Art13'],
                [],
                data,
                self.descriptor_obj(descr_id),
                article_weights,
                self
            )
            assessment_formatted = assessment
            progress_assessment = data.get(
                "{}_{}".format('Art13', "progress"), "-")

            result.append(self.pdf_template(
                assessment_formatted=assessment_formatted,
                article='Art13',
                progress_assessment=progress_assessment))

        # art14 completeness here
        result.append("<h2>4. {}</h2>".format("Article 14 completeness"))

        completeness_folder = self.context['art14-completeness-2022']

        data = completeness_folder.saved_assessment_data.last()
        elements = self.questions['Art14Completeness'][0].get_all_assessed_elements(
            'Completeness',
            muids=[]  # self.muids
        )

        article_weights = ARTICLE_WEIGHTS
        self.section = ''
        assessment = format_assessment_data_2022(
            'Art14Completeness',
            elements,
            self.questions['Art14Completeness'],
            [],
            data,
            'Completeness',
            article_weights,
            self
        )
        assessment_formatted = assessment
        progress_assessment = data.get(
            "{}_{}".format('Art14Completeness', "progress"), "-")

        result.append(self.pdf_template_completeness(
            assessment_formatted=assessment_formatted,
            article='Art14Completeness',
            progress_assessment=progress_assessment))

        # art 14 per descriptor
        result.append("<h2>5. {}</h2>".format("Article 14 per descriptor"))

        for descr_id, descriptor_folder in region_folder.contentItems():
            if descr_id == 'd1':
                continue

            result.append("<h3>{}</h3>".format(descr_id.upper()))
            if descr_id.startswith('d1.'):
                art14_folder = region_folder['d1.1']['art14']
            else:
                art14_folder = descriptor_folder['art14']

            data = art14_folder.saved_assessment_data.last()
            elements = self.questions['Art14'][0].get_all_assessed_elements(
                self.descriptor_obj(descr_id),
                muids=[]  # self.muids
            )

            article_weights = ARTICLE_WEIGHTS
            self.section = ''
            assessment = format_assessment_data_2022(
                'Art14',
                elements,
                self.questions['Art14'],
                [],
                data,
                self.descriptor_obj(descr_id),
                article_weights,
                self
            )
            assessment_formatted = assessment
            progress_assessment = data.get(
                "{}_{}".format('Art14', "progress"), "-")

            result.append(self.pdf_template(
                assessment_formatted=assessment_formatted,
                article='Art14',
                progress_assessment=progress_assessment))

        return "".join(result)

    def __call__(self):
        if 'download_pdf' in self.request.form:
            return self.download_pdf()

        return self.index()
