from django.contrib import admin

from journals.models import PatientEncounter, PatientEncounterHistory, XrayJournalEntry, XrayJournalEntryHistory

admin.site.register(PatientEncounter)
admin.site.register(PatientEncounterHistory)
admin.site.register(XrayJournalEntry)
admin.site.register(XrayJournalEntryHistory)
