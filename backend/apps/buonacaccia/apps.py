from django.apps import AppConfig


class BuonaCacciaConfig(AppConfig):
    name = "apps.buonacaccia"
    verbose_name = "Eventi su BuonaCaccia"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from apps.core.storico import campi_riservati

        from . import models

        auditlog.register(
            models.EventoBuonaCaccia,
            m2m_fields={"soci", "destinatari_promemoria"},
            exclude_fields=["promemoria"],
        )
        auditlog.register(models.TipologiaBuonaCaccia)
        auditlog.register(models.ModelloScheda)
        auditlog.register(models.VersioneScheda)
        # The management link deletes a registration on BuonaCaccia (DEC-159): it stays
        # out of the audit log, which the technical administrator reads.
        auditlog.register(
            models.IscrizioneBuonaCaccia,
            exclude_fields=["link_gestione", "promemoria"],
            # The event form asks about health too (DEC-583).
            **campi_riservati(models.IscrizioneBuonaCaccia, solo=("risposte", "presentazione")),
        )
        auditlog.register(models.QuotaFormazione)
        # The note is free text on what went wrong for a person (DEC-568).
        auditlog.register(models.DaIscrivere, exclude_fields=["nota"])
