# IC-7300 DYE Controller · QRZ in ricezione CW

[English](CW-QRZ-XML.en.md) · [README](../README.md) · [Schermate](SCHERMATE.md#cw-rx)

## Due toni e due canali

In CW singolo il decoder segue un segnale e mantiene l’AFC software. Con **CW Skimmer** in **Auto** segue fino a quattro segnali. Per sceglierne due, seleziona **CW1** e tocca un picco sullo spettro audio o sul waterfall. Ripeti con **CW2** su un altro picco. I due marcatori indicano i toni audio e il VFO resta fermo. **Auto** annulla la selezione manuale.

Su Spotpear da 10 pollici, in ricezione CW o CW-R, chiudi i pannelli aperti e torna allo spettro audio. Scorri in orizzontale o tocca **⇄** per scambiare **CW RX** e spettro. Ripeti per tornare alla disposizione iniziale. Evita il cursore del livello grafico durante lo scorrimento. Sul Kuman da 3,5 pollici i nominativi compaiono come testo nelle righe dello Skimmer.

## Come leggere la scheda

Quando riceve due nominativi distinti sulla stessa traccia, per esempio `Q2DEMO DE Q1DEMO`, il decoder mostra due schede QSO alla prima pausa di parola o al separatore `=` dopo il secondo nominativo. Riconosce anche lo scambio trasmesso senza spazi. Durante un CQ o in assenza di uno scambio completo, attende due letture coerenti del nominativo. Un nuovo CQ chiude l'elenco precedente. Le letture di CW1 e CW2 restano separate. Il riconoscimento del testo non garantisce l'identità di una stazione.

Il Paese deriva dal prefisso e dalla tabella locale del controller. Il badge eQSL indica la presenza esatta nell'elenco AG disponibile sul dispositivo. Se manca il badge, il dato può anche essere indisponibile. Sul web seleziona il nominativo o QRZ per aprire il profilo. Sul touch Spotpear da 10 pollici tocca la riga o il pulsante QRZ nella vista compatta. Inquadra il codice col telefono e chiudi il riquadro con la X in alto a destra. Se manca la libreria di sistema libqrencode.so.4 resta visibile il collegamento.

## Nome, QTH e immagine facoltativi

Il servizio XML è spento alla prima installazione. Il programma funziona anche senza credenziali e non effettua acquisti. Per i dati aggiuntivi usa l'account QRZ Callbook XML separato dalla chiave API del Logbook. QRZ può restituire un record parziale, specialmente per gli account gratuiti. La foto è l'immagine principale del profilo quando QRZ fornisce il relativo campo e la risorsa è leggibile via HTTPS. Non tutte le stazioni hanno una foto. Vedi la [specifica di QRZ](https://docs.qrz.com/development/xml-spec/) e il [servizio Callbook](https://www.qrz.com/page/xml_data.html).

### Dal menu web

1. Dopo l'installazione aggiorna la pagina con **Ctrl+F5**. Seleziona **QRZ** accanto a **Wi-Fi**, oppure **Configura QRZ** in CW RX. Il pulsante QRZ nella riga di ciascuna stazione apre invece il profilo di quella stazione.
2. Controlla che l'indirizzo sia `https://<indirizzo-del-Raspberry>:8443/qrz`. Il servizio usa il certificato del pannello Wi-Fi. Se compare un avviso, verifica l'impronta SHA-256 del certificato con quella ottenuta sul Raspberry tramite `openssl x509 -in ~/.config/ic7300-web/wifi-cert.pem -noout -fingerprint -sha256`. Se non puoi verificare il dispositivo, usa la procedura SSH.
3. Inserisci il nominativo e la password dell'account QRZ. **Verifica** prova l'accesso senza scrivere il file. **Verifica e salva** controlla le credenziali e le registra solo se QRZ accetta l'accesso. Un esito con dati limitati consente di usare i campi disponibili.
4. Chiudi con la **X**. Dopo pochi secondi il controller rileva la nuova configurazione. Il decoder mostra **Name** e **QTH** quando presenti e una miniatura quando disponibile, sia in CW singolo sia sulle tracce dello Skimmer.

Il modulo non restituisce la password salvata al browser. Per sostituire le credenziali inserisci anche la password precedentemente salvata sul Raspberry. Per rimuoverle digita soltanto quella password e scegli **Disattiva e rimuovi**. Se non ricordi la vecchia password usa `--disable` via SSH e configura di nuovo l'accesso. Rimuovere il file sul Raspberry non modifica l'account QRZ.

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

## Immagine principale della stazione

Il controller usa il campo `image` del record QRZ XML. Se il campo manca o la foto non è disponibile, con XML attivo puoi associare a quel singolo nominativo un collegamento pubblico alla sua immagine principale. Sul Raspberry inserisci il collegamento HTTPS in una sola riga nel file `~/.config/ic7300-web/qrz-photos/<CALL>.url`, con il nominativo base in maiuscolo. Il percorso dell'immagine su `cdn-bio.qrz.com` deve corrispondere al nominativo. Il controller verifica il percorso e non interroga il codice HTML della biografia. Il collegamento è specifico della foto selezionata e va aggiornato se il titolare la sostituisce. Le immagini restano nella cache in memoria fino a 15 minuti.

Nel browser premi la miniatura per ingrandirla e la **X** per chiuderla. Sul display Spotpear tocca la riga del nominativo per aprire i dettagli, con foto e codice QR. Il controller conserva le proporzioni dell'immagine.

## Foto locali facoltative

Se il profilo non fornisce un'immagine, puoi usare una tua foto associata al nominativo base. Sul Raspberry inseriscila in `~/.config/ic7300-web/qrz-photos/` con il nominativo in maiuscolo e l'estensione in minuscolo, per esempio `Q1DEMO.jpg`. Sono accettati file JPEG e PNG di massimo 2 MiB e 6 megapixel. Per una stazione portatile usa lo stesso nominativo base del link QRZ.

Il pannello indica **Foto locale** sul web e **Locale** sul touch. Le immagini locali funzionano anche senza account XML e rimangono sul dispositivo. Il browser riceve solo la miniatura priva dei metadati originali. Se QRZ restituisce una foto valida, ha la precedenza. Ogni canale mostra solo le immagini dei suoi corrispondenti. Le copie in memoria scadono dopo 15 minuti. Per rimuovere una foto locale elimina il file corrispondente e chiudi la scheda aperta.

## Controllo e disattivazione

Sul Raspberry, il primo comando controlla la configurazione locale senza effettuare un accesso. Il secondo disabilita il servizio e rimuove il file delle credenziali XML.

```sh
python3 ~/ic7300_qrz_xml.py --status
python3 ~/ic7300_qrz_xml.py --disable
```

Il collegamento manuale a QRZ, il Paese dal prefisso e le eventuali foto locali restano disponibili. In caso di timeout o dati mancanti la ricezione continua. Se la pagina indica un errore di accesso, ripeti la configurazione dal pannello QRZ o dal terminale.
