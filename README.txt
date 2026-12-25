IC-7300 DYE Controller - installer V1.2.0
Raspberry Pi OS 13 Trixie 32-bit/armhf per Raspberry Pi 3 e Zero 2 W.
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
