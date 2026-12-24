# V1.1.9 · Sorgenti e licenze / Sources and licences

[Release V1.1.9](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.9) · [Codice del controller / Controller source](https://github.com/IZ1DYE/IC-7300-DYE-Controller/tree/v1.1.9) · [GPLv3](../LICENSE) · [Crediti / Credits](../THIRD_PARTY_NOTICES.md)

| File | SHA-256 |
| --- | --- |
| [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.9/IC-7300_DYE_Controller.run) | `b703aeb0a1876d078335e3d369e86dc3d2ef610a5d66d77af138c78065d5559c` |
| [Sorgenti decoder / Decoder sources](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.9/IC-7300_DYE_Controller_decoder_sources.zip) | `030dff2196127a6644c5f91271c522990d968fc9a221f898ec8b931be691ca38` |
| Archivio interno / Embedded payload | `6fd3373ab7b8d4c3630292eca68172bfe5f394b134c14f2634005033e8727fe0` |

## Italiano

Il pacchetto contiene 55 file. La V1.1.9 aggiorna il codice Python e l’interfaccia web del controller. I cinque eseguibili ARM, lo script di avvio JS8 e l’archivio geografico coincidono byte per byte con quelli della [V1.1.8](LICENSE-AUDIT-v1.1.8.md). I dettagli dei componenti e dei test di ricompilazione sono nella [verifica V1.1.6](LICENSE-AUDIT-v1.1.6.md). I risultati delle compilazioni precedenti si riferiscono agli stessi binari.

L’[archivio sorgenti](../sources/IC-7300_DYE_Controller_decoder_sources.zip) include già la [versione corretta di ldpc.c](../sources/v1.1.6-ft8-ldpc.c) nella cartella `ft8-lib/ft8`. Il file `BUILD.md` indica il percorso originale di MSK144 e l’opzione `-O0` per i due programmi di supporto JS8. Le librerie restano compilate in modalità Release. L’installer comprende anche i [riconoscimenti WSJT-X e JS8Call](../licenses/wsjtx-js8call-acknowledgements.txt) e la [licenza CRC++](../licenses/crcpp-BSD-3-Clause.txt).

Il recupero delle foto dal Callbook e dalle biografie QRZ usa la libreria standard di Python e Pillow, già previsto per le immagini. Non introduce nuove dipendenze. Il pacchetto non contiene account o foto personali. Per i codici QR sul touch l’installazione con display richiede [libqrencode4](https://packages.debian.org/trixie/libqrencode4) al gestore pacchetti di sistema. La libreria resta esterna all’installer.

Due build locali hanno prodotto lo stesso SHA-256. I 63 test sono passati su Windows e sul contenuto estratto in Ubuntu x86-64. In Ubuntu abbiamo verificato l’installer con `--verify` e simulato il passaggio dalla V1.1.8, il ripristino e un secondo aggiornamento. I 40 file installati corrispondevano alla versione attesa a ogni passaggio. La configurazione QRZ di prova è rimasta intatta. La simulazione esclude l’installazione fisica su ARM e le prove in aria. Lo ZIP dei sorgenti decoder è identico a quello della V1.1.8.

Restano aperte le verifiche documentate per il file geografico `names.json`, le singole attribuzioni delle librerie statiche e la riproducibilità esatta del pacchetto JS8 di distribuzione. L’installer scarica il driver TFT35A dal fornitore quando necessario.

## English

The installer contains 55 files. V1.1.9 updates the controller’s Python code and web interface. All five ARM executables, the JS8 launcher and the geographic archive match the [V1.1.8 payload](LICENSE-AUDIT-v1.1.8.md) byte for byte. The [V1.1.6 inventory and rebuild tests](LICENSE-AUDIT-v1.1.6.md) document these same binaries.

The [source archive](../sources/IC-7300_DYE_Controller_decoder_sources.zip) already includes the [matching ldpc.c](../sources/v1.1.6-ft8-ldpc.c) in `ft8-lib/ft8`. Its `BUILD.md` gives the original MSK144 path and the `-O0` flag for the two JS8 helpers. The libraries still use the Release configuration. The installer also includes the [WSJT-X and JS8Call acknowledgements](../licenses/wsjtx-js8call-acknowledgements.txt) and the [CRC++ notice](../licenses/crcpp-BSD-3-Clause.txt).

Photo lookup from the QRZ Callbook and biographies uses the Python standard library and the existing Pillow image library. It adds no dependencies. The package includes no account settings or personal pictures. Display installations request [libqrencode4](https://packages.debian.org/trixie/libqrencode4) from the system package manager to render QR codes. The library remains outside the installer.

Two local builds produced the same SHA-256. All 63 tests passed on Windows and on the extracted files under Ubuntu x86-64. We ran `--verify` on Ubuntu and simulated an upgrade from V1.1.8, rollback and a second upgrade. All 40 installed files matched the expected version at each step. The test QRZ configuration was preserved. The simulation excludes physical ARM installation and on-air tests. The decoder source ZIP matches the V1.1.8 archive byte for byte.

Open items from the earlier review include the geographic file `names.json`, individual static library notices and exact reproducibility of the distribution’s JS8 package. The installer obtains the TFT35A driver from its vendor when needed.
