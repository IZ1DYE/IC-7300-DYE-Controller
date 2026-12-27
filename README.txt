IC-7300 DYE Controller - installer V1.3.0
AI CW usa DeepCW Narrow in locale in CW singolo e nello Skimmer.
Con AFC attivo scegli il picco audio senza spostare il VFO.
Installazione e aggiornamento cercano ONNX Runtime. Se manca, provano a
scaricare circa 11 MB da Debian e a verificarli. In caso di errore il CW
classico resta disponibile. Riconnetti Internet e premi AI CW per riprovare.

Sul VFO web punta una cifra e gira la rotellina. In 3.557.00 il primo
zero dopo il secondo punto vale 100 Hz a scatto, il secondo 10 Hz.
I pulsanti + e - continuano a usare il Passo selezionato.

Modo > MARINE RX apre NAVTEX, DSC e WXFAX sul web e sul touch.
Usa Stop per ripristinare il VFO prima di aggiornare o cambiare funzione.
La X chiude solo la vista. Salva la carta WXFAX prima del riavvio.
Solo per ascolto sperimentale. Non usare per la sicurezza in mare.

Dalla V1.2.2 gli aggiornamenti successivi si possono installare
dal browser tramite Aggiornamenti > Verifica > Scarica > Installa via web.
Verificare il certificato HTTPS prima di inserire la password locale
di ic7300. Attendere la conferma della versione dopo il riavvio dei servizi.
Per il primo passaggio dalla V1.2.0 o precedenti usare la conferma
locale o SSH. La V1.2.1 di prova supporta già la conferma via web.
Raspberry Pi OS 13 Trixie 32-bit/armhf per Raspberry Pi 3 e Zero 2 W.

CW RX e Skimmer conservano il testo e le schede QRZ durante le
correzioni di frequenza. CLR cancella le ricezioni CW di tutti i
canali senza spostare VFO o marker. Lo storico CW risiede in memoria.
La lista RBN è più compatta sul web. Lo Spotpear mostra 7 spot
nel riquadro e 10 nella vista Full, anche accanto al mappamondo.

English - V1.3.0
AI CW runs DeepCW Narrow locally in single-channel CW and Skimmer.
With AFC enabled, pick the audio peak without retuning the VFO.
Setup and upgrades check ONNX Runtime and can download and verify
about 11 MB from Debian if needed. If the optional download fails,
standard CW stays available. Reconnect and press AI CW to retry.

Open Mode > MARINE RX for NAVTEX, DSC and WXFAX on web and touch.
Press Stop to restore the VFO before updating or switching tasks.
X only closes the view. Save the WXFAX chart before restarting.
Experimental reception only. Do not rely on it for maritime safety.

CW RX retains decoded text and QRZ cards while tuning. CLR clears all
CW channels without moving the VFO or markers. The 10-inch Spotpear
shows 7 RBN rows in the panel and 10 in Full, including the globe view.
From V1.2.0 or earlier, approve once on the Pi or use SSH. With
V1.2.2 installed you can approve future updates in the web browser.
Check the HTTPS certificate before entering the local password.
See docs/UPDATES.md and docs/INSTALLATION.md in the GitHub project.

RBN in CW sul web e sul touch Spotpear da 10 pollici
Apri RBN per raccogliere i rapporti. Seleziona un nominativo per il
dettaglio e Chi mi riceve? per lo storico della tua stazione (24 ore).
Sul touch apri Full e poi Mappamondo. Trascina il globo per ruotarlo.
Usa la rotellina sul web o i tasti + e - sul touch per lo zoom da 1x
a 8x. Centra ripristina la vista iniziale. Delta S indica una stima
sopra il rumore del ricevitore, con 6 dB per punto S.
Guida in italiano e inglese su GitHub in docs/RBN.md e docs/RBN.en.md.

In ricezione puoi usare CW Skimmer in Auto o puntare CW1 e CW2.
Il decoder CW singolo e lo Skimmer mostrano i nominativi del QSO
separatamente per ciascun segnale. Sul web e sul touch Spotpear da
10 pollici apri QRZ per configurare il Callbook XML facoltativo.
Il controller cerca automaticamente la foto dei nominativi confermati.
Se manca la copertina e non ci sono immagini già associate, mostra
la prima immagine adatta della biografia con la dicitura Bio QRZ.
Nome, QTH e foto dipendono dai dati forniti da QRZ. Sullo Spotpear
scorri in orizzontale per scambiare CW RX e spettro audio.
Per il codice QR su un sistema già installato serve libqrencode4.
La guida è disponibile su GitHub in docs/CW-QRZ-XML.md (IT)
e docs/CW-QRZ-XML.en.md (EN).
Su web e touch da 10 pollici puoi scambiare RBN e DX Cluster con
lo spettro audio o aprire ciascun pannello a tutto schermo.
Chiudere il panorama RF su tutti i client prima di usare il menu MHz
della radio. Dopo l'aggiornamento ricaricare la pagina web.
Installazione: sudo bash IC-7300_DYE_Controller.run
Solo verifica: bash IC-7300_DYE_Controller.run --verify
Installazione senza display: sudo bash IC-7300_DYE_Controller.run --headless

Richiede accesso Internet ai repository APT durante l'installazione.
Il file contiene applicazione web/touch, decoder compilati JS8/MSK144/FT8 rapido,
geografia e configurazione dei servizi. Il driver TFT35A, quando necessario,
viene scaricato dalla revisione verificata del fornitore; un overlay già
installato viene conservato.
Non contiene log, cartoline, password, chiavi API, locator o nominativo di altri
utenti. I dati esistenti su un'installazione precedente vengono conservati.
La configurazione del display si applica al riavvio (sudo reboot).
Senza un display disponibile, il pannello web rimane operativo.
Al primo avvio: selezionare la lingua, calibrare se richiesto, impostare
nominativo/locator e verificare CI-V USB a 115200 baud o cambiare baud.
Indirizzo web: http://<IP-Raspberry>:8080/.
HTTPS Wi-Fi: https://<IP-Raspberry>:8443/ (certificato locale generato).
Hotspot IC-7300 inattivo per default, attivabile dopo verifica delle
capacità Wi-Fi del dispositivo. Per password generata: sudo cat
/etc/ic7300/hotspot-password. Quando attivo: http://10.42.0.1:8080/.
L'installazione non attiva la trasmissione RF.
Compatibilità binari: armhf su Raspberry Pi OS 13. Il pacchetto non è
un'immagine SD e non è destinato a Raspberry Pi OS 64 bit.

Licenza del codice originale: GNU GPLv3. Vedere LICENSE e THIRD_PARTY_NOTICES.md.
Sorgenti dei decoder: https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases
