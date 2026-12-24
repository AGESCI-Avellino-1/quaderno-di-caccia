"""The notices already there: published when they were created, their plain text as HTML
(DEC-545)."""

import re
from html import escape

from django.db import migrations
from django.db.models import F


def in_html(testo: str) -> str:
    paragrafi = [p for p in re.split(r"\n\s*\n", testo.replace("\r\n", "\n").strip()) if p]
    return "".join(f"<p>{escape(p).replace(chr(10), '<br>')}</p>" for p in paragrafi)


def avanti(apps, schema_editor) -> None:
    Avviso = apps.get_model("bacheca", "Avviso")
    Avviso.objects.update(pubblicato_il=F("creato_il"))
    for pk, testo in list(Avviso.objects.values_list("pk", "testo")):
        Avviso.objects.filter(pk=pk).update(testo=in_html(testo))


def indietro(apps, schema_editor) -> None:
    from apps.impostazioni.html import in_testo

    Avviso = apps.get_model("bacheca", "Avviso")
    for pk, testo in list(Avviso.objects.values_list("pk", "testo")):
        Avviso.objects.filter(pk=pk).update(testo=in_testo(testo).strip())


class Migration(migrations.Migration):

    dependencies = [
        ("bacheca", "0003_bozze_immagini_video"),
    ]

    operations = [migrations.RunPython(avanti, indietro)]
