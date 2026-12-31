from django.apps import AppConfig


class ProgressioneConfig(AppConfig):
    name = "apps.progressione"
    verbose_name = "Progressione Personale"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from apps.core.storico import campi_riservati

        from . import models

        for modello in (
            models.PeriodoBranca,
            models.Promessa,
            models.ConsegnaDistintivo,
            models.Barretta,
            models.PercorsoCompetenza,
            models.Impresa,
            models.PostoAzione,
            models.Passaggio,
            models.FirmaCarta,
            models.CartaClan,
            models.Stagione,
            models.AllegatoPP,
            models.DistintivoPP,
        ):
            auditlog.register(modello)
        # The words of a goal, which may be private, and the summary written for the new capi
        # (DEC-588): that they changed, not what they say.
        auditlog.register(models.Obiettivo, **campi_riservati(models.Obiettivo, solo=("testo",)))
        auditlog.register(
            models.PassaggioPersona, **campi_riservati(models.PassaggioPersona, solo=("sintesi",))
        )
        # Free words about how someone is doing: the same.
        for modello, campo in (
            (models.Tappa, "motivazione"),
            (models.Conclusione, "nota"),
            (models.Impegno, "testo"),
        ):
            auditlog.register(modello, **campi_riservati(modello, solo=(campo,)))
        # What was faced in confidence stays out of the audit log, which the technical
        # administrator reads (DEC-180).
        auditlog.register(
            models.PuntoStrada,
            exclude_fields=["riservato", "voce"],
            **campi_riservati(models.PuntoStrada, solo=("sintesi",)),
        )
