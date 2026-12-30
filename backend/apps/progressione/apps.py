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
            models.Tappa,
            models.Promessa,
            models.ConsegnaDistintivo,
            models.Barretta,
            models.Impegno,
            models.PercorsoCompetenza,
            models.Impresa,
            models.PostoAzione,
            models.Passaggio,
            models.FirmaCarta,
            models.CartaClan,
            models.Conclusione,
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
        # What was faced in confidence stays out of the audit log, which the technical
        # administrator reads (DEC-180).
        auditlog.register(models.PuntoStrada, exclude_fields=["riservato", "voce"])
