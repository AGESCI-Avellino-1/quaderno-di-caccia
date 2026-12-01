"""The notes' text taken out of the audit log, for the entries already there (DEC-456): who
wrote, changed or removed a note and when stay; what it said goes."""

import json

from django.db import migrations


def togli_i_testi(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    LogEntry = apps.get_model("auditlog", "LogEntry")
    tipo = ContentType.objects.filter(app_label="note", model="nota").first()
    if tipo is None:
        return
    for voce in LogEntry.objects.filter(content_type=tipo).iterator():
        cambiato = False
        changes = voce.changes
        if isinstance(changes, str):
            try:
                changes = json.loads(changes)
            except ValueError:
                changes = None
        if isinstance(changes, dict) and "testo" in changes:
            changes.pop("testo")
            voce.changes = changes
            cambiato = True
        if voce.changes_text:
            voce.changes_text = ""
            cambiato = True
        dati = voce.serialized_data
        if isinstance(dati, dict) and isinstance(dati.get("fields"), dict):
            if dati["fields"].pop("testo", None) is not None:
                voce.serialized_data = dati
                cambiato = True
        if cambiato:
            voce.save(update_fields=["changes", "changes_text", "serialized_data"])


class Migration(migrations.Migration):
    dependencies = [
        ("note", "0002_provenienza"),
        ("auditlog", "0017_add_actor_email"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(togli_i_testi, migrations.RunPython.noop)]
