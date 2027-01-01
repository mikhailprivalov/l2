from django.db import models


class PatientEncounter(models.Model):
    ecp_created = models.BooleanField(default=False, blank=True)
    appeal_date = models.DateField(blank=True, null=True, default=None, db_index=True)
    appeal_time = models.TimeField(blank=True, null=True, default=None)
    patient_fio = models.CharField(max_length=255, blank=True, default='')
    birth_date = models.DateField(blank=True, null=True, default=None)
    address = models.CharField(max_length=512, blank=True, default='')
    referred_by = models.CharField(max_length=255, blank=True, default='')
    department = models.CharField(max_length=255, blank=True, default='')
    attachment = models.CharField(max_length=255, blank=True, default='')
    ds_referral = models.CharField(max_length=512, blank=True, default='')
    ds_final = models.CharField(max_length=512, blank=True, default='')
    organization = models.CharField(max_length=64, blank=True, default='')
    enp = models.CharField(max_length=64, blank=True, default='')
    note = models.TextField(blank=True, default='')
    who_created = models.ForeignKey('users.DoctorProfile', null=True, blank=True, related_name='created_patient_encounters', on_delete=models.SET_NULL)
    who_deleted = models.ForeignKey('users.DoctorProfile', null=True, blank=True, related_name='deleted_patient_encounters', on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['appeal_date', 'appeal_time', 'id']


class PatientEncounterHistory(models.Model):
    encounter = models.ForeignKey(PatientEncounter, related_name='history', on_delete=models.CASCADE)
    changes = models.JSONField(default=dict, blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['changed_at', 'id']


class XrayJournalEntry(models.Model):
    entry_date = models.DateField(unique=True, db_index=True)
    col2 = models.TextField(blank=True, default='')
    col3 = models.TextField(blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['entry_date']


class XrayJournalEntryHistory(models.Model):
    entry = models.ForeignKey(XrayJournalEntry, related_name='history', null=True, blank=True, on_delete=models.SET_NULL)
    entry_date = models.DateField(db_index=True)
    who = models.ForeignKey('users.DoctorProfile', related_name='xray_journal_changes', null=True, blank=True, on_delete=models.SET_NULL)
    changes = models.JSONField(default=dict, blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['changed_at', 'id']
