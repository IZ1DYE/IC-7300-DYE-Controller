# Rapporti CW e mappamondo RBN

[English](RBN.en.md) · [README](../README.md) · [Aggiornamenti](AGGIORNAMENTI.md)

La V1.2.0 porta i rapporti della [Reverse Beacon Network](https://www.reversebeacon.net/) sul web e sul touch Spotpear da 10 pollici. Gli spot arrivano via Internet. Puoi consultarli in ricezione, senza attivare il trasmettitore.

## V1.2.2 · Più spot per pagina

Sul web le righe compatte si adattano alla larghezza della finestra. Sul touch Spotpear da 10 pollici la vista divisa passa da 5 a 7 spot. **Full** passa da 7 a 10, anche con il mappamondo aperto. Le frecce in basso cambiano pagina. Scambia RBN e spettro con **⇄** per leggere TX e RX nella vista larga.

![Dieci rapporti simulati sulla V1.2.2](screenshots/rbn-full-122-it.png)

*Esempio con dati simulati. Tocca il nominativo per i dettagli e la frequenza evidenziata per la sintonia.*

## Trova chi ha ricevuto una stazione

Imposta un nominativo radioamatoriale valido per il collegamento al servizio RBN.

1. In CW apri **RBN**. Sul touch premi **Full** per accedere alla vista estesa. **X** riporta alla precedente disposizione del pannello.
2. In **Spot** ogni riga mostra l’ultimo rapporto per nominativo negli ultimi 20 minuti. **RX / Paesi** conta i ricevitori distinti e i Paesi di ricezione identificati nei risultati filtrati.
3. Sul web premi **Dettagli**. Sul touch tocca il nominativo. Il dettaglio include i rapporti ripetuti e i cambi di frequenza.
4. Filtra per banda, velocità CW, area di trasmissione, Paese del ricevitore, SNR minimo, eQSL o Marconi Club. Puoi ordinare per UTC, MHz, WPM, SNR o numero di ricevitori.

**Sintonia.** Il pulsante della frequenza di uno spot in diretta può spostare il VFO. Consulta i dettagli dal nominativo o da **Dettagli** per lasciare la sintonia invariata. Anche la rotazione e lo zoom agiscono solo sulla mappa.

## Chi mi riceve?

Configura il nominativo di stazione e il locator. Dopo ogni avvio del controller apri RBN con la connessione Internet attiva. **Chi mi riceve?** mostra i rapporti che il Raspberry ha raccolto per il tuo nominativo nelle ultime 24 ore, fino a 2.048 registrazioni. Premendo di nuovo il pulsante ritrovi i filtri precedenti.

Lo storico personale si conserva sul Raspberry in `~/.local/state/dye-rbn/mine.json`. Il controller rilegge i dati validi dopo un riavvio. Se la lista è vuota, controlla il nominativo, la connessione a RBN e i filtri. I periodi in cui il flusso era inattivo possono lasciare lacune.

![Esempio sul touch con cinque ricevitori e zoom 4×](screenshots/rbn-touch-4x-it.png)

*Esempio simulato sulla schermata Spotpear della V1.2.0. DEMO e RX1-RX5 sono etichette di prova.*

## Come leggere un rapporto

Nell’esempio **RX5** ha segnalato DEMO alle 09:06 UTC a 7,020 MHz con **14 dB** di SNR. La stima relativa è +2,3 punti S sopra il rumore di quel ricevitore. Il controller divide l’SNR per 6 e arrotonda a un decimale. A 10 dB mostra +1,7 S. Per ricavare una lettura S assoluta o i dBµV servirebbero il livello del rumore e la calibrazione del ricevitore. Se l’SNR manca, il pannello mostra un trattino.

## Esplora il mappamondo

Seleziona **Mappamondo**. Il triangolo indica chi trasmette e i punti indicano i ricevitori. Le tratte sono arancioni sotto 10 dB, azzurre da 10 a meno di 20 dB e verdi da 20 dB in su. Il grigio indica SNR assente.

| Azione | Web | Touch Spotpear da 10 pollici |
| --- | --- | --- |
| Ruotare | Trascina con il mouse o usa le frecce | Trascina con il dito o usa le frecce |
| Cambiare scala | Rotellina sopra il globo oppure **+** e **−** | Tocca **+** e **−** |
| Ripristinare la vista | **Centra** o tasto **Home** con il globo selezionato | **Centra** |

I livelli sono 1×, 1,5×, 2×, 3×, 4×, 6× e 8×. Gli aggiornamenti degli spot conservano orientamento e zoom. **Centra** torna a 1×. Nel browser puoi anche selezionare il globo con Tab e usare le frecce e i tasti **+** e **−**.

![Dettaglio della vista web a 4× con dati simulati](screenshots/rbn-web-4x-it.png)

La mappa disegna fino a 240 tratte distinte tra le posizioni disponibili. Per la tua stazione usa il centro del locator se è valido. Le altre posizioni sono indicative e dipendono dall’entità DXCC. Più ricevitori possono trovarsi sullo stesso punto. Usa la lista per il conteggio completo.
