# pylint: skip-file
from __future__ import absolute_import
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from z3c.form.browser.checkbox import CheckBoxFieldWidget
from z3c.form.field import Fields

from wise.msfd.search import interfaces
from wise.msfd import db, sql2018
from wise.msfd.base import EmbeddedForm
from wise.msfd.utils import db_objects_to_dict
from wise.msfd.search.base import ItemDisplayForm
from wise.msfd.search.utils import register_form_art18, register_form_art1318

ARTICLE_18_PROGRESS_ON_THE_IMPLEMENTATION_OF_POM = 'Article 18 - Progress on the implementation of PoM'


class StartArticle18Form(EmbeddedForm):
    """ Start form for Article 18 (kept for backward compat)
    """

    record_title = title = ARTICLE_18_PROGRESS_ON_THE_IMPLEMENTATION_OF_POM
    session_name = '2018'

    fields = Fields(interfaces.IStartArticle18)

    def get_subform(self, klass=None):
        klass = self.data.get('reporting_period')
        session_name = klass.session_name
        db.threadlocals.session_name = session_name

        return klass(self, self.request)


class Article18DataType2022Form(EmbeddedForm):
    """ Subform for Article 18 data type selection - 2022 reporting
    """

    record_title = ARTICLE_18_PROGRESS_ON_THE_IMPLEMENTATION_OF_POM
    title = '2022 reporting exercise'
    session_name = '2018'

    fields = Fields(interfaces.IStartArticle18DataType)

    def get_subform(self, klass=None):
        klass = self.data.get('data_type')

        return klass(self, self.request)


class A18MeasureProgressDisplay(ItemDisplayForm):
    title = "Measure Progress display"

    extra_data_template = ViewPageTemplateFile('../pt/extra-data-pivot.pt')
    mapper_class = sql2018.ART18MeasureProgres
    css_class = 'left-side-form'

    blacklist_labels = ('MeasureCode', )

    reported_date_info = {
        'mapper_class': sql2018.ReportedInformation,
        'col_import_id': 'Id',
        'col_import_time': 'ReportingDate'
    }

    def get_reported_date(self):
        return self.get_reported_date_2018()

    def get_import_id(self):
        import_id = self.item.IdReportedInformation

        return import_id

    @db.use_db_session('2018')
    def get_current_country(self):
        report_id = self.item.IdReportedInformation

        _, res = db.get_related_record(
            sql2018.ReportedInformation,
            'Id',
            report_id
        )

        country = self.print_value(res.CountryCode, 'CountryCode')

        return country

    @db.use_db_session('2018')
    def download_results(self):
        mc_descr = sql2018.ART18MeasureProgressDescriptor
        mc_countries = sql2018.ReportedInformation

        countries = self.get_form_data_by_key(self, 'member_states')
        ges_comps = self.get_form_data_by_key(self, 'ges_component')

        conditions = []

        if countries:
            conditions.append(mc_countries.CountryCode.in_(countries))

        count, report_ids = db.get_all_records(
            mc_countries,
            *conditions,
            raw=True
        )
        report_ids = [x.Id for x in report_ids]

        conditions = []
        if ges_comps:
            conditions.append(mc_descr.DescriptorCode.in_(ges_comps))

        count, measure_progress_ids = db.get_all_records(
            mc_descr,
            *conditions,
            raw=True
        )
        measure_progress_ids = [
            x.IdMeasureProgress
            for x in measure_progress_ids
        ]

        count, measure_prog = db.get_all_records(
            self.mapper_class,
            self.mapper_class.IdReportedInformation.in_(report_ids),
            self.mapper_class.Id.in_(measure_progress_ids),
            raw=True
        )
        id_measure = [x.Id for x in measure_prog]

        count, measure_prog_descr = db.get_all_records(
            mc_descr,
            mc_descr.IdMeasureProgress.in_(id_measure),
            raw=True
        )

        xlsdata = [
            ('ART18MeasureProgres', measure_prog),  # worksheet title, row data
            ('ART18MeasureProgressDescriptor', measure_prog_descr),
        ]

        return xlsdata

    @db.use_db_session('2018')
    def get_db_results(self):
        page = self.get_page()
        mc_descr = sql2018.ART18MeasureProgressDescriptor
        mc_countries = sql2018.ReportedInformation

        countries = self.get_form_data_by_key(self, 'member_states')
        ges_comps = self.get_form_data_by_key(self, 'ges_component')

        conditions = []

        if countries:
            conditions.append(mc_countries.CountryCode.in_(countries))

        count, report_ids = db.get_all_records(
            mc_countries,
            *conditions
        )
        report_ids = [x.Id for x in report_ids]

        conditions = []
        if ges_comps:
            conditions.append(mc_descr.DescriptorCode.in_(ges_comps))

        count, measure_progress_ids = db.get_all_records(
            mc_descr,
            *conditions
        )
        measure_progress_ids = [
            x.IdMeasureProgress
            for x in measure_progress_ids
        ]

        item = db.get_item_by_conditions(
            self.mapper_class,
            'Id',
            self.mapper_class.IdReportedInformation.in_(report_ids),
            self.mapper_class.Id.in_(measure_progress_ids),
            page=page
        )

        return item

    @db.use_db_session('2018')
    def get_extra_data(self):
        if not self.item:
            return {}

        mc = sql2018.ART18MeasureProgressDescriptor
        excluded_columns = ('IdMeasureProgress', )
        res = []
        id_measure = self.item.Id

        count, data = db.get_all_records(
            mc,
            mc.IdMeasureProgress == id_measure
        )

        data = db_objects_to_dict(data, excluded_columns)
        res.append(('Descriptor', {'': data}))

        return res


