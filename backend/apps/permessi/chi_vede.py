from pathlib import Path

FILE_MATRICE = Path(__file__).with_name("matrice.json")
PROFILI = dict.fromkeys("capogruppo ae_gruppo capo_unita staff staff_altra_unita capo_senza_servizio tesoriere_gruppo delegato_censimenti amministratore_capo capo_in_attesa ex_capo amministratore tesoriere_rs rs_maggiorenne csq vcsq ragazzo genitore genitore_di_maggiorenne ex_socio estraneo".split(), "")
