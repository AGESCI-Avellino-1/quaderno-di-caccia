# Estratto conto

Invece di registrare a mano ogni bonifico, puoi caricare l'estratto conto della banca o di
PayPal e confermare riga per riga cosa è. Lo fanno il tesoriere di gruppo e i capigruppo, con
la rete.

1. Nella Home, in **Gestione economica**, tocca **Estratto conto**.
2. Se il gruppo ha più conti, in **Conto** scegli quello giusto.
3. Carica il file con **Carica**:
   - per la banca, la **Lista movimenti** in Excel;
   - per PayPal, il file delle **attività** in CSV, dal sito di PayPal.

   Le righe già caricate non si ripetono e il file non viene conservato.

L'app controlla i saldi del file e ti dice se il saldo della banca, o di PayPal, torna con
quello della prima nota.

:::{container} schermate
![L'estratto conto sul telefono](../img/gruppo/estratto-conto-telefono.png){.telefono width="30%"}
![L'estratto conto sul computer](../img/gruppo/estratto-conto-computer.png){.computer width="65%"}
:::

Per ogni riga in **Da confermare**:

- **Già in prima nota?**: se l'avevi registrata a mano, l'app ti propone il movimento con lo
  stesso importo: tocca **Sì, è questo**.
- **Pagamento di quote**: per un bonifico in entrata l'app propone le famiglie più probabili
  (dal nome nella causale e dall'importo). Scegli la famiglia, controlla le quote e tocca
  **Registra il pagamento**: nasce il pagamento con la sua ricevuta, che parte per email
  alla famiglia.
- **Giroconto verso**: un prelievo con la carta di un'unità diventa un giroconto verso la sua
  cassa; i soldi che PayPal manda alla banca, un giroconto verso il conto bancario.
- **Versamento o trasferimento da**: contanti versati in banca, soldi spostati da PayPal o,
  sul conto PayPal, presi dalla banca non sono un'entrata ma un giroconto. Se l'avevi già
  registrato dall'altra cassa, lo trovi in **Già in prima nota?**; altrimenti scegli da quale
  cassa arrivano e tocca **Registra il giroconto**.
- **Altra entrata** o **Spesa o altra uscita**: scegli la voce del Modello D e l'unità, e
  tocca **Registra in prima nota**. Per commissioni e canoni l'app propone già gli oneri
  bancari.

## Come l'ultima volta

Quando registri una riga come **Altra entrata**, **Spesa o altra uscita** o giroconto, l'app se
lo ricorda. Alle righe dei caricamenti successivi con lo stesso testo (a parte date, importi e
numeri, per esempio il canone di ogni mese) propone la stessa scelta, con la scritta **come
l'ultima volta**. In cima, in **Come l'ultima volta**, le trovi tutte insieme: togli la spunta a
quelle da fare in un altro modo e tocca **Conferma le spuntate**. Niente si registra senza la tua
conferma.

## Le voci proposte dall'IA

Se il gruppo ha acceso l'**IA per l'estratto conto** nelle [impostazioni](impostazioni), accanto a
**Da confermare** c'è **Proponi le voci con l'IA**. Per le righe che l'app non sa dove mettere,
l'IA propone una voce del Modello D, segnata **proposta dall'IA**: controllala e registra la riga
come sempre. All'IA va il testo della banca senza i nomi delle persone del gruppo, gli IBAN, i
codici fiscali, le email e i numeri lunghi, con l'importo e se è un'entrata o un'uscita; non vanno
le righe per cui l'app ha già una proposta, come i pagamenti di quote. Il nome di chi non è in
anagrafica (un nonno che paga, un fornitore) l'app non lo riconosce: può arrivare al servizio.

## PayPal

PayPal trattiene una tariffa sui pagamenti ricevuti: la riga mostra quanto ha pagato la
famiglia e quanto ha tenuto PayPal. Confermando, la tariffa diventa un'uscita «Trattenuta
PayPal». Se la famiglia ha pagato più delle quote (la quota aggiuntiva per i costi di
PayPal), la differenza entra come «Quota PayPal».

I pagamenti fatti dalle famiglie nell'app e le restituzioni su PayPal sono già in prima nota: le
loro righe si collegano da sole.

Quando il saldo di PayPal non basta per un pagamento, per esempio un'iscrizione su
BuonaCaccia, PayPal prende il resto dalla banca: è un giroconto dalla banca a PayPal, che
l'app ti propone. Quando poi carichi l'estratto della banca, la riga di PayPal ritrova quel
giroconto in **Già in prima nota?**.

## Il POS

Se il gruppo incassa con un POS Nexi, la banca riceve più pagamenti insieme, già senza la
commissione. Per capire di quali pagamenti è fatto ogni accredito, carica sul conto bancario
anche l'**elenco delle transazioni** del POS, in CSV, dal sito di Nexi. Puoi caricarlo prima
o dopo l'estratto conto.

Sotto ogni «Accredito POS» trovi i pagamenti che lo compongono, trovati dall'app. Se ha
sbagliato, prima di confermare tocca **Cambia i pagamenti del POS**, spunta quelli giusti (la
somma dei netti deve fare l'accredito) e tocca **Salva**; senza nessuno, l'accredito si
registra senza commissione. Confermando:

- se i pagamenti con carta erano già registrati, l'app te li propone in **Già in prima
  nota?**;
- altrimenti puoi registrare da qui il pagamento delle quote.

In tutti e due i casi la commissione diventa un'uscita negli oneri bancari.

## Il file di un'altra banca

L'app conosce da sola la «Lista movimenti» di Intesa Sanpaolo. Se il conto è in un'altra
banca, indica una volta come è fatto il suo file e poi lo carichi come gli altri:

1. Sotto **Carica** tocca **È il file di un'altra banca?** e scegli un file di esempio
   scaricato dalla banca (Excel o CSV). Nelle **prime righe del file** vedi com'è.
2. Scrivi la **riga delle intestazioni** (quella con i nomi delle colonne), il **formato delle
   date** e se i decimali sono con la virgola o il punto.
3. Scegli quale colonna è la **data**, la **descrizione** e gli importi: una colonna con
   l'importo (negativo per le uscite) oppure due colonne, accrediti e addebiti. Se il file li
   ha, anche il dettaglio, la data valuta e il saldo dopo ogni riga.
4. Tocca **Anteprima**: vedi le prime righe lette, dalla più vecchia. Se va bene, tocca
   **Salva il formato**.

Se il file della banca ha il saldo dopo ogni riga, l'app controlla i saldi come per Intesa.
Se non lo ha, quando carichi puoi scrivere il **saldo iniziale** e il **saldo finale** del
periodo: l'app controlla che i movimenti tornino. Se li lasci vuoti, il controllo si salta e
il confronto con la prima nota non c'è.

Se il gruppo ha acceso l'**IA per l'estratto conto** nelle [impostazioni](impostazioni),
dopo aver scelto il file c'è anche **Proponi con l'IA**: riempie il modulo da solo e ti mostra
l'anteprima, da controllare prima di salvare. All'IA vanno solo i nomi delle colonne e due righe
in cui ogni testo è sostituito: nessun nome, causale o numero di conto.

## Le carte delle unità

Se le unità hanno una carta del conto, in **Carte delle unità** i capigruppo scrivono le
ultime quattro cifre di ognuna: l'app riconosce così l'unità di un prelievo o di un
pagamento.
