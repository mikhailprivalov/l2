from django.contrib import admin
from hospitals import models


class RefHospitals(admin.ModelAdmin):
    list_display = (
        'title',
        'short_title',
        'code_tfoms',
        'is_default',
        'json_result_auto_export',
    )
    list_display_links = (
        'title',
        'short_title',
        'code_tfoms',
        'is_default',
    )
    list_filter = (
        'json_result_auto_export',
        'is_default',
        'hide',
        'append_paraclinic_file_images_to_result_pdf',
        'only_services_with_hospital_synonym',
    )
    search_fields = ('title',)
    autocomplete_fields = ('client', 'default_fin_source', 'pdf_confirm_profile')


class ResHospitalsGroup(admin.ModelAdmin):
    filter_horizontal = ('hospital', 'research')


class ResDisableIstochnikiFinansirovaniya(admin.ModelAdmin):
    list_display = (
        'hospital',
        'fin_source',
    )
    list_display_links = (
        'hospital',
        'fin_source',
    )
    search_fields = ('hospital__title',)
    autocomplete_fields = ('hospital',)


class RefHospitalParams(admin.ModelAdmin):
    list_display = (
        'hospital',
        'param_title',
        'param_value',
    )
    list_display_links = (
        'hospital',
        'param_title',
        'param_value',
    )
    search_fields = ('hospital__title',)
    autocomplete_fields = ('hospital',)


class ResTitleResearchHospital(admin.ModelAdmin):
    list_display = ('title',)
    search_fields = ('title',)
    filter_horizontal = ('hospital', 'research')


admin.site.register(models.Hospitals, RefHospitals)
admin.site.register(models.HospitalParams, RefHospitalParams)
admin.site.register(models.HospitalsGroup, ResHospitalsGroup)
admin.site.register(models.DisableIstochnikiFinansirovaniya, ResDisableIstochnikiFinansirovaniya)
admin.site.register(models.TitleResearchHospital, ResTitleResearchHospital)
