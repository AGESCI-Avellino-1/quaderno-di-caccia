from django.apps import AppConfig


class QuoteConfig(AppConfig):
    name = "apps.quote"
    verbose_name = "Quote e pagamenti"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from apps.core.storico import campi_riservati

        from . import crediti, models

        crediti.collega_segnali()

        auditlog.register(models.TipoQuota)
        auditlog.register(models.Quota)
        # Why a family pays less, and the notes on a payment: that they changed, not the words.
        auditlog.register(
            models.Agevolazione, **campi_riservati(models.Agevolazione, solo=("nota",))
        )
        auditlog.register(models.LegameConiugale)
        auditlog.register(models.Pagamento, **campi_riservati(models.Pagamento, solo=("note",)))
        auditlog.register(models.RipartizionePagamento)
        auditlog.register(models.Restituzione)
        auditlog.register(models.Credito)
        auditlog.register(models.UsoCredito)
        auditlog.register(models.RimborsoCredito)
        auditlog.register(models.SegnalazionePagamento)
        # Never the secret, not even encrypted (DEC-533).
        auditlog.register(models.CollegamentoPayPal, exclude_fields=["segreto"])
        auditlog.register(models.OrdinePayPal)
        auditlog.register(models.RimborsoPayPal)
