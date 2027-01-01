# IC-7300 DYE Controller V1.3.0

<!-- traffic:start -->
**Download installer:** 22 · **Stelle:** 0

**Traffico GitHub (ultimi 14 giorni):** 207 visualizzazioni · 45 visitatori unici · aggiornato 01/01/2027 UTC.

**Download per versione**

| Versione | Data UTC | Download installer | Scarica |
| --- | --- | ---: | --- |
| [v1.3.0](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.3.0) | 2026-12-27 | 3 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.3.0/IC-7300_DYE_Controller.run) |
| [v1.2.2](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.2.2) | 2026-12-26 | 4 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.2.2/IC-7300_DYE_Controller.run) |
| [v1.2.0](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.2.0) | 2026-12-25 | 4 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.2.0/IC-7300_DYE_Controller.run) |
| [v1.1.9](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.9) | 2026-12-24 | 1 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.9/IC-7300_DYE_Controller.run) |
| [v1.1.8](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.8) | 2026-12-24 | 2 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.8/IC-7300_DYE_Controller.run) |
| [v1.1.7](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.7) | 2026-12-24 | 1 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.7/IC-7300_DYE_Controller.run) |
| [v1.1.6](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.6) | 2026-12-21 | 7 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.6/IC-7300_DYE_Controller.run) |
<!-- traffic:end -->

**🇮🇹 Italiano** | [🇬🇧 English](README.en.md) · [Install in English](docs/INSTALLATION.md) · [Installazione in italiano](docs/INSTALLAZIONE.md)

