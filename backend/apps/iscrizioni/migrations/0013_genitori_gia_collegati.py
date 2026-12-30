"""Apart from 0012: PostgreSQL does not alter a table with rows just written."""

from django.db import migrations


def persone_gia_collegate(apps, schema_editor):
    """The parents of the registrations accepted so far, as the app found them until now:
    by codice fiscale, only if they are linked to the member."""
    Richiesta = apps.get_model("iscrizioni", "RichiestaIscrizione")
    Tutela = apps.get_model("anagrafica", "RelazioneTutela")
    for r in Richiesta.objects.filter(persona__isnull=False).exclude(genitore_codice_fiscale=""):
        tutori = list(Tutela.objects.filter(minore_id=r.persona_id).select_related("tutore"))
        chi_iscrive = next(
            (t.tutore for t in tutori if t.tutore.codice_fiscale == r.genitore_codice_fiscale), None
        )
        if chi_iscrive is None:
            continue
        altri = sorted(t.tutore_id for t in tutori if t.tutore_id != chi_iscrive.pk)
        r.persona_genitore = chi_iscrive
        r.gia_genitore = r.utente_id is None or chi_iscrive.utente_id != r.utente_id
        r.persona_altro_id = altri[0] if altri else None
        r.save(update_fields=["persona_genitore", "gia_genitore", "persona_altro"])


class Migration(migrations.Migration):

    dependencies = [("iscrizioni", "0012_persone_della_richiesta")]

    operations = [migrations.RunPython(persone_gia_collegate, migrations.RunPython.noop)]
