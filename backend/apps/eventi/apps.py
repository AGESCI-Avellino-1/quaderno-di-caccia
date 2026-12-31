from django.apps import AppConfig


class EventiConfig(AppConfig):
    name = "apps.eventi"
    verbose_name = "Eventi e presenze"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from apps.core.storico import campi_riservati

        from . import models

        auditlog.register(models.Evento, exclude_fields=["ordine_del_giorno"])
        auditlog.register(models.RiunioneRicorrente)
        auditlog.register(models.Localita)
        auditlog.register(models.Sestiglia)
        auditlog.register(models.MembroSestiglia)
        auditlog.register(models.TurniUnita)
        auditlog.register(models.TurnoCambiato)
        auditlog.register(models.TurnoGruppo)
        auditlog.register(models.PeriodoCambiato)
        # The reason of an absence is free text, often about health (DEC-583).
        auditlog.register(
            models.Partecipazione, **campi_riservati(models.Partecipazione, solo=("motivo",))
        )
        auditlog.register(models.Presenza)
        auditlog.register(models.ConfermaCapo)
        auditlog.register(models.DelegaSquadriglia)
        auditlog.register(models.MembroAltaSquadriglia)
        auditlog.register(models.AltaSquadriglia)

        # The invitees of what is to come follow who is in the units (DEC-414).
        from . import allineamento

        allineamento.collega()
