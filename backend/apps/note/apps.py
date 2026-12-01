from django.apps import AppConfig


class NoteConfig(AppConfig):
    name = "apps.note"
    verbose_name = "Note e regole sul rapporto con il minore"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from . import models

        # The text stays out of the audit log (DEC-456): a note must never hold a confidence, and
        # if one slipped in, it must not survive the note in the history. Who and when stay.
        auditlog.register(models.Nota, exclude_fields=["testo"])
        auditlog.register(models.RegoleRapporto)
