"""The events whose people to register were all not admitted before the archive existed
(DEC-567), by the same rule as `archivio.aggiorna`."""

from django.db import migrations
from django.utils import timezone

ATTIVE = {"AMMESSO", "IN_ATTESA"}


def archivia(apps, schema_editor):
    EventoBuonaCaccia = apps.get_model("buonacaccia", "EventoBuonaCaccia")
    DaIscrivere = apps.get_model("buonacaccia", "DaIscrivere")
    Iscrizione = apps.get_model("buonacaccia", "IscrizioneBuonaCaccia")
    Partecipazione = apps.get_model("eventi", "Partecipazione")
    for dettagli in EventoBuonaCaccia.objects.filter(
        archiviato_il=None, evento__annullato_il=None
    ):
        evento = dettagli.evento_id
        if Partecipazione.objects.filter(evento_id=evento, stato="INVITATO").exists():
            continue
        esiti = dict(
            DaIscrivere.objects.filter(evento_id=evento).values_list("persona_id", "esito")
        )
        for persona, stato in Iscrizione.objects.filter(
            partecipazione__evento_id=evento
        ).values_list("partecipazione__persona_id", "stato"):
            if esiti.get(persona, "AMMESSO") in ATTIVE:
                esiti[persona] = stato
        if set(esiti.values()) == {"NON_AMMESSO"}:
            dettagli.archiviato_il = timezone.now()
            dettagli.save(update_fields=["archiviato_il"])


class Migration(migrations.Migration):
    dependencies = [("buonacaccia", "0011_archivio_e_nota")]
    operations = [migrations.RunPython(archivia, migrations.RunPython.noop)]
