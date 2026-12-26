from django.apps import AppConfig


class QuoteConfig(AppConfig):
    name = "apps.quote"
    verbose_name = "Quote e pagamenti"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from . import crediti, models

        crediti.collega_segnali()

        auditlog.register(models.TipoQuota)
        auditlog.register(models.Quota)
        auditlog.register(models.Agevolazione)
        auditlog.register(models.LegameConiugale)
        auditlog.register(models.Pagamento)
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
