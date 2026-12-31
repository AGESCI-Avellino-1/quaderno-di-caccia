"""Free texts about a person out of the audit log, for the entries already there: who, when and
that the field changed stay; what it said goes. Only the entries that hold one of these fields
are read and written, found through the index on the kind of record."""

from django.db import migrations
from django.db.models import Q

RISERVATO = "(valore riservato)"

# (app, model): the field emptied.
CAMPI = {
    ("quote", "agevolazione"): "nota",
    ("quote", "pagamento"): "note",
    ("diritti", "richiestadiritti"): "note",
    ("iscrizioni", "richiestaiscrizione"): "motivo_rifiuto",
    ("anagrafica", "eccezioneunita"): "motivo",
    ("progressione", "tappa"): "motivazione",
    ("progressione", "conclusione"): "nota",
    ("progressione", "impegno"): "testo",
    ("progressione", "puntostrada"): "sintesi",
}
LOTTO = 1000


def togli_i_testi(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    LogEntry = apps.get_model("auditlog", "LogEntry")
    for (app, modello), campo in CAMPI.items():
        tipo = ContentType.objects.filter(app_label=app, model=modello).first()
        if tipo is None:
            continue
        voci = (
            LogEntry.objects.filter(content_type=tipo)
            .filter(
                Q(changes__has_key=campo)
                | Q(changes_text__gt="")
                | Q(serialized_data__fields__has_key=campo)
            )
            .only("changes", "changes_text", "serialized_data")
            .order_by("pk")
        )
        lotto = []
        for voce in voci.iterator(chunk_size=LOTTO):
            if isinstance(voce.changes, dict) and campo in voce.changes:
                voce.changes[campo] = [RISERVATO, RISERVATO]
            voce.changes_text = ""  # the same changes in words, of the old versions
            dati = voce.serialized_data
            if isinstance(dati, dict) and campo in (dati.get("fields") or {}):
                dati["fields"][campo] = RISERVATO
            lotto.append(voce)
            if len(lotto) == LOTTO:
                _salva(LogEntry, lotto)
                lotto = []
        _salva(LogEntry, lotto)


def _salva(LogEntry, lotto):
    if lotto:
        LogEntry.objects.bulk_update(lotto, ["changes", "changes_text", "serialized_data"])


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0004_richiesta_in_corso"),
        ("auditlog", "0017_add_actor_email"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(togli_i_testi, migrations.RunPython.noop)]
