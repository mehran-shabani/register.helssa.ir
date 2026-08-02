import json
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.management.color import no_style
from django.db import DEFAULT_DB_ALIAS, DatabaseError, connections, models, transaction
from django.utils import timezone

from patients.models import (
    APKUploadJob,
    Patient,
    SiteSettings,
    SMSMessageLog,
    VisitEvent,
)


# Parent models must be imported before models that reference them.
IMPORT_MODELS = (
    ("patients_patient", Patient),
    ("patients_sitesettings", SiteSettings),
    ("patients_smsmessagelog", SMSMessageLog),
    ("patients_visitevent", VisitEvent),
    ("patients_apkuploadjob", APKUploadJob),
)

# Child rows must be removed before their parents when --replace is used.
DELETE_MODELS = (
    SMSMessageLog,
    VisitEvent,
    APKUploadJob,
    Patient,
    SiteSettings,
)


class Command(BaseCommand):
    help = (
        "Import patients app data from a JSON export created by phpMyAdmin. "
        "Authentication, session, migration, and other Django tables are ignored."
    )

    def add_arguments(self, parser):
        parser.add_argument("json_file", type=Path, help="Path to the phpMyAdmin JSON file")
        parser.add_argument(
            "--replace",
            action="store_true",
            help="Delete all existing patients app data before importing the file",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate the complete import and then roll back all database changes",
        )
        parser.add_argument(
            "--source-timezone",
            default="UTC",
            help="Timezone of naive timestamps in the export (default: UTC)",
        )
        parser.add_argument(
            "--database",
            default=DEFAULT_DB_ALIAS,
            choices=connections,
            help="Database alias to import into (default: default)",
        )

    def handle(self, *args, **options):
        json_file = options["json_file"].expanduser()
        if not json_file.is_file():
            raise CommandError(f"JSON file does not exist: {json_file}")

        try:
            source_timezone = ZoneInfo(options["source_timezone"])
        except ZoneInfoNotFoundError as exc:
            raise CommandError(
                f"Unknown source timezone: {options['source_timezone']}"
            ) from exc

        tables = self._read_tables(json_file)
        supported_names = {table_name for table_name, _model in IMPORT_MODELS}
        unsupported_names = sorted(
            table_name
            for table_name in tables
            if table_name.startswith("patients_") and table_name not in supported_names
        )
        if unsupported_names:
            raise CommandError(
                "Unsupported patients tables in the export: "
                + ", ".join(unsupported_names)
            )

        selected_tables = [
            (table_name, model, tables[table_name])
            for table_name, model in IMPORT_MODELS
            if table_name in tables
        ]
        if not selected_tables:
            raise CommandError("The file does not contain any supported patients tables.")

        converted_tables = []
        for table_name, model, rows in selected_tables:
            converted_tables.append(
                (
                    table_name,
                    model,
                    self._convert_rows(table_name, model, rows, source_timezone),
                )
            )

        database = options["database"]
        db_connection = connections[database]
        results = []
        try:
            with transaction.atomic(using=database):
                if options["replace"]:
                    self._delete_existing_data(database)

                for table_name, model, rows in converted_tables:
                    created, updated = self._upsert_rows(database, model, rows)
                    results.append((table_name, created, updated))

                self._reset_sequences(db_connection, [item[1] for item in selected_tables])
                db_connection.check_constraints()

                if options["dry_run"]:
                    transaction.set_rollback(True, using=database)
        except DatabaseError as exc:
            raise CommandError(
                "Import failed because the exported rows conflict with the destination "
                "database. No changes were saved. Use --replace only if replacing all "
                "existing patients data is intended."
            ) from exc

        for table_name, created, updated in results:
            self.stdout.write(
                f"{table_name}: {created} created, {updated} updated"
            )

        if options["dry_run"]:
            self.stdout.write(self.style.WARNING("Dry run completed; no changes were saved."))
        else:
            total = sum(created + updated for _table, created, updated in results)
            self.stdout.write(self.style.SUCCESS(f"Import completed: {total} rows processed."))

    def _read_tables(self, json_file):
        try:
            with json_file.open("r", encoding="utf-8-sig") as source:
                payload = json.load(source)
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise CommandError("The selected file is not readable valid JSON.") from exc

        if not isinstance(payload, list):
            raise CommandError("Expected a phpMyAdmin JSON export containing a list.")

        tables = {}
        for item in payload:
            if not isinstance(item, dict) or item.get("type") != "table":
                continue
            table_name = item.get("name")
            rows = item.get("data", [])
            if not isinstance(table_name, str) or not isinstance(rows, list):
                raise CommandError("A table entry in the JSON file is malformed.")
            if table_name in tables:
                raise CommandError(f"Duplicate table in JSON file: {table_name}")
            tables[table_name] = rows
        return tables

    def _convert_rows(self, table_name, model, rows, source_timezone):
        field_map = {}
        for field in model._meta.concrete_fields:
            field_map[field.name] = (field, field.attname)
            field_map[field.attname] = (field, field.attname)

        primary_key_name = model._meta.pk.attname
        converted_rows = []
        seen_primary_keys = set()
        for row_number, row in enumerate(rows, start=1):
            if not isinstance(row, dict):
                raise CommandError(f"{table_name} row {row_number} is not an object.")

            unknown_fields = sorted(set(row) - set(field_map))
            if unknown_fields:
                raise CommandError(
                    f"{table_name} row {row_number} contains unsupported fields: "
                    + ", ".join(unknown_fields)
                )

            converted = {}
            try:
                for source_name, value in row.items():
                    field, target_name = field_map[source_name]
                    converted[target_name] = self._convert_value(
                        field, value, source_timezone
                    )
            except (TypeError, ValueError, ValidationError, json.JSONDecodeError) as exc:
                raise CommandError(
                    f"{table_name} row {row_number} has an invalid value in "
                    f"field {source_name}."
                ) from exc

            primary_key = converted.get(primary_key_name)
            if primary_key is None:
                raise CommandError(
                    f"{table_name} row {row_number} does not contain a primary key."
                )
            if primary_key in seen_primary_keys:
                raise CommandError(
                    f"{table_name} contains duplicate primary key {primary_key}."
                )
            seen_primary_keys.add(primary_key)
            converted_rows.append(converted)
        return converted_rows

    @staticmethod
    def _convert_value(field, value, source_timezone):
        if value is None:
            return None

        if isinstance(field, models.JSONField):
            return json.loads(value) if isinstance(value, str) else value

        if isinstance(field, models.BooleanField):
            if isinstance(value, bool):
                return value
            if value in (0, 1):
                return bool(value)
            if isinstance(value, str):
                normalized = value.strip().lower()
                if normalized in {"1", "true"}:
                    return True
                if normalized in {"0", "false"}:
                    return False
            raise ValueError("Invalid boolean")

        converted = field.to_python(value)
        if isinstance(field, models.DateTimeField) and timezone.is_naive(converted):
            converted = timezone.make_aware(converted, source_timezone)
        return converted

    @staticmethod
    def _delete_existing_data(database):
        for model in DELETE_MODELS:
            model._base_manager.using(database).all().delete()

    @staticmethod
    def _upsert_rows(database, model, rows):
        if not rows:
            return 0, 0

        primary_key_name = model._meta.pk.attname
        primary_keys = [row[primary_key_name] for row in rows]
        existing_primary_keys = set(
            model._base_manager.using(database)
            .filter(pk__in=primary_keys)
            .values_list("pk", flat=True)
        )

        new_objects = []
        existing_objects = []
        auto_values = {}
        auto_fields = [
            field
            for field in model._meta.concrete_fields
            if getattr(field, "auto_now", False) or getattr(field, "auto_now_add", False)
        ]

        for row in rows:
            obj = model(**row)
            if row[primary_key_name] in existing_primary_keys:
                existing_objects.append(obj)
            else:
                new_objects.append(obj)
                auto_values[row[primary_key_name]] = {
                    field.attname: row.get(field.attname) for field in auto_fields
                }

        manager = model._base_manager.using(database)
        if new_objects:
            manager.bulk_create(new_objects, batch_size=500)
            if auto_fields:
                for obj in new_objects:
                    for field_name, value in auto_values[obj.pk].items():
                        setattr(obj, field_name, value)
                manager.bulk_update(
                    new_objects,
                    [field.name for field in auto_fields],
                    batch_size=500,
                )

        update_fields = [
            field.name
            for field in model._meta.concrete_fields
            if not field.primary_key
        ]
        if existing_objects and update_fields:
            manager.bulk_update(existing_objects, update_fields, batch_size=500)

        return len(new_objects), len(existing_objects)

    @staticmethod
    def _reset_sequences(db_connection, imported_models):
        statements = db_connection.ops.sequence_reset_sql(no_style(), imported_models)
        if not statements:
            return
        with db_connection.cursor() as cursor:
            for statement in statements:
                cursor.execute(statement)