class A18CategoryDisplay(ItemDisplayForm):
    title = "Measure Progress display"

    extra_data_template = ViewPageTemplateFile('../pt/extra-data-pivot.pt')
    mapper_class = sql2018.ART18Category1bNotWFD
    css_class = 'left-side-form'

    reported_date_info = {
        'mapper_class': sql2018.ReportedInformation,
        'col_import_id': 'Id',
        'col_import_time': 'ReportingDate'
    }

    def get_reported_date(self):
        return self.get_reported_date_2018()

    def get_import_id(self):
        import_id = self.item.IdReportedInformation

        return import_id

    @db.use_db_session('2018')
    def get_current_country(self):
        report_id = self.item.IdReportedInformation

        _, res = db.get_related_record(
            sql2018.ReportedInformation,
            'Id',
            report_id
        )

        country = self.print_value(res.CountryCode, 'CountryCode')

        return country

    @db.use_db_session('2018')
    def download_results(self):
        mc_countries = sql2018.ReportedInformation
        mc_measure = sql2018.ART18Category1bNotWFDMeasure

        countries = self.get_form_data_by_key(self, 'member_states')
        ges_comps = self.get_form_data_by_key(self, 'ges_component')
        conditions = []

        if countries:
            conditions.append(mc_countries.CountryCode.in_(countries))

        count, report_ids = db.get_all_records(
            mc_countries,
            *conditions,
            raw=True
        )
        report_ids = [x.Id for x in report_ids]

        conditions = [self.mapper_class.IdReportedInformation.in_(report_ids)]

        if ges_comps:
            conditions.append(self.mapper_class.Descriptor.in_(ges_comps))

        count, category = db.get_all_records(
            self.mapper_class,
            *conditions,
            raw=True
        )
        id_category = [x.Id for x in category]

        count, category_measure = db.get_all_records(
            mc_measure,
            mc_measure.IdCategory1bNotWFD.in_(id_category),
            raw=True
        )

        xlsdata = [
            ('ART18Category1bNotWFD', category),  # worksheet title, row data
            ('ART18Category1bNotWFDMeasure', category_measure),
        ]

        return xlsdata

    @db.use_db_session('2018')
    def get_db_results(self):
        page = self.get_page()

        mc_countries = sql2018.ReportedInformation

        countries = self.get_form_data_by_key(self, 'member_states')
        ges_comps = self.get_form_data_by_key(self, 'ges_component')

        conditions = []

        if countries:
            conditions.append(mc_countries.CountryCode.in_(countries))

        count, report_ids = db.get_all_records(
            mc_countries,
            *conditions
        )
        report_ids = [x.Id for x in report_ids]

        conditions = [self.mapper_class.IdReportedInformation.in_(report_ids)]

        if ges_comps:
            conditions.append(self.mapper_class.Descriptor.in_(ges_comps))

        item = db.get_item_by_conditions(
            self.mapper_class,
            'Id',
            *conditions,
            page=page
        )

        return item

    @db.use_db_session('2018')
    def get_extra_data(self):
        if not self.item:
            return {}

        mc = sql2018.ART18Category1bNotWFDMeasure
        excluded_columns = ('Id', 'IdCategory1bNotWFD')
        res = []
        id_category = self.item.Id

        count, data = db.get_all_records(
            mc,
            mc.IdCategory1bNotWFD == id_category
        )

        data = db_objects_to_dict(data, excluded_columns)
        res.append(('Category 1b not WFD measure', {'': data}))

        return res