[Sito ufficiale del progetto](https://iz1dye.github.io/IC-7300-DYE-Controller/) · **[Scarica l'installer (.run)](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run)** · [Note di rilascio](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest) · [Aggiornamenti e ripristino](docs/AGGIORNAMENTI.md)

[Sorgenti decoder V1.3.0](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller_decoder_sources.zip) · [Licenze, attribuzioni e verifica dei sorgenti](docs/LICENSE-AUDIT-v1.3.0.md) · [Riconoscimenti WSJT-X e JS8Call](licenses/wsjtx-js8call-acknowledgements.txt)

Console autonoma open source per Icom IC-7300 e Raspberry Pi Zero 2 W / Raspberry Pi 3, con controllo radio via CI-V USB, audio digitale, FT8 RX/TX, CW, RBN, SSTV, FT4, WSPR, MSK144 e supporto transverter. Interfaccia touch locale e pannello web per PC, tablet e smartphone.

## V1.3.0 · AI CW e MARINE RX

- **Rotellina sul VFO web.** Punta la cifra da regolare. Si colora di blu e compare il passo. Punta la prima cifra dopo il secondo punto per spostarti di **100 Hz** a scatto. Sui MHz e sui punti la rotellina usa il valore di **Passo**, come i pulsanti **+** e **−**.
- **AI CW** affianca il decoder classico con DeepCW Narrow. Premi il pulsante blu per tornare al decoder standard. Con AFC attivo, scegli un picco audio senza spostare il VFO. Lo Skimmer segue due tracce manuali oppure fino a quattro in Auto, con testo e nominativi distinti. La scheda QRZ mantiene il nominativo già confermato se il CQ successivo arriva disturbato. [Guida a DeepCW](docs/DeepCW-Narrow.md)
- **MARINE RX** si apre dal menu **Modo** sul web e sui display da 3,5″ e 10″. Segui il conto alla rovescia NAVTEX, leggi le chiamate DSC con controllo ECC e salva dal web le carte WXFAX complete. **Stop** ripristina la sintonia di partenza se non hai cambiato il VFO manualmente. [Guida alla ricezione marittima](docs/MARINE-RX.md)
- **Installazione e aggiornamento** verificano ONNX Runtime. Se manca e il sistema è compatibile, scaricano circa 11 MB da Debian. Se il download fallisce, il CW classico continua a funzionare. Riconnetti il Raspberry a Internet e premi **AI CW** per riprovare.

![AI CW su due canali con dati dimostrativi](docs/screenshots/cw-ai-130-it.png)

*Esempio sul touch da 10″ con segnali simulati e nominativi di fantasia. [Menu Modo con MARINE RX sul touch da 3,5″](docs/screenshots/modo-130-it.png)*

MARINE RX è sperimentale. Non usarlo per la sicurezza della navigazione o per le emergenze.

## V1.2.2 · CW, spot RBN e aggiornamenti via web

- **Continua a leggere il QSO mentre sintonizzi.** Cambia il VFO o seleziona un picco audio. In CW singolo e nello Skimmer restano il testo già decodificato e le schede QRZ. **CLR** in CW RX pulisce tutti i canali senza spostare i marcatori. [Come funziona](docs/CW-QRZ-XML.md)
- **Più spot sullo schermo.** Le righe RBN sono più compatte sul web. Lo Spotpear da 10 pollici mostra fino a 7 spot accanto allo spettro e 10 a schermo intero, anche con il globo aperto. [Pannello e comandi](docs/RBN.md)
- **Aggiorna anche un Raspberry senza display.** Dopo l’installazione della V1.2.2 puoi verificare, scaricare e autorizzare i prossimi aggiornamenti dal browser. Controlla il certificato HTTPS prima di inserire la password locale. Le release pubbliche si scaricano senza token GitHub.

**Se parti dalla V1.2.0 o da una versione precedente**, conferma ancora una volta sul Raspberry oppure usa SSH. La versione di prova V1.2.1 consente già la conferma web. [Aggiornamento e ripristino](docs/AGGIORNAMENTI.md)

![Spotpear con sette spot RBN e pulsante CLR, dati simulati](docs/screenshots/rbn-compact-122-it.png)

*Esempio generato con la V1.2.2 e dati simulati.*

## V1.2.0 · Rapporti RBN e mappamondo interattivo

In CW apri **RBN** sul web o sullo Spotpear da 10 pollici. Con **Chi mi riceve?** puoi vedere quali ricevitori hanno segnalato il tuo nominativo nelle ultime 24 ore. Per ogni rapporto trovi ora UTC, frequenza, velocità, Paese, SNR e stima dei punti S sopra il rumore.

Apri **Mappamondo** e trascina il globo per ruotarlo. Per lo zoom da **1× a 8×**, usa la rotellina sul web o **+** e **−** sul touch. **Centra** ripristina la vista iniziale. Il VFO resta fermo.

[Guida RBN e interpretazione dei rapporti](docs/RBN.md) · [Aggiornamento e ripristino](docs/AGGIORNAMENTI.md)

![Chi mi riceve sul touch Spotpear con il globo a 4×](docs/screenshots/rbn-touch-4x-it.png)

*Esempio con cinque rapporti simulati. Lo zoom e la rotazione restano invariati al rinnovo degli spot.*

### Funzioni introdotte nella V1.1.9

- **Foto QRZ automatiche** sul web e sul touch Spotpear da 10 pollici. Attiva **QRZ XML** una volta. In CW singolo e su ogni canale dello Skimmer, il controller cerca una foto per ciascun nominativo confermato, compresi entrambi i corrispondenti di un QSO.
- **Bio QRZ** indica la prima immagine adatta della biografia. Il controller la cerca se manca la copertina QRZ e non è disponibile un’immagine già associata. Funziona anche con account gratuito quando QRZ fornisce i dati. Se la foto manca, la scheda mostra comunque i dati disponibili.
- **Schede CW aggiornate**. Sul touch la foto compare anche se la scheda è già aperta. Se la richiesta alla biografia scade, il controller riprova dopo 30 secondi se il nominativo è ancora visibile. Corretta la visualizzazione della Sicilia con la bandiera italiana.

### Funzioni introdotte nella V1.1.8

- **CW singolo e Skimmer** usano lo stesso decoder Morse. L’AFC software segue il tono in ricezione. Il testo completo resta separato per canale e il decoder distingue meglio `DE`, `K` e `KN` dai nominativi.
- **Due schede per QSO**. Durante un CQ compare chi chiama. In uno scambio diretto puoi vedere entrambi i corrispondenti su ciascuna traccia, con Paese, eventuale badge eQSL e collegamento QRZ.
- **QRZ XML facoltativo**. Apri **QRZ** accanto a **Wi-Fi** per verificare e salvare l’account. Nome, QTH e foto dipendono dal profilo e dai dati accessibili. Puoi usare anche immagini locali.
- **Touch Spotpear da 10 pollici**. Scorri in orizzontale o tocca **⇄** per scambiare CW RX e spettro audio. Tocca una scheda per i dettagli e il codice QR. Sul Kuman da 3,5 pollici le righe dello Skimmer mostrano fino a due nominativi.

[Guida a CW e QRZ XML](docs/CW-QRZ-XML.md) · [Esempi dei due layout touch](docs/SCHERMATE.md#cw-rx) · [Aggiornamento dalla serie V1.1.x](docs/AGGIORNAMENTI.md)

### Funzioni introdotte nella V1.1.7

- **CW Skimmer multicanale** su web e touch. In **Auto** segue fino a quattro segnali. Per puntarne due manualmente seleziona **CW1** o **CW2** e tocca un picco sullo spettro audio o sul waterfall. Il VFO resta fermo.
- **RBN e DX Cluster** sul web e sul touch da 10 pollici. Con **⇄** scambi il pannello e lo spettro audio. **Full** apre la vista a tutto schermo e la **X** in alto a destra ripristina la disposizione precedente.
- **Menu bande dell’IC-7300**. Il controller interrompe le richieste dello spettro RF quando chiudi il panorama. Per usare il menu MHz della radio, torna allo spettro audio sul touch e chiudi il panorama in tutte le schede web.

Dopo il riavvio aggiorna il browser con **Ctrl+F5**. L’[installer V1.3.0](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run) è disponibile solo nelle Release GitHub.

<a href="docs/screenshots/physical-touch-cw-rbn-v1.0.jpg"><img src="docs/screenshots/physical-touch-cw-rbn-v1.0.jpg" alt="Foto reale del prototipo DYE Controller con IC-7300, decoder CW e RBN" width="520"></a>

*Foto di IZ1DYE Michele del prototipo V1.0 con pannello touch da 10 pollici e IC-7300, in CW sugli 80 metri con AFC e RBN Spotter (20/12/2026). Ritaglio fotografico dell'originale.*

### Display touch da 3,5 pollici

<a href="docs/screenshots/physical-touch-35-cw.jpg"><img src="docs/screenshots/physical-touch-35-cw.jpg" alt="CW sui 40 m sul display da 3,5 pollici" width="310"></a>
<a href="docs/screenshots/physical-touch-35-ft8-rx.jpg"><img src="docs/screenshots/physical-touch-35-ft8-rx.jpg" alt="FT8 RX sul display da 3,5 pollici" width="310"></a>
<a href="docs/screenshots/physical-touch-35-ft8-globe.jpg"><img src="docs/screenshots/physical-touch-35-ft8-globe.jpg" alt="Globo FT8 sul display da 3,5 pollici" width="310"></a>

*Foto reali di IZ1DYE Michele (22/12/2026): CW sui 40 m con spettro e waterfall, FT8 RX a 7,074 MHz con 24 messaggi e globo FT8 con 12 spot. Tocca una foto per ingrandirla.*

[Scarica la presentazione del progetto (PDF, italiano)](https://github.com/IZ1DYE/IC-7300-DYE-Controller/raw/main/docs/presentations/IC-7300_DYE_Controller_Presentazione_IT.pdf)

## Supporta il progetto

Se apprezzi DYE Controller, puoi sostenere il suo sviluppo con una donazione volontaria. Il software rimane gratuito e open source.

<a href="https://paypal.me/IZ1DYE"><img src="docs/paypal-donate-it.svg" alt="Dona ora tramite PayPal" width="200"><br><img src="https://www.paypalobjects.com/webstatic/i/logo/rebrand/ppcom.svg" alt="PayPal" width="250"></a>

73 de IZ1DYE Michele

## FT8 RX e TX automatico

Ricezione live con waterfall, sincronismo degli slot UTC, rapporti reali in dB, filtro Solo CQ, bandierine, locator e distanza. Selezione del corrispondente e preparazione della risposta con tono TX, progressione QSO, retry, watchdog e Mini-log ADIF.

![FT8 RX live sul touch da 10 pollici](docs/screenshots/ft8-rx-live-touch.png)

![FT8 TX, selezione del messaggio e tono del corrispondente sul touch](docs/screenshots/ft8-tx-touch.png)

[Schermata TX web](docs/screenshots/ft8-tx-web.jpg) · [FT8 e DX Cluster sugli 8 metri](docs/screenshots/ft8-touch-8m.png)

## Mappamondo FT8 live

Globo interattivo ruotabile con mouse o touch, spot aggiornati dalle decodifiche FT8, bandierine, locator, distanza e rapporto in dB. Il filtro Solo CQ è disponibile anche nel globo. Le linee verdi opzionali collegano il locator della propria stazione alle stazioni ricevute.

![Globo FT8 con bandierine, linee e filtro Solo CQ, schermate di esempio](docs/screenshots/ft8-globe-flags-links-example.png)

## TRV e nuove bande

Preset digitali per gli 8 m (40 MHz) e i 4 m (70 MHz), oltre alla modalità transverter con visualizzazione della frequenza RF e della IF. Profili TRV per 144, 432, 1296, 2320, 5760, 10368 e 24048 MHz con hardware esterno compatibile.

![Selezione bande FT8 e TRV, esempio](docs/screenshots/ft8-band-trv-example.png)

![Profili TRV VHF e UHF, schermate di esempio](docs/screenshots/trv-vhf-uhf-example.png)

![Profili TRV microonde, schermate di esempio](docs/screenshots/trv-microwave-example.png)

## SSTV RX e Rullino

Decodifica delle immagini in ricezione, sincronizzazione automatica VIS o di riga, anteprima accanto al waterfall e archivio delle immagini salvate.

![Cartolina IZ1DYE con panorama delle Langhe e Rullino SSTV, esempio simulato](docs/screenshots/sstv-gallery-photo-example.png)

*Esempio simulato Martin M1. Foto ritagliata di Helge Høifødt, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:View_of_Langhe_from_La_Morra.JPG), [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). L'adattamento fotografico mantiene la stessa licenza.*


## Decoder CW con AFC software

Decodifica Morse in tempo reale con stima della velocità WPM, selezione del tono da 500 a 900 Hz, CW/CW-R, centratura dal waterfall e AFC software attivo all'avvio. L'AFC segue la nota audio lasciando stabile il VFO fisico. I nominativi riconosciuti possono mostrare il badge eQSL e, sul web, un collegamento diretto a QRZ.

In CW o CW-R il pulsante **Skimmer** diventa blu quando è attivo. I marker colorati identificano i canali e ogni riga mostra tono, velocità e testo decodificato. La selezione manuale accetta toni tra 150 e 2.800 Hz separati da almeno 150 Hz. Le modifiche a CW2 si aggiornano su entrambe le interfacce. **Auto** cancella le selezioni manuali, comprese quelle ancora in attesa di un tocco.

Uno scambio completo come `Q2DEMO DE Q1DEMO` identifica due stazioni alla fine del secondo nominativo. Per un CQ o un nominativo isolato il decoder attende una conferma. Un nuovo CQ chiude lo scambio precedente. Controlla il testo ricevuto prima di registrare il QSO.

<a href="docs/screenshots/cw-skimmer-qso-demo.png"><img src="docs/screenshots/cw-skimmer-qso-demo.png" alt="CW1 e CW2 con due QSO simulati a 600 e 1.100 Hz" width="650"></a>

*Esempio illustrato con due segnali simulati e quattro profili di fantasia. Verde per CW1 a 600 Hz, blu per CW2 a 1.100 Hz.*

[Guida a CW e QRZ XML](docs/CW-QRZ-XML.md)

![CW live: F6ARC decodificato sui 40 m con FIL2 e AFC software a 602 Hz](docs/screenshots/cw-afc-fil2-touch.png)

## Decoder RTTY

Ricezione RTTY e RTTY-R, riconoscimento automatico del baud rate, marker Mark/Space, AFC e centratura del segnale tramite clic o tocco sul waterfall. Preset di frequenza per le bande radioamatoriali.

![RTTY live a 45,45 baud e shift 170 Hz sul touch](docs/screenshots/rtty-auto-touch.jpg)

## DX Cluster

Spot in diretta da DX Summit, nodi G6NHU-2 / EA4RCH-5 e cluster configurabile manualmente. Filtri per banda e modo, storico da 5 minuti a 6 ore e sintonia del VFO dalla frequenza selezionata. Sul touch il cluster può seguire automaticamente banda e modo della radio.

![DX Cluster web con filtro FT8, 20 m e storico 6 ore](docs/screenshots/dx-cluster-web.jpg)

![DX Cluster sul touch con spot e sintonia per frequenza](docs/screenshots/dx-cluster-touch.jpg)

## RBN ufficiale per il CW

Sul web e sul touch da 10 pollici, apri **RBN** in CW. La lista mostra l’ultimo rapporto per nominativo negli ultimi 20 minuti. **RX / Paesi** indica il numero di ricevitori distinti e di Paesi riceventi. Apri **Dettagli** sul web oppure tocca il nominativo sul touch per leggere i singoli rapporti. Solo il comando della frequenza di uno spot in diretta può sintonizzare il VFO.

- **Chi mi riceve?** mostra i rapporti del nominativo configurato raccolti localmente nelle ultime 24 ore, fino a 2.048 spot. Apri RBN dopo ogni avvio per avviare la raccolta. I rapporti personali restano consultabili dopo il riavvio. La consultazione non richiede trasmissioni.
- **SNR** è il rapporto segnale/rumore pubblicato dal ricevitore. **ΔS** lo esprime in punti S relativi al rumore, con la convenzione di 6 dB per punto. Ad esempio 14 dB corrispondono a circa +2,3 punti S. La lettura assoluta dello S-meter e il livello in dBµV richiedono il livello di rumore del ricevitore.
- **Mappamondo** mostra le tratte in base ai filtri, con un massimo di 240 tratte distinte. Le posizioni sono indicative, basate sull’entità DXCC e sul locator configurato per la propria stazione. Trascina il globo con il dito o il mouse in orizzontale e in verticale. Per ingrandire da **1× a 8×**, usa la rotellina sul globo nel browser o i pulsanti **+** e **−** sul touch. Lo zoom e l’orientamento restano invariati durante l’aggiornamento degli spot. Usa le frecce per ruotare a scatti e **Centra** per tornare alla vista iniziale.
- Filtra per banda, WPM, area TX, Paese RX, soglia SNR, eQSL o Marconi Club. Puoi ordinare per UTC, MHz, WPM, SNR o numero di ricevitori. **Full** apre la vista estesa sul touch. **X** riporta alla vista compatta.

![RBN ufficiale sul touch insieme a decoder CW e waterfall](docs/screenshots/rbn-official-touch-live.png)

[RBN ufficiale sul web con filtri e stato AFC](docs/screenshots/rbn-official-web-live.jpg)

## Mini-log, eQSL e QRZ Logbook

Il Mini-log integrato legge ed esporta il file ADIF, permette la ricerca per nominativo e mostra banda, locator, distanza, rapporti e stato eQSL. Nei decoder e negli spot RBN il badge verde eQSL identifica i nominativi presenti nell'elenco Authenticity Guaranteed.

![Badge eQSL verdi nelle decodifiche FT4 live](docs/screenshots/eqsl-ft4-live.png)

**eQSL:** configurare username e password in Mini-log, verificare l'account, attivare Auto eQSL per i QSO FT8 completati e sincronizzare le cartoline ricevute. Il Rullino permette di filtrare per anno, banda e modo e aprire le QSL salvate.

![Configurazione eQSL, schermata della versione precedente](docs/screenshots/eqsl-account-config.png)

**QRZ:** il Mini-log dispone di configurazione della chiave API, verifica dell'accesso e caricamento del log tramite l'account QRZ Logbook. L'upload richiede l'accesso API previsto dal servizio. Sul decoder CW web il nominativo riconosciuto è collegato alla relativa pagina QRZ.

![Configurazione QRZ Logbook con chiave nascosta](docs/screenshots/qrz-logbook-config.png)

## WSPR RX

Monitoraggio dei beacon e della propagazione, slot UTC di 120 secondi e scelta tra profilo Fast e Standard. La lista mostra nominativo, locator, frequenza, SNR, potenza del beacon in mW o W, distanza, bandierina e badge eQSL quando disponibile.

![WSPR live sui 40 m con potenza, distanza e badge eQSL](docs/screenshots/wspr-rx-live.png)

[Profilo WSPR Standard con beacon ricevuti](docs/screenshots/wspr-standard-live.png)

## FT4 RX

Decodifica dei messaggi FT4 con slot di 7,5 secondi, preset di frequenza per banda, waterfall, SNR, tono audio, paese, distanza, filtro CQ e indicazione eQSL.

![FT4 live sui 20 m con bandiere e badge eQSL](docs/screenshots/eqsl-ft4-live.png)

## MSK144 RX e TX

Preset meteor scatter per 10, 8, 6 e 4 m. Ricezione dei ping MSK144 e preparazione delle sequenze QSO con selezione del periodo T/R, Call First, retry, watchdog, Log auto e annullamento TX.

![MSK144 in ascolto sui 6 m, cattura senza messaggi decodificati](docs/screenshots/msk144-rx-live.png)

![Sequenza MSK144 da CQ a 73 in simulazione sul touch](docs/screenshots/msk144-qso-touch-simulation.jpg)

[Simulazione MSK144 sul web](docs/screenshots/msk144-qso-web-simulation.jpg)

## JS8Call RX e chat

Ricezione e messaggistica HF con velocità Slow, Normal, Fast, Turbo e MULTI. La lista mostra UTC, nominativo, SNR, tono e messaggio; la chat consente di preparare una risposta da tastiera, con controlli TX dedicati e conferma esplicita.

![JS8Call MULTI live sui 40 m con messaggi Normal e Fast](docs/screenshots/js8-rx-multi-live.png)

## Funzioni principali

- VFO A/B, Split, sintonia per cifra, preset di banda e modo, TRV, memorie, controlli radio, accordatore e SWR.
- Spettro audio RX, panorama RF e waterfall, sintonia mediante tocco o clic e audio RX in diretta.
- FT8 e FT4, MSK144, WSPR, CW, RTTY, SSTV, JS8Call, APRS e RPR (RPR con modem compatibile esterno).
- FT8 con sequenza QSO automatica, retry, watchdog, selezione del tono, storico, mappamondo e Mini-log ADIF. MSK144 e JS8Call dispongono di funzioni TX dedicate.
- CW con AFC software attivo al boot, ricerca QRZ dei nominativi decodificati e RBN ufficiale, DX Cluster live e filtri storico, banda e modo.
- Mini-log, esportazione ADIF, opzioni QRZ Logbook ed eQSL, Rullino delle QSL e badge di autenticità.
- Gestione Wi-Fi client e hotspot, lingua, adattamento display e calibrazione touch al boot.

Le opzioni TX dipendono dal modo, dall'abilitazione RF e dalla configurazione radio. I servizi QRZ/eQSL richiedono un account proprio; RPR richiede l'hardware dedicato.

## Installazione

Scarica [IC-7300_DYE_Controller.run](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run) da GitHub Releases e mantieni il nome originale. L'installer contiene il software, i binari ARM e la configurazione dei servizi. Nella [stessa release](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest) trovi anche i sorgenti dei decoder. Per installare il controller non serve clonare il repository.

Usa Raspberry Pi OS 13 Trixie **32 bit (armhf)**. Se il driver del display non è disponibile, l’avvio prosegue in modalità web. La correzione del menu bande è stata verificata in ricezione su un IC-7300 con interfaccia web e touch da 10 pollici. Resta da completare il collaudo con CI-V, audio USB e touch fisico sullo Zero 2 W.

```bash
bash IC-7300_DYE_Controller.run --verify
sudo bash IC-7300_DYE_Controller.run
sudo reboot
```

Per l'installazione senza display: `sudo bash IC-7300_DYE_Controller.run --headless`.

Consulta la [guida completa](docs/INSTALLAZIONE.md) e le [schermate reali](docs/SCHERMATE.md).

## Struttura dei file

| Percorso | Contenuto |
|---|---|
| app/ | Moduli Python, web server, interfacce touch e decodifica |
| bin/ | Eseguibili e wrapper dei decoder |
| lib/ | Binari di supporto JS8Call per ARM |
| system/ | Configurazione display e servizi di rete |
| install.sh | Script di installazione del payload |
| tools/build_installer.py | Genera localmente l'installer da pubblicare su GitHub Releases |
| docs/ | Guida e screenshot |

## Dati e configurazione

Credenziali, chiavi API, log ADIF personali, cartoline e backup operativi non sono inclusi. Il dispositivo genera o acquisisce le proprie impostazioni alla configurazione iniziale. Il repository pubblico offre il download e il controllo aggiornamenti senza token GitHub.

L'installer include dipendenze e componenti di terze parti, soggetti alle rispettive licenze. La verifica del pacchetto non costituisce un collaudo di tutte le funzioni su ogni hardware.

## Licenza e riconoscimenti

Il codice originale IC-7300 DYE Controller è distribuito con [GNU GPLv3](LICENSE), copyright IZ1DYE. I componenti e le immagini di terzi mantengono le licenze rispettive. Consulta [fonti, autori e licenze](THIRD_PARTY_NOTICES.md) e lo stato della disponibilità dei sorgenti.
