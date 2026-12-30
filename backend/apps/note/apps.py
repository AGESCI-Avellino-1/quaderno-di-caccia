from django.apps import AppConfig


class NoteConfig(AppConfig):
    name = "apps.note"
    verbose_name = "Note e regole sul rapporto con il minore"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from apps.core.storico import campi_riservati

        from . import models

        # The text stays out of the audit log (DEC-456): a note must never hold a confidence, and
        # if one slipped in, it must not survive the note in the history. Who and when stay.
        auditlog.register(models.Nota, exclude_fields=["testo"])
        # Separations, measures of a court: who and when, not the text (DEC-583).
        auditlog.register(models.RegoleRapporto, **campi_riservati(models.RegoleRapporto))
