from django.apps import AppConfig


class ScoutShopConfig(AppConfig):
    """Uniforms and lost badges ordered from the ScoutShop Campania (DEC-483…DEC-489, DEC-497…DEC-500), a
    feature the group may switch off (DEC-421)."""

    name = "apps.scoutshop"
    verbose_name = "Ordini ScoutShop"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from . import models

        auditlog.register(models.ArticoloShop)
        auditlog.register(models.RichiestaShop)
        auditlog.register(models.OrdineShop)
        auditlog.register(models.KitShop)
        auditlog.register(models.RigaKitShop)
        auditlog.register(models.ChiusuraShop)
        auditlog.register(models.VoceShop, m2m_fields={"articoli"})
        auditlog.register(models.MovimentoScorta)
        auditlog.register(models.SogliaScorta)
        auditlog.register(models.CategoriaSitoShop)
