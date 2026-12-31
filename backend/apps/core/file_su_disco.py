"""A file on disk lasts as long as a row refers to it: deleting the row (also by cascade) or
replacing its file removes the old one, once the transaction has committed.

Connected to every model with a FileField or ImageField (`CoreConfig.ready`); a name still
held by any such field of any row is never removed. `orfani` finds what was left behind."""

import logging
from collections.abc import Iterator
from datetime import timedelta

from django.apps import apps
from django.core.files.storage import default_storage
from django.db import models, transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.utils import timezone

log = logging.getLogger(__name__)

# A file just written may belong to a row not committed yet: not an orphan before this.
ETA_MINIMA = timedelta(days=1)
_PRIMA = "_file_prima_del_salvataggio"


def campi_file() -> dict[type[models.Model], list[str]]:
    trovati = {}
    for modello in apps.get_models():
        campi = [f.attname for f in modello._meta.local_fields if isinstance(f, models.FileField)]
        if campi:
            trovati[modello] = campi
    return trovati


def nomi_in_uso() -> set[str]:
    nomi = set()
    for modello, campi in campi_file().items():
        for riga in modello._base_manager.values_list(*campi).iterator():
            nomi.update(n for n in riga if n)
    return nomi


def _in_uso(nome: str) -> bool:
    return any(
        modello._base_manager.filter(**{campo: nome}).exists()
        for modello, campi in campi_file().items()
        for campo in campi
    )


def _togli_dopo(storage, nome: str, using: str) -> None:
    def togli() -> None:
        if _in_uso(nome):
            return
        try:
            storage.delete(nome)
        except OSError:
            # No name in the log: it may be the one a person gave to the file.
            log.warning("Un file non più usato non è stato cancellato dal disco.")

    transaction.on_commit(togli, using=using)


def _riga_cancellata(sender, instance, using, **kwargs) -> None:
    for campo in campi_file()[sender]:
        file = getattr(instance, campo)
        if file.name:
            _togli_dopo(file.storage, file.name, using)


def _prima_di_salvare(sender, instance, raw, using, update_fields, **kwargs) -> None:
    instance.__dict__.pop(_PRIMA, None)
    if raw or instance._state.adding or instance.pk is None:
        return
    campi = [c for c in campi_file()[sender] if update_fields is None or c in update_fields]
    if not campi:
        return
    riga = sender._base_manager.using(using).filter(pk=instance.pk).values(*campi).first()
    if riga:
        instance.__dict__[_PRIMA] = riga


def _dopo_il_salvataggio(sender, instance, using, **kwargs) -> None:
    for campo, nome in instance.__dict__.pop(_PRIMA, {}).items():
        file = getattr(instance, campo)
        if nome and nome != file.name:
            _togli_dopo(file.storage, nome, using)


def collega() -> None:
    for modello in campi_file():
        uid = f"file_su_disco.{modello._meta.label}"
        post_delete.connect(_riga_cancellata, sender=modello, dispatch_uid=uid)
        pre_save.connect(_prima_di_salvare, sender=modello, dispatch_uid=uid)
        post_save.connect(_dopo_il_salvataggio, sender=modello, dispatch_uid=uid)


def _tutti_i_file(cartella: str = "") -> Iterator[str]:
    cartelle, file = default_storage.listdir(cartella)
    prefisso = f"{cartella}/" if cartella else ""
    for nome in file:
        yield prefisso + nome
    for sotto in cartelle:
        yield from _tutti_i_file(prefisso + sotto)


def orfani() -> list[str]:
    """Files on disk that no row refers to, older than `ETA_MINIMA`."""
    if not default_storage.exists(""):
        return []
    # Listed before the rows are read: a file saved in between is not mistaken for an orphan.
    su_disco = list(_tutti_i_file())
    in_uso = nomi_in_uso()
    limite = timezone.now() - ETA_MINIMA
    return [
        nome
        for nome in su_disco
        if nome not in in_uso and default_storage.get_modified_time(nome) <= limite
    ]