@register_form_art18
class A18MeasureProgressForm(EmbeddedForm):
    """"""
    record_title = "Article 18 (Measure Progress)"
    title = "Measure Progress"
    display_klass = A18MeasureProgressDisplay
    mapper_class = sql2018.ART18MeasureProgres

    session_name = '2018'

    fields = Fields(interfaces.ICountryCode)
    fields['member_states'].widgetFactory = CheckBoxFieldWidget

    def get_subform(self, klass=None):
        return A18DescriptorForm(self, self.request)

    @db.use_db_session('2018')
    def get_ges_components(self):
        mc = sql2018.ART18MeasureProgres
        mc_descr = sql2018.ART18MeasureProgressDescriptor
        mc_countries = sql2018.ReportedInformation

        conditions = []

        countries = self.get_form_data_by_key(self, 'member_states')

        if countries:
            conditions.append(mc_countries.CountryCode.in_(countries))

        count, measure_progress = db.get_all_records_outerjoin(
            mc,
            mc_countries,
            *conditions
        )
        measure_progress_ids = [x.Id for x in measure_progress]

        count, ges_components = db.get_all_records(
            mc_descr,
            mc_descr.IdMeasureProgress.in_(measure_progress_ids)
        )
        ges_components = set([x.DescriptorCode for x in ges_components])

        return ges_components


@register_form_art18
class A18CategoryForm(EmbeddedForm):
    """"""
    record_title = ("Article 18 (Measures of category 1b that are not related " +
                    "to the Water Framework Directive (WFD))")

    title = "Category 1b not WFD measure"
    display_klass = A18CategoryDisplay
    mapper_class = sql2018.ART18Category1bNotWFD

    fields = Fields(interfaces.ICountryCode)
    fields['member_states'].widgetFactory = CheckBoxFieldWidget

    def get_subform(self, klass=None):
        return A18DescriptorForm(self, self.request)

    @db.use_db_session('2018')
    def get_ges_components(self):
        mc_countries = sql2018.ReportedInformation

        conditions = []

        countries = self.get_form_data_by_key(self, 'member_states')

        if countries:
            conditions.append(mc_countries.CountryCode.in_(countries))

        count, category_ids = db.get_all_records_outerjoin(
            self.mapper_class,
            mc_countries,
            *conditions
        )
        ges_components = set([x.Descriptor for x in category_ids])

        return ges_components


class A18DescriptorForm(EmbeddedForm):
    """"""
    fields = Fields(interfaces.IGESComponentsA18)
    fields['ges_component'].widgetFactory = CheckBoxFieldWidget

    def get_subform(self, klass=None):
        klass = self.context.display_klass

        return klass(self, self.request)


@register_form_art1318
class Article18_2022Form(EmbeddedForm):
    """Bridge: Article 18 - 2022"""
    record_title = title = ARTICLE_18_PROGRESS_ON_THE_IMPLEMENTATION_OF_POM
    session_name = '2018'

    fields = Fields()

    def update(self):
        super(EmbeddedForm, self).update()
        self.data, errors = self.extractData()
        subform = self.get_subform()
        if subform is not None:
            self.subform = subform

    def get_subform(self, klass=None):
        return Article18DataType2022Form(self, self.request)
