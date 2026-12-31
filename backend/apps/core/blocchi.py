"""One request at a time on the same rows.

What is done once (cancel, refund, confirm…) is checked after locking: the second of two
requests waits here, then reads what the first one left and is told it is already done.

The order in which rows are locked, always the same or two requests could wait for each other:
the document being dealt with (a PayPal order, a line of the bank statement, a payment reported,
a credit, an expense; for the ScoutShop the items, then the requests), the fees, the payments,
the receipt counter, the movements of the cash book. Several rows of a kind go by primary key.
"""

from django.core.exceptions import ObjectDoesNotExist, ValidationError


def blocca(*oggetti) -> None:
    """Locks the rows until the end of the transaction and reads them again into the same
    objects: unsaved changes are lost. Not against who only refers to them (`no_key`)."""
    for oggetto in sorted(oggetti, key=lambda o: o.pk):
        righe = type(oggetto)._base_manager.select_for_update(no_key=True)
        try:
            oggetto.refresh_from_db(from_queryset=righe)
        except ObjectDoesNotExist as errore:
            raise ValidationError(
                "Nel frattempo è stato cancellato: ricarica la pagina."
            ) from errore
