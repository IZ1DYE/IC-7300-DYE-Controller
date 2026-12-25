# V1.2.0 · Sorgenti e licenze / Sources and licences

[Release V1.2.0](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.2.0) · [Codice del controller / Controller source](https://github.com/IZ1DYE/IC-7300-DYE-Controller/tree/v1.2.0) · [GPLv3](../LICENSE) · [Crediti / Credits](../THIRD_PARTY_NOTICES.md)

| File | SHA-256 |
| --- | --- |
| [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.2.0/IC-7300_DYE_Controller.run) | `d2b6e568c95f2fe8186460ceadcf1676fc11e3e89f8e453f1e698aa63b99107d` |
| [Sorgenti decoder / Decoder sources](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.2.0/IC-7300_DYE_Controller_decoder_sources.zip) | `030dff2196127a6644c5f91271c522990d968fc9a221f898ec8b931be691ca38` |
| Archivio interno / Embedded payload | `3c44361e09e603e84a8abfc3359426c09d24ef2e3217686657c3da4e1902c5b6` |

## Italiano

Il pacchetto contiene 56 file. La V1.2.0 aggiunge il modulo Python `app/ic7300_rbn.py` e aggiorna le interfacce web e touch. I cinque eseguibili ARM, lo script di avvio JS8 e l’archivio geografico coincidono byte per byte con quelli della [V1.1.9](LICENSE-AUDIT-v1.1.9.md). I dettagli dei componenti e dei test di ricompilazione sono nella [verifica V1.1.6](LICENSE-AUDIT-v1.1.6.md). I risultati delle compilazioni precedenti si riferiscono agli stessi binari.

L’[archivio sorgenti](../sources/IC-7300_DYE_Controller_decoder_sources.zip) include già la [versione corretta di ldpc.c](../sources/v1.1.6-ft8-ldpc.c) nella cartella `ft8-lib/ft8`. Il file `BUILD.md` indica il percorso originale di MSK144 e l’opzione `-O0` per i due programmi di supporto JS8. Le librerie restano compilate in modalità Release. L’installer comprende anche i [riconoscimenti WSJT-X e JS8Call](../licenses/wsjtx-js8call-acknowledgements.txt) e la [licenza CRC++](../licenses/crcpp-BSD-3-Clause.txt).

Il [mappamondo RBN](RBN.md) usa i dati geografici già inclusi, Pillow sul display e Canvas nel browser. I rapporti provengono dalla [Reverse Beacon Network](https://www.reversebeacon.net/) via Internet. Le schermate di esempio della V1.2.0 mostrano dati simulati. Lo storico personale rimane sul dispositivo.

Il recupero delle foto dal Callbook e dalle biografie QRZ usa la libreria standard di Python e Pillow, già previsto per le immagini. Non introduce nuove dipendenze. Il pacchetto non contiene account o foto personali. Per i codici QR sul touch l’installazione con display richiede [libqrencode4](https://packages.debian.org/trixie/libqrencode4) al gestore pacchetti di sistema. La libreria resta esterna all’installer.

Due compilazioni locali hanno prodotto lo stesso SHA-256. Tutti i 73 test sono passati su Windows e sul contenuto estratto in Ubuntu x86-64. In Ubuntu abbiamo eseguito `--verify` e simulato l’aggiornamento dalla V1.1.9, il ripristino e un secondo aggiornamento. Sono stati confrontati i 41 file installati nella V1.2.0 e i 40 della versione precedente. La configurazione QRZ e lo storico RBN di prova sono rimasti intatti. La prova della rotazione e dello zoom ha usato il browser Chrome e il rendering locale del pannello 1024 × 600. Lo zoom attende la verifica sul display fisico. Lo ZIP dei sorgenti decoder è identico a quello della V1.1.9.

Restano aperte le verifiche documentate per il file geografico `names.json`, le singole attribuzioni delle librerie statiche e la riproducibilità esatta del pacchetto JS8 di distribuzione. L’installer scarica il driver TFT35A dal fornitore quando necessario.

## English

The installer contains 56 files. V1.2.0 adds the Python module `app/ic7300_rbn.py` and updates the web and touchscreen interfaces. All five ARM executables, the JS8 launcher and the geographic archive match the [V1.1.9 payload](LICENSE-AUDIT-v1.1.9.md) byte for byte. The [V1.1.6 inventory and rebuild tests](LICENSE-AUDIT-v1.1.6.md) document these same binaries.

The [source archive](../sources/IC-7300_DYE_Controller_decoder_sources.zip) already includes the [matching ldpc.c](../sources/v1.1.6-ft8-ldpc.c) in `ft8-lib/ft8`. Its `BUILD.md` gives the original MSK144 path and the `-O0` flag for the two JS8 helpers. The libraries still use the Release configuration. The installer also includes the [WSJT-X and JS8Call acknowledgements](../licenses/wsjtx-js8call-acknowledgements.txt) and the [CRC++ notice](../licenses/crcpp-BSD-3-Clause.txt).

The [RBN globe](RBN.en.md) uses the existing geographic data, Pillow on the display and Canvas in the browser. Reports come from the [Reverse Beacon Network](https://www.reversebeacon.net/) over the internet. The V1.2.0 examples show simulated reports. Personal history stays on the device.

Photo lookup from the QRZ Callbook and biographies uses the Python standard library and the existing Pillow image library. It adds no dependencies. The package includes no account settings or personal pictures. Display installations request [libqrencode4](https://packages.debian.org/trixie/libqrencode4) from the system package manager to render QR codes. The library remains outside the installer.

Two local builds produced the same SHA-256. All 73 tests passed on Windows and on the extracted files under Ubuntu x86-64. On Ubuntu we ran `--verify` and simulated an upgrade from V1.1.9, a rollback and a second upgrade. We compared the 41 installed files in V1.2.0 and the 40 in the previous release. The sample QRZ configuration and RBN history were preserved. We tested rotation and zoom in Chrome and on the locally rendered 1024 × 600 panel. Physical touchscreen verification of zoom is pending. The decoder source ZIP is identical to V1.1.9.

Open items from the earlier review include the geographic file `names.json`, individual static library notices and exact reproducibility of the distribution’s JS8 package. The installer obtains the TFT35A driver from its vendor when needed.
