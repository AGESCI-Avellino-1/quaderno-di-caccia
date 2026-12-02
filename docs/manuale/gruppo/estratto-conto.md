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

## PayPal

PayPal trattiene una tariffa sui pagamenti ricevuti: la riga mostra quanto ha pagato la
famiglia e quanto ha tenuto PayPal. Confermando, la tariffa diventa un'uscita «Trattenuta
PayPal». Se la famiglia ha pagato più delle quote (la quota aggiuntiva per i costi di
PayPal), la differenza entra come «Quota PayPal».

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

## Le carte delle unità

Se le unità hanno una carta del conto, in **Carte delle unità** i capigruppo scrivono le
ultime quattro cifre di ognuna: l'app riconosce così l'unità di un prelievo o di un
pagamento.
