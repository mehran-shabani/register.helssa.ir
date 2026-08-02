import json
from datetime import datetime, timezone as datetime_timezone
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from .models import Patient, SiteSettings, SMSMessageLog, VisitEvent


class ImportPhpMyAdminJsonTests(TestCase):
    maxDiff = None

    def _write_export(self, directory, *, metadata='{"page_view": true}'):
        payload = [
            {"type": "header", "version": "5.2.2"},
            {
                "type": "table",
                "name": "auth_user",
                "data": [
                    {
                        "id": "99",
                        "username": "must-not-be-imported",
                        "password": "sensitive-hash",
                    }
                ],
            },
            {
                "type": "table",
                "name": "patients_patient",
                "data": [
                    {
                        "id": "101",
                        "first_name": "علی",
                        "last_name": "آزمایشی",
                        "mobile": "09123456789",
                        "national_code": "0012345678",
                        "done_sms_sent": "1",
                        "created_at": "2026-07-19 10:48:59.217779",
                    }
                ],
            },
            {
                "type": "table",
                "name": "patients_sitesettings",
                "data": [{"id": "1", "community_base_count": "1400"}],
            },
            {
                "type": "table",
                "name": "patients_smsmessagelog",
                "data": [
                    {
                        "id": "201",
                        "mobile": "09123456789",
                        "template": "register",
                        "token": "علی_آزمایشی",
                        "status": "success",
                        "response": "{}",
                        "error": "",
                        "created_at": "2026-07-19 10:49:00.000000",
                        "patient_id": "101",
                    }
                ],
            },
            {
                "type": "table",
                "name": "patients_visitevent",
                "data": [
                    {
                        "id": "301",
                        "visitor_id": "73fa45af-906f-42d4-bd23-4dfb58dccb6a",
                        "session_key": "session",
                        "event_type": "page_view",
                        "method": "GET",
                        "path": "/",
                        "query_string": "",
                        "referrer": "",
                        "user_agent": "browser",
                        "ip_hash": "hash",
                        "status_code": "200",
                        "metadata": metadata,
                        "created_at": "2026-07-19 10:50:00.000000",
                        "patient_id": "101",
                        "masked_ip": "192.0.2.0",
                        "ip_address": None,
                        "device_type": "desktop",
                        "browser": "Test",
                        "os": "TestOS",
                        "is_bot": "0",
                        "utm_source": "",
                        "utm_medium": "",
                        "utm_campaign": "",
                        "utm_content": "",
                        "utm_term": "",
                    }
                ],
            },
        ]
        path = Path(directory) / "export.json"
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return path

    @patch("patients.sms_tasks.enqueue_register_sms")
    def test_imports_only_patients_tables_and_preserves_values(self, enqueue_sms):
        with TemporaryDirectory() as directory:
            export_path = self._write_export(directory)
            output = StringIO()
            call_command("import_phpmyadmin_json", export_path, stdout=output)

        patient = Patient.objects.get(pk=101)
        self.assertEqual(patient.first_name, "علی")
        self.assertTrue(patient.done_sms_sent)
        self.assertEqual(
            patient.created_at,
            datetime(2026, 7, 19, 10, 48, 59, 217779, tzinfo=datetime_timezone.utc),
        )
        self.assertEqual(SiteSettings.objects.get(pk=1).community_base_count, 1400)
        self.assertEqual(SMSMessageLog.objects.get(pk=201).patient_id, patient.pk)
        visit = VisitEvent.objects.get(pk=301)
        self.assertEqual(visit.patient_id, patient.pk)
        self.assertEqual(visit.metadata, {"page_view": True})
        self.assertFalse(visit.is_bot)
        self.assertFalse(
            get_user_model().objects.filter(username="must-not-be-imported").exists()
        )
        enqueue_sms.assert_not_called()
        self.assertIn("Import completed: 4 rows processed.", output.getvalue())

    def test_repeated_import_updates_by_primary_key_without_duplicates(self):
        with TemporaryDirectory() as directory:
            export_path = self._write_export(directory)
            call_command("import_phpmyadmin_json", export_path, stdout=StringIO())
            output = StringIO()
            call_command("import_phpmyadmin_json", export_path, stdout=output)

        self.assertEqual(Patient.objects.filter(pk=101).count(), 1)
        self.assertEqual(SMSMessageLog.objects.filter(pk=201).count(), 1)
        self.assertIn("patients_patient: 0 created, 1 updated", output.getvalue())

    def test_replace_removes_existing_patients_data(self):
        Patient.objects.create(
            first_name="قدیمی",
            last_name="کاربر",
            mobile="09999999999",
            national_code="9999999999",
        )
        with TemporaryDirectory() as directory:
            export_path = self._write_export(directory)
            call_command(
                "import_phpmyadmin_json",
                export_path,
                replace=True,
                stdout=StringIO(),
            )

        self.assertEqual(list(Patient.objects.values_list("pk", flat=True)), [101])

    def test_dry_run_validates_but_saves_nothing(self):
        with TemporaryDirectory() as directory:
            export_path = self._write_export(directory)
            output = StringIO()
            call_command(
                "import_phpmyadmin_json",
                export_path,
                dry_run=True,
                stdout=output,
            )

        self.assertFalse(Patient.objects.filter(pk=101).exists())
        self.assertIn("Dry run completed; no changes were saved.", output.getvalue())

    def test_invalid_nested_json_is_rejected_before_database_changes(self):
        with TemporaryDirectory() as directory:
            export_path = self._write_export(directory, metadata="not-json")
            with self.assertRaisesMessage(CommandError, "field metadata"):
                call_command("import_phpmyadmin_json", export_path, stdout=StringIO())

        self.assertFalse(Patient.objects.filter(pk=101).exists())
