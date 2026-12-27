# MARINE RX sul DYE Controller

Ricevitore sperimentale per appassionati. Non usare per la sicurezza della navigazione, le emergenze o il servizio di guardia.

[Menu Modo sul touch da 3,5″](screenshots/modo-130-it.png)

## Come ascoltare

1. Tocca il modo corrente sul touch o sul web. Nel menu **Modo**, sotto **MARINE RX**, scegli **NAVTEX**, **DSC** o **WXFAX**. La scheda si apre senza spostare il VFO. Sul web resta disponibile anche l’indirizzo `/marine`.
2. Scegli un canale. Trascina il globo per ruotarlo e usa **+** e **−** per lo zoom. Sul web puoi usare anche la rotellina. I punti rappresentano siti indicativi di un elenco parziale.
3. Premi **Avvia RX**. Il controller verifica la ricezione, memorizza sintonia, modo e filtro, poi imposta USB e FIL1. Il controller applica automaticamente lo scostamento necessario per il modo selezionato. Il livello in dBFS misura l’audio digitale. Se cambi canale, premi nuovamente **Avvia RX** per applicarlo.
4. Usa **Stop · ripristina VFO** prima di passare a un’altra funzione o spegnere il controller. Se hai cambiato la sintonia direttamente sulla radio, il controller conserva la tua scelta. **X** chiude il pannello e lascia attiva la ricezione. In caso di interruzione dell’alimentazione verifica la sintonia sulla radio.

| Modo | Cosa aspettarsi |
| --- | --- |
| NAVTEX | Attendi l’inizio del bollettino `ZCZC`. Il decoder segnala i messaggi incompleti se manca `NNNN`. Le lettere di stazione si ripetono in regioni diverse. Gli orari sono indicativi e in UTC. Il conto alla rovescia segue il canale selezionato e l’orologio del Raspberry. Il globo consente di esplorare i siti senza filtrare i segnali. |
| DSC | Il pannello mostra soltanto messaggi con ECC valido. Il globo può identificare l’origine o il destinatario se conosce l’MMSI costiero. Il punto indica la stazione di terra. La posizione della nave non si deduce dal destinatario. |
| WXFAX | 120 linee al minuto, IOC 576. Attendi l’avvio e la fase per allineare la carta oppure premi **Inizia a metà carta** per una ricezione parziale. Dopo l’aggancio, il pulsante si disattiva per evitare di azzerare le righe. Alla fine e dopo **Stop**, web e touch mantengono la carta fino all’arrivo delle prime righe della successiva. Salva il PNG dal web prima di riavviare il controller. |

**NAVTEX** mostra la prossima fascia prevista per avvisi o meteo e, nei dieci minuti successivi all’inizio di una fascia, anche quella attuale. Le stazioni possono inviare osservazioni fuori orario. Se per il canale scelto manca un calendario verificato, rimane disponibile l’indicatore di aggancio. Il giallo indica che il decoder aspetta l’audio o cerca il messaggio. Il verde richiede un’intestazione ZCZC e simboli ripetuti coerenti. La barra dBFS indica il livello audio. Quando più stazioni condividono lo stesso codice, il testo può suggerire l’origine del bollettino. L’orario da solo non identifica l’emittente.

Il pannello usa il flusso audio RX mono già disponibile sul Raspberry. La memoria contiene al massimo 50 messaggi e l’ultima carta. I testi possono essere recuperati dopo un rapido riavvio del servizio sul Raspberry. Non esiste un archivio permanente. Le funzioni di trasmissione del controller sono bloccate durante l’ascolto marittimo. Il PTT fisico della radio rimane indipendente.

## English

[Mode menu on the 3.5″ touchscreen](screenshots/modo-130-en.png)

**MARINE RX** is an experimental listening tool. Do not rely on it for distress watchkeeping or navigation.

On the touchscreen or on the web, tap the current mode. Under **Mode → MARINE RX**, choose **NAVTEX**, **DSC** or **WXFAX**. The web panel is also available at `/marine`. Both interfaces share one receiver. Choose a service and channel, or drag and zoom the globe and select a coastal station. Browsing does not tune the radio. **Start RX** saves the current tuning, mode and filter, selects USB FIL1 and applies the offset for the selected mode. Press **Start RX** to apply a different channel. The meter shows digital audio level in dBFS.

- **NAVTEX** waits for the scheduled bulletin. Missing `NNNN` marks a partial message. Station letters are regional. The web schedule shows selected weather broadcasts in UTC.
- **DSC** displays calls with a valid ECC on the selected channel. If a coastal MMSI is known, the globe identifies its role in the call. A destination marker does not locate the calling ship.
- **NAVTEX timing and sync** follow the selected channel and the Raspberry Pi UTC clock. Scheduled warnings and weather windows are indicative. Unscheduled reports can arrive at any time. When several stations share a code, the message may suggest its likely source. Green requires a ZCZC header and matching repeated symbols. Audio level alone is insufficient. If the selected channel has no verified schedule, the sync indicator remains available.
- **WXFAX** uses 120 LPM and IOC 576. Wait for automatic synchronization or use **Join chart in progress**. Once reception starts, the join button is disabled to protect the current chart. Both displays retain the chart at the end of reception and after **Stop**, until the next chart starts drawing. Save the PNG from the web before restarting the controller.

**Stop · restore VFO** restores tuning unless you changed it on the radio. **X** closes the view only. Stop reception before shutting down. After a power interruption check tuning on the radio. The controller blocks its own transmit controls while listening. The physical PTT remains independent. The directory is partial and site coordinates are approximate.

## Verifica offline / Offline checks

Run `python3 tests/test_marine_rx.py -v` from the repository root with NumPy and Pillow. Touch tests use the Raspberry’s DejaVu Sans fonts. Test signals stay in memory and the simulated radio only accepts receive tuning commands.

## Riferimenti / References

- [UK Maritime and Coastguard Agency, tables 6–7](https://www.gov.uk/government/publications/advice-note-1033-maritime-safety-information-msi-leaflet/advice-note-1033-maritime-safety-information-msi-leaflet) · [Salvamento Marítimo, España](https://www.salvamentomaritimo.es/mejora-tu-seguridad/control-y-servicios-en-la-mar/navtex-y-avisos-a-navegantes)
- [IMO NAVTEX Manual](https://wwwcdn.imo.org/localresources/en/OurWork/Safety/Documents/Documents%20relevant%20to%20GMDSS/MSC.1-Circ.1403-Rev.2.pdf) · [Istituto Idrografico della Marina](https://www.marina.difesa.it/noi-siamo-la-marina/pilastro-logistico/scientifici/idrografico/Documents/idrografico/2026/riepilogativi/Riepilogativo%20RDS%20II%2025-2026.pdf#page=6)
- [ITU-R M.493](https://www.itu.int/rec/R-REC-M.493/en) · [ITU coast stations](https://mmsapp.itu.int/mmsapp/CoastStation/list) · [USCG](https://navcen.uscg.gov/dsc-testing) · [AMSA](https://www.amsa.gov.au/safety-navigation/navigation-systems/global-maritime-distress-and-safety-system)
- [NOAA Worldwide Marine Radiofacsimile Broadcast Schedules](https://www.weather.gov/media/marine/rfax.pdf)
- [Natural Earth 1:110m land, public domain](https://www.naturalearthdata.com/downloads/110m-physical-vectors/110m-land/) · [NAVTEX example recordings](https://github.com/fventuri/navtex/tree/master/examples)
- [Archived weatherfax recordings for decoder tests](https://www.2bsailing.ca/info/Weatherfax_and_shortwave_radio.php)
