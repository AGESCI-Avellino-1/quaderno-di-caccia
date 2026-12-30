"""Values of special categories out of the audit log, for the entries already there
(DEC-583): who, when and which field stay; what it said goes. The models and fields are
written here as they were on the day, apart from the code that masks the new ones."""

from django.db import migrations

RISERVATO = "(valore riservato)"

# (app, model): the fields left readable; every other one is emptied.
IN_CHIARO = {
    ("sanitaria", "informazionisanitarie"): {
        "id",
        "persona",
        "creato_il",
        "aggiornato_il",
        "aggiornate_da",
        "inserite_da",
        "dati_modificati_il",
        "firmata_il",
        "prescrizione_consegnata_il",
        "firma_registrata_da",
    },
    ("sanitaria", "allergia"): {"id", "informazioni"},
    ("sanitaria", "farmaco"): {"id", "informazioni"},
    ("sanitaria", "reperibilitaevento"): {
        "id",
        "persona",
        "evento",
        "registrata_da",
        "creato_il",
        "aggiornato_il",
    },
    ("note", "regolerapporto"): {
        "id",
        "persona",
        "registrate_da",
        "creato_il",
        "aggiornato_il",
    },
}
# (app, model): only these fields are emptied.
SOLO = {
    ("eventi", "partecipazione"): {"motivo"},
    ("progressione", "obiettivo"): {"testo"},
    ("progressione", "passaggiopersona"): {"sintesi"},
    ("buonacaccia", "iscrizionebuonacaccia"): {"risposte", "presentazione"},
}
# Their description was the value itself.
DESCRIZIONE = {
    ("sanitaria", "allergia"): "Allergia o intolleranza",
    ("sanitaria", "farmaco"): "Farmaco",
}
LOTTO = 500


def togli_i_valori(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    LogEntry = apps.get_model("auditlog", "LogEntry")
    for chiave in [*IN_CHIARO, *SOLO]:
        tipo = ContentType.objects.filter(app_label=chiave[0], model=chiave[1]).first()
        if tipo is None:
            continue

        def riservato(campo, chiave=chiave):
            if chiave in SOLO:
                return campo in SOLO[chiave]
            return campo not in IN_CHIARO[chiave]

        lotto = []
        for voce in LogEntry.objects.filter(content_type=tipo).iterator(chunk_size=LOTTO):
            if isinstance(voce.changes, dict):
                voce.changes = {
                    campo: [RISERVATO, RISERVATO] if riservato(campo) else valore
                    for campo, valore in voce.changes.items()
                }
            elif voce.changes is not None:
                voce.changes = {}  # not in the shape known: nothing to tell apart in it
            voce.changes_text = ""
            voce.serialized_data = None
            voce.object_repr = DESCRIZIONE.get(chiave, voce.object_repr)
            lotto.append(voce)
            if len(lotto) == LOTTO:
                _salva(LogEntry, lotto)
                lotto = []
        _salva(LogEntry, lotto)


def _salva(LogEntry, lotto):
    if lotto:
        LogEntry.objects.bulk_update(
            lotto, ["changes", "changes_text", "serialized_data", "object_repr"]
        )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0002_risposta_senza_corpo"),
        ("auditlog", "0017_add_actor_email"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(togli_i_valori, migrations.RunPython.noop)]
