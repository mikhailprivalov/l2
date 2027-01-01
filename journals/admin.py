from django.contrib import admin

from journals.models import PatientEncounter, PatientEncounterHistory

admin.site.register(PatientEncounter)
admin.site.register(PatientEncounterHistory)
