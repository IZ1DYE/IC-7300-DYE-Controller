# IC-7300 DYE Controller · QRZ in ricezione CW

[English](CW-QRZ-XML.en.md) · [README](../README.md) · [Schermate](SCHERMATE.md#cw-rx)

## V1.3.0 · AI CW e nominativi confermati

Puoi attivare **AI CW** sia in CW singolo sia nello Skimmer. Se il decoder ha confermato il nominativo tramite più ripetizioni sulla stessa traccia, un CQ disturbato può lasciare visibile per breve tempo la scheda corretta. Il testo ricevuto resta consultabile. Prima di registrare il QSO controlla il nominativo e confrontalo con il segnale che stai ascoltando.

Le schede restano separate per canale. **AI CW** elabora il segnale sul Raspberry. La consultazione di QRZ richiede una connessione a Internet. [AFC, Skimmer e configurazione di DeepCW Narrow](DeepCW-Narrow.md)

## V1.2.2 · Mantieni il testo durante la sintonia

In CW e CW-R il controller conserva in memoria fino a 480 caratteri già decodificati per canale. Puoi regolare il VFO, cambiare tono o selezionare un picco senza perdere il testo e le schede QRZ. Anche una breve interruzione CI-V lascia visibile quanto ricevuto. Dopo un cambio di frequenza, verifica che il nominativo corrisponda ancora alla stazione che stai ascoltando.

Lo Skimmer distingue i canali manuali CW1 e CW2. In **Auto** una traccia inattiva può conservare lo storico senza mostrare un marcatore attivo. Il testo resta in RAM e può andare perso uscendo dal CW o riavviando il servizio.

**CLR** in **CW RX** sul web e sul touch Spotpear da 10 pollici cancella insieme testo, nominativi e schede QRZ di tutti i canali, comprese le tracce inattive. Usalo in ricezione per iniziare un nuovo ascolto. VFO, toni, marcatori, AFC e Mini-log rimangono invariati.

## Due toni e due canali

In CW singolo il decoder segue un segnale e mantiene l’AFC software. Con **CW Skimmer** in **Auto** segue fino a quattro segnali. Per sceglierne due, seleziona **CW1** e tocca un picco sullo spettro audio o sul waterfall. Ripeti con **CW2** su un altro picco. I due marcatori indicano i toni audio e il VFO resta fermo. **Auto** annulla la selezione manuale.

Su Spotpear da 10 pollici, in ricezione CW o CW-R, chiudi i pannelli aperti e torna allo spettro audio. Scorri in orizzontale o tocca **⇄** per scambiare **CW RX** e spettro. Ripeti per tornare alla disposizione iniziale. Evita il cursore del livello grafico durante lo scorrimento. Sul Kuman da 3,5 pollici i nominativi compaiono come testo nelle righe dello Skimmer.

## Come leggere la scheda

Quando riceve due nominativi distinti sulla stessa traccia, per esempio `Q2DEMO DE Q1DEMO`, il decoder mostra due schede QSO alla prima pausa di parola o al separatore `=` dopo il secondo nominativo. Riconosce anche lo scambio trasmesso senza spazi. Durante un CQ o in assenza di uno scambio completo, attende due letture coerenti del nominativo. Un nuovo CQ chiude l'elenco precedente. Le letture di CW1 e CW2 restano separate. Il riconoscimento del testo non garantisce l'identità di una stazione.

Il Paese deriva dal prefisso e dalla tabella locale del controller. Il badge eQSL indica la presenza esatta nell'elenco AG disponibile sul dispositivo. Se manca il badge, il dato può anche essere indisponibile. Sul web seleziona il nominativo o QRZ per aprire il profilo. Sul touch Spotpear da 10 pollici tocca la riga o il pulsante QRZ nella vista compatta. Inquadra il codice col telefono e chiudi il riquadro con la X in alto a destra. Se manca la libreria di sistema libqrencode.so.4 resta visibile il collegamento.

## Nome, QTH e immagine facoltativi

Il servizio XML è spento alla prima installazione. Il programma funziona anche senza credenziali e non effettua acquisti. Per i dati aggiuntivi usa l'account QRZ Callbook XML separato dalla chiave API del Logbook. QRZ può restituire un record parziale, specialmente per gli account gratuiti. **Bio QRZ** identifica una foto trovata nella biografia. Può essere diversa dalla copertina. Vedi la [specifica di QRZ](https://docs.qrz.com/development/xml-spec/) e il [servizio Callbook](https://www.qrz.com/page/xml_data.html).

### Dal menu web

1. Dopo l'installazione aggiorna la pagina con **Ctrl+F5**. Seleziona **QRZ** accanto a **Wi-Fi**, oppure **Configura QRZ** in CW RX. Il pulsante QRZ nella riga di ciascuna stazione apre invece il profilo di quella stazione.
2. Controlla che l'indirizzo sia `https://<indirizzo-del-Raspberry>:8443/qrz`. Il servizio usa il certificato del pannello Wi-Fi. Se compare un avviso, verifica l'impronta SHA-256 del certificato con quella ottenuta sul Raspberry tramite `openssl x509 -in ~/.config/ic7300-web/wifi-cert.pem -noout -fingerprint -sha256`. Se non puoi verificare il dispositivo, usa la procedura SSH.
3. Inserisci il nominativo e la password dell'account QRZ. **Verifica** prova l'accesso senza scrivere il file. **Verifica e salva** controlla le credenziali e le registra solo se QRZ accetta l'accesso. Un esito con dati limitati consente di usare i campi disponibili.
4. Chiudi con la **X**. Dopo pochi secondi il controller rileva la nuova configurazione. Il decoder mostra **Name** e **QTH** quando presenti e una miniatura quando disponibile, sia in CW singolo sia sulle tracce dello Skimmer.

Il modulo non restituisce la password salvata al browser. Per sostituire le credenziali inserisci anche la password precedentemente salvata sul Raspberry. Per rimuoverle digita soltanto quella password e scegli **Disattiva e rimuovi**. Se non ricordi la vecchia password usa `--disable` via SSH e configura di nuovo l'accesso. Rimuovere il file sul Raspberry non modifica l'account QRZ.

In **CW RX**, **QRZ XML · attivo** indica che il servizio è abilitato. **Configura QRZ** resta sempre disponibile per aprire le impostazioni. Non occorre reinserire le credenziali. Il controller cerca la foto solo quando il decoder conferma il nominativo e mostra la scheda.

### Dal touch Spotpear

Tocca **QRZ** tra **Wi-Fi** e la freccia degli aggiornamenti. Seleziona un campo e digita il nominativo o la password. La tastiera offre lettere maiuscole, minuscole, numeri e simboli. La password resta mascherata. I comandi **Verifica** e **Verifica e salva** usano lo stesso account del web. La **X** riporta alla radio. Il modulo cancella i campi alla chiusura e si chiude dopo tre minuti di inattività.

Per disattivare il servizio seleziona la password già salvata, inseriscila e conferma la rimozione. Il pulsante QRZ nella scheda della stazione apre invece i dettagli del corrispondente e il codice QR del suo profilo.

### In alternativa tramite SSH

Da PowerShell apri un terminale SSH interattivo. Sostituisci `IP_RASPBERRY` con l’indirizzo del tuo Raspberry.

```powershell
ssh -t ic7300@IP_RASPBERRY "python3 ~/ic7300_qrz_xml.py --configure"
```

Segui le istruzioni nel terminale. La prima richiesta di accesso può essere quella del Raspberry. Inserisci utente e password di QRZ soltanto quando il programma li richiede. Nessuna password va scritta nella chat, nell'indirizzo web o negli argomenti del comando.

L'attivazione verifica l'accesso e salva le credenziali sul Raspberry nel file locale `~/.config/ic7300-web/qrz-xml.json` in chiaro con permessi 600. L'utente del servizio e l'amministratore del sistema possono leggerlo. Escludilo da esportazioni, pubblicazioni e backup condivisi. Con il servizio attivo, il Raspberry comunica a QRZ i nominativi confermati tramite HTTPS. I dati restituiti e le miniature restano in memoria per 15 minuti, con un massimo di 24 schede. Chi ha accesso al pannello può vedere nome, città e foto. Usalo sulla rete locale di fiducia.

Lo stato **QRZ XML** è visibile in CW RX. Il modulo non richiede comandi di sintonia o trasmissione.

## Foto automatiche in CW e Skimmer

Con QRZ XML attivo il controller cerca una foto per ogni nominativo confermato. La ricerca funziona anche con un account gratuito, nei limiti dei dati forniti da QRZ. Non occorre preparare un file per ogni stazione.

1. Il controller cerca la copertina nel campo `image` della scheda QRZ. Se manca o non è leggibile, dà precedenza ai collegamenti e alle immagini locali già configurati.
2. Se manca ancora la foto, richiede la biografia tramite il [servizio Callbook](https://docs.qrz.com/development/xml-spec/#biography-data) con il parametro `html`. Legge i riferimenti alle immagini senza eseguire il contenuto della biografia. Considera solo file HTTPS ospitati da QRZ nella cartella del nominativo.
3. La prima foto adatta appare con la dicitura **Bio QRZ**. I filtri cercano di saltare stemmi, contatori, banner e immagini molto piccole. Il controller prova al massimo due immagini candidate. Il risultato può raffigurare, ad esempio, l'antenna o la stazione. Se manca una foto adatta, restano visibili i dati disponibili.

La ricerca avviene in background. CW singolo e Skimmer condividono la stessa scheda per lo stesso nominativo base. Il controller conserva in memoria anche gli esiti senza foto per un massimo di 15 minuti.

Nel browser premi la miniatura per ingrandirla e la **X** per chiuderla. Sul display Spotpear tocca la riga del nominativo per aprire i dettagli, con foto e codice QR. Il controller conserva le proporzioni dell'immagine.

In caso di timeout della biografia o di un collegamento configurato senza copia locale, il controller riprova una sola volta dopo 30 secondi se la scheda è ancora visibile. Il secondo tentativo usa il profilo XML già verificato.

## Foto locali facoltative

Per conservare una copertina già nota puoi indicare il suo collegamento HTTPS su una sola riga in `~/.config/ic7300-web/qrz-photos/<CALL>.url`. Il percorso su `cdn-bio.qrz.com` deve corrispondere al nominativo base. Il collegamento opzionale richiede un record XML verificato e può cambiare se il titolare sostituisce la foto.

Se il profilo non fornisce un'immagine, puoi usare una tua foto associata al nominativo base. Sul Raspberry inseriscila in `~/.config/ic7300-web/qrz-photos/` con il nominativo in maiuscolo e l'estensione in minuscolo, per esempio `Q1DEMO.jpg`. Sono accettati file JPEG e PNG di massimo 2 MiB e 6 megapixel. Per una stazione portatile usa lo stesso nominativo base del link QRZ.

Il pannello indica **Foto locale** sul web e **Locale** sul touch. Le immagini locali funzionano anche senza account XML e rimangono sul dispositivo. Il browser riceve solo la miniatura priva dei metadati originali. Se QRZ restituisce una foto valida, ha la precedenza. Ogni canale mostra solo le immagini dei suoi corrispondenti. Le copie in memoria scadono dopo 15 minuti. Per rimuovere una foto locale elimina il file corrispondente e chiudi la scheda aperta.

## Controllo e disattivazione

Sul Raspberry, il primo comando controlla la configurazione locale senza effettuare un accesso. Il secondo disabilita il servizio e rimuove il file delle credenziali XML.

```sh
python3 ~/ic7300_qrz_xml.py --status
python3 ~/ic7300_qrz_xml.py --disable
```

Il collegamento manuale a QRZ, il Paese dal prefisso e le eventuali foto locali restano disponibili. In caso di timeout o dati mancanti la ricezione continua. Se la pagina indica un errore di accesso, ripeti la configurazione dal pannello QRZ o dal terminale.
