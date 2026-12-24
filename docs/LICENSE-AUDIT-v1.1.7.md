# V1.1.7 · Sorgenti e licenze / Sources and licences

[Release V1.1.7](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.7) · [Codice del controller / Controller source](https://github.com/IZ1DYE/IC-7300-DYE-Controller/tree/v1.1.7) · [GPLv3](../LICENSE) · [Crediti / Credits](../THIRD_PARTY_NOTICES.md)

| File | SHA-256 |
| --- | --- |
| [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.7/IC-7300_DYE_Controller.run) | `219ba5e703c2de565a2f6c6e3424c4008158052bfe6c5d9356b55c9905859446` |
| [Sorgenti decoder / Decoder sources](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.7/IC-7300_DYE_Controller_decoder_sources.zip) | `030dff2196127a6644c5f91271c522990d968fc9a221f898ec8b931be691ca38` |
| Archivio interno / Embedded payload | `9c67cb479e236ddd26e6bf35c36fc9d875caf31e4115f0f43ed1d3720e3f1c42` |

## Italiano

Il pacchetto contiene 53 file. La V1.1.7 aggiorna il codice Python e l’interfaccia web del controller. I cinque eseguibili ARM, lo script di avvio JS8 e l’archivio geografico coincidono byte per byte con quelli della V1.1.6. I dettagli dei componenti e dei test di ricompilazione sono nella [verifica V1.1.6](LICENSE-AUDIT-v1.1.6.md). I risultati delle compilazioni precedenti si riferiscono agli stessi binari.

L’[archivio sorgenti](../sources/IC-7300_DYE_Controller_decoder_sources.zip) include già la [versione corretta di ldpc.c](../sources/v1.1.6-ft8-ldpc.c) nella cartella `ft8-lib/ft8`. Il file `BUILD.md` indica il percorso originale di MSK144 e l’opzione `-O0` per i due programmi di supporto JS8. Le librerie restano compilate in modalità Release. L’installer comprende anche i [riconoscimenti WSJT-X e JS8Call](../licenses/wsjtx-js8call-acknowledgements.txt) e la [licenza CRC++](../licenses/crcpp-BSD-3-Clause.txt).

Restano aperte le verifiche documentate per il file geografico `names.json`, le singole attribuzioni delle librerie statiche e la riproducibilità esatta del pacchetto JS8 di distribuzione. L’installer scarica il driver TFT35A dal fornitore quando necessario.

## English

The installer contains 53 files. V1.1.7 updates the controller’s Python code and web interface. All five ARM executables, the JS8 launcher and the geographic archive match the V1.1.6 payload byte for byte. The [V1.1.6 inventory and rebuild tests](LICENSE-AUDIT-v1.1.6.md) document these same binaries.

The [source archive](../sources/IC-7300_DYE_Controller_decoder_sources.zip) already includes the [matching ldpc.c](../sources/v1.1.6-ft8-ldpc.c) in `ft8-lib/ft8`. Its `BUILD.md` gives the original MSK144 path and the `-O0` flag for the two JS8 helpers. The libraries still use the Release configuration. The installer also includes the [WSJT-X and JS8Call acknowledgements](../licenses/wsjtx-js8call-acknowledgements.txt) and the [CRC++ notice](../licenses/crcpp-BSD-3-Clause.txt).

Open items from the earlier review include the geographic file `names.json`, individual static library notices and exact reproducibility of the distribution’s JS8 package. The installer obtains the TFT35A driver from its vendor when needed.
