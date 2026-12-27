# Third-party components and credits / Componenti esterni e crediti

IC-7300 DYE Controller is an independent amateur-radio project by IZ1DYE. The original controller code is intended for distribution under GNU GPLv3. Third-party components and media retain their respective copyrights and licences.

IC-7300 DYE Controller è un progetto radioamatoriale indipendente di IZ1DYE. Il codice originale del controller è destinato alla distribuzione con licenza GNU GPLv3. I componenti e le immagini di terzi mantengono le rispettive licenze e attribuzioni.

| Component | Origin and licence | Use in this project |
|---|---|---|
| WSJT-X | [WSJT Development Group](https://wsjtx.github.io/wsjtx/), GPLv3 | FT8, FT4, WSPR and MSK144; system executables are installed through Raspberry Pi OS packages. The MSK144 decoder also incorporates WSJT-X code. |
| MSK144 Stream Decoder | [Alexander Sholokhov, RA9YER](https://github.com/alexander-sholohov/msk144decoder). MIT for individual upstream files, GPLv3 for the compiled decoder | `bin/msk144decoder` |
| JS8Call | [Jordan Sherer, KN4CRD and contributors](https://github.com/js8call/js8call), GPLv3 | JS8 decoder and message encoding/decoding helpers |
| JS8Call Console Decoder | [UberSDR JS8Call fork](https://github.com/madpsy/ubersdr-js8call), GPLv3 | Modified console implementation used for JS8 reception and message utilities |
| Eigen 3.4.0 | [Eigen project](https://eigen.tuxfamily.org/), MPL-2.0 with additional file-specific notices | Headers vendored in the recovered JS8 console source tree; see the [MPL text](https://www.mozilla.org/MPL/2.0/) and original header notices. |
| CRC++ 1.2.0.0 | [Daniel Bahr](https://github.com/d-bahr/CRCpp), BSD-3-Clause | Vendored JS8 console header; its original notice is reproduced in `licenses/crcpp-BSD-3-Clause.txt`. |
| SQLite | [SQLite authors](https://sqlite.org/copyright.html), public domain | Vendored JS8 console amalgamation; original source notices are retained. |
| FT8 library | [Kārlis Goba, YL3JG](https://github.com/kgoba/ft8_lib), MIT | FT8 preview executable |
| KISS FFT | [Mark Borgerding](https://github.com/mborgerding/kissfft), BSD-3-Clause | FFT code used by the FT8 library |
| Amateur Radio Country Files | [Jim Reisert, AD1C](https://www.country-files.com/); permission and copyright notice embedded with the dataset | `app/FT8-geografia.zip`, DXCC/prefix data |
| Flags | [Flagpedia](https://flagpedia.net/download), public domain | Country flag images in `app/FT8-geografia.zip` |
| Langhe photograph | [Helge Høifødt, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:View_of_Langhe_from_La_Morra.JPG), [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | Cropped/adapted photograph in the simulated SSTV postcard. The photograph adaptation retains CC BY-SA 3.0. |
| Physical prototype photograph | IZ1DYE Michele, author-provided photograph | `docs/screenshots/physical-touch-cw-rbn-v1.0.jpg`, cropped from the original and published with the author's permission. |
| TFT35A display overlay | [LCD-show vendor revision 8cb161e](https://github.com/goodtft/LCD-show/blob/8cb161e14073db9073bb1076cf86d61b8b55ed30/usr/tft35a-overlay.dtb) | Downloaded directly on a new installation if an overlay is absent, with SHA-256 verification. The existing overlay is preserved. The vendor revision has equivalent device-tree hardware properties to the previous overlay; fresh Kuman hardware testing remains pending. |

The system installs additional dependencies from Raspberry Pi OS repositories, including Hamlib, Dire Wolf, Python, GTK and WebKit. These packages are downloaded by APT rather than bundled in the `.run` file. Their distribution packages contain their respective notices and licensing information in `/usr/share/doc/<package>/copyright`.

## External services / Servizi esterni

The project interfaces with [Reverse Beacon Network](https://www.reversebeacon.net/), [DX Summit](https://www.dxsummit.fi/), [DXSpider](https://www.dxspider.co.uk/), [Marconi Club](https://www.marconiclub.it/), [QRZ Logbook](https://www.qrz.com/) and [eQSL](https://www.eqsl.cc/). Service names and data belong to their respective providers. Access is subject to their own terms and account requirements.

Icom, Raspberry Pi, QRZ, eQSL and PayPal names and marks identify their respective products or services. The controller is independent and has no implied sponsorship, endorsement or affiliation. The README uses PayPal's externally hosted mark to identify the voluntary payment link; the mark is not part of the controller's GPL licence.

## WSJT-X and JS8Call acknowledgements / Riconoscimenti

The original WSJT-X and JS8Call copyright notices from the distributed Debian JS8Call source are reproduced in [the accompanying notice](licenses/wsjtx-js8call-acknowledgements.txt). The upstream development groups and authors retain their rights.

## Source distribution status / Stato dei sorgenti

The [V1.2.2 decoder source archive](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.2.2/IC-7300_DYE_Controller_decoder_sources.zip) includes the matching FT8 LDPC source and corrected JS8 helper build flags. The ARM executables are unchanged. See the [V1.2.2 file inventory](docs/LICENSE-AUDIT-v1.2.2.md).

L’archivio della V1.2.2 include il sorgente LDPC corrispondente al decoder FT8 e le istruzioni aggiornate per compilare i due programmi di supporto JS8. Gli eseguibili ARM sono invariati.

The [release downloads](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases) include the decoder source companion, Debian JS8Call source package, derivative helper code, licence texts and build instructions. The vendor overlay is obtained directly from its provider.

For V1.1.6, see the [release-specific inventory and source mapping](docs/LICENSE-AUDIT-v1.1.6.md), including the exact downloadable source companion, the required FT8 corresponding-source correction, corrected build instructions, rebuild hashes, and outstanding verification items. FT8 preview, MSK144 and both custom JS8 helpers have been reproduced byte-for-byte. The distributed JS8 audio decoder matches the official Raspbian package; the independent source rebuilds pass the reference WAV comparisons, although their hashes differ from the official package.

## CW and QRZ profiles / Profili CW e QRZ

The Spotpear touchscreen uses [libqrencode4](https://packages.debian.org/trixie/libqrencode4) from the operating system to render QR codes. The installer requests the package through APT for display installations. No copy of this library, QRZ credentials, profile database or operator photos is bundled. See the [package copyright file](https://metadata.ftp-master.debian.org/changelogs/main/q/qrencode/trixie_copyright) for credits and licence terms.

Il touch Spotpear genera i codici QR tramite la libreria di sistema libqrencode4. L'installazione con display richiede il pacchetto tramite APT. L'installer non contiene la libreria, credenziali QRZ, archivi di profili o fotografie degli operatori. La figura con due QSO nella documentazione usa segnali simulati, nominativi di fantasia e avatar illustrati.

## DeepCW Narrow

The optional receiver uses the Narrow ONNX model, its metadata and the
streaming decoder from [e04/deepcw-engine](https://github.com/e04/deepcw-engine),
revision a0ec8524a6594ce563fe20bfad0f62eaf938e523. Copyright 2026 e04, MIT.
See [ic7300_deepcw_LICENSE.txt](app/ic7300_deepcw_LICENSE.txt).
ONNX Runtime is loaded separately, outside the audio capture process.

The installer includes the DeepCW model and metadata. It checks for an existing
ONNX Runtime and can fetch Debian trixie armhf packages separately. The filenames,
sizes and SHA-256 values are pinned in [the runtime helper](app/ic7300_deepcw_runtime.py).
The [Debian packages](https://packages.debian.org/trixie/python3-onnxruntime) retain
their individual copyright notices in the private runtime under `usr/share/doc`.
They are not bundled in the installer.

## MARINE RX

The embedded coastline is derived from [Natural Earth 1:110m land](https://www.naturalearthdata.com/downloads/110m-physical-vectors/110m-land/) (public domain).
The [receiver guide](docs/MARINE-RX.md) lists references for stations, schedules,
protocols and external test recordings. No test audio or received messages are bundled.
