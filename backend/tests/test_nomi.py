"""Names written in the forms open to everyone."""

import pytest
from django.core.exceptions import ValidationError

from apps.core.nomi import controlla_nomi


@pytest.mark.parametrize(
    "nome",
    ["Maria Pia", "D'Angelo", "De’ Rossi", "Müller-Łukasz", "Anna M.", "M. Teresa", ""],
)
def test_i_nomi_veri_passano(nome):
    controlla_nomi(nome)


@pytest.mark.parametrize(
    "nome",
    ["https://esempio.it", "Vieni su esempio.it", "www.esempio", "a@b", "esempio/pagina", "S.Anna"],
)
def test_gli_indirizzi_no(nome):
    with pytest.raises(ValidationError):
        controlla_nomi("Anna", nome)
