# V1.1.8 · Sorgenti e licenze / Sources and licences

[Release V1.1.8](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.8) · [Codice del controller / Controller source](https://github.com/IZ1DYE/IC-7300-DYE-Controller/tree/v1.1.8) · [GPLv3](../LICENSE) · [Crediti / Credits](../THIRD_PARTY_NOTICES.md)

| File | SHA-256 |
| --- | --- |
| [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.8/IC-7300_DYE_Controller.run) | `7939059ba4e59b0752e4b4e7841305536bb21375c163df68d6de9d488cb9624c` |
| [Sorgenti decoder / Decoder sources](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.8/IC-7300_DYE_Controller_decoder_sources.zip) | `030dff2196127a6644c5f91271c522990d968fc9a221f898ec8b931be691ca38` |
| Archivio interno / Embedded payload | `5731b120e027e16906d155f63489beaaed9bb5e423ad5c970f7be62773651722` |

## Italiano

Il pacchetto contiene 55 file. La V1.1.8 aggiorna il codice Python e l’interfaccia web del controller. I cinque eseguibili ARM, lo script di avvio JS8 e l’archivio geografico coincidono byte per byte con quelli della [V1.1.7](LICENSE-AUDIT-v1.1.7.md). I dettagli dei componenti e dei test di ricompilazione sono nella [verifica V1.1.6](LICENSE-AUDIT-v1.1.6.md). I risultati delle compilazioni precedenti si riferiscono agli stessi binari.

L’[archivio sorgenti](../sources/IC-7300_DYE_Controller_decoder_sources.zip) include già la [versione corretta di ldpc.c](../sources/v1.1.6-ft8-ldpc.c) nella cartella `ft8-lib/ft8`. Il file `BUILD.md` indica il percorso originale di MSK144 e l’opzione `-O0` per i due programmi di supporto JS8. Le librerie restano compilate in modalità Release. L’installer comprende anche i [riconoscimenti WSJT-X e JS8Call](../licenses/wsjtx-js8call-acknowledgements.txt) e la [licenza CRC++](../licenses/crcpp-BSD-3-Clause.txt).

I due nuovi moduli Python gestiscono la configurazione e le richieste QRZ XML. Il pacchetto non contiene account o foto personali. Per i codici QR sul touch l’installazione con display richiede [libqrencode4](https://packages.debian.org/trixie/libqrencode4) al gestore pacchetti di sistema. La libreria resta esterna all’installer.

Due build locali hanno prodotto lo stesso SHA-256. La verifica `--verify`, i 52 test sul contenuto estratto e la simulazione di aggiornamento e ripristino sono passati su Ubuntu x86-64. La verifica esclude l’installazione fisica su ARM e le prove in aria. Lo ZIP dei sorgenti decoder è identico a quello della V1.1.7.

Restano aperte le verifiche documentate per il file geografico `names.json`, le singole attribuzioni delle librerie statiche e la riproducibilità esatta del pacchetto JS8 di distribuzione. L’installer scarica il driver TFT35A dal fornitore quando necessario.

## English

The installer contains 55 files. V1.1.8 updates the controller’s Python code and web interface. All five ARM executables, the JS8 launcher and the geographic archive match the [V1.1.7 payload](LICENSE-AUDIT-v1.1.7.md) byte for byte. The [V1.1.6 inventory and rebuild tests](LICENSE-AUDIT-v1.1.6.md) document these same binaries.

The [source archive](../sources/IC-7300_DYE_Controller_decoder_sources.zip) already includes the [matching ldpc.c](../sources/v1.1.6-ft8-ldpc.c) in `ft8-lib/ft8`. Its `BUILD.md` gives the original MSK144 path and the `-O0` flag for the two JS8 helpers. The libraries still use the Release configuration. The installer also includes the [WSJT-X and JS8Call acknowledgements](../licenses/wsjtx-js8call-acknowledgements.txt) and the [CRC++ notice](../licenses/crcpp-BSD-3-Clause.txt).

The two new Python modules handle the settings panel and QRZ XML lookups. The package includes no account settings or personal pictures. Display installations request [libqrencode4](https://packages.debian.org/trixie/libqrencode4) from the system package manager to render QR codes. The library remains outside the installer.

Two local builds produced the same SHA-256. The `--verify` check, 52 tests on the extracted files and a simulated update and rollback passed on Ubuntu x86-64. This check excludes physical ARM installation and on-air tests. The decoder source ZIP matches the V1.1.7 archive byte for byte.

Open items from the earlier review include the geographic file `names.json`, individual static library notices and exact reproducibility of the distribution’s JS8 package. The installer obtains the TFT35A driver from its vendor when needed.
