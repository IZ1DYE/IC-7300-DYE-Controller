# Third-party components and credits / Componenti esterni e crediti

IC-7300 DYE Controller is an independent amateur-radio project by IZ1DYE. The original controller code is intended for distribution under GNU GPLv3. Third-party components and media retain their respective copyrights and licences.

IC-7300 DYE Controller è un progetto radioamatoriale indipendente di IZ1DYE. Il codice originale del controller è destinato alla distribuzione con licenza GNU GPLv3. I componenti e le immagini di terzi mantengono le rispettive licenze e attribuzioni.

| Component | Origin and licence | Use in this project |
|---|---|---|
| WSJT-X | [WSJT Development Group](https://wsjtx.github.io/wsjtx/), GPLv3 | FT8, FT4, WSPR and MSK144; system executables are installed through Raspberry Pi OS packages. The MSK144 decoder also incorporates WSJT-X code. |
| MSK144 Stream Decoder | [Alexander Sholokhov, RA9YER](https://github.com/alexander-sholohov/msk144decoder). MIT for individual upstream files, GPLv3 for the compiled decoder | `bin/msk144decoder` |
| JS8Call | [Jordan Sherer, KN4CRD and contributors](https://github.com/js8call/js8call), GPLv3 | JS8 decoder and message encoding/decoding helpers |
| JS8Call Console Decoder | [UberSDR JS8Call fork](https://github.com/madpsy/ubersdr-js8call), GPLv3 | Modified console implementation used for JS8 reception and message utilities |
| FT8 library | [Kārlis Goba, YL3JG](https://github.com/kgoba/ft8_lib), MIT | FT8 preview executable |
| KISS FFT | [Mark Borgerding](https://github.com/mborgerding/kissfft), BSD-3-Clause | FFT code used by the FT8 library |
| Amateur Radio Country Files | [Jim Reisert, AD1C](https://www.country-files.com/); permission and copyright notice embedded with the dataset | `app/FT8-geografia.zip`, DXCC/prefix data |
| Flags | [Flagpedia](https://flagpedia.net/download), public domain | Country flag images in `app/FT8-geografia.zip` |
| Langhe photograph | [Helge Høifødt, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:View_of_Langhe_from_La_Morra.JPG), [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | Cropped/adapted photograph in the simulated SSTV postcard. The photograph adaptation retains CC BY-SA 3.0. |
| TFT35A display overlay | [LCD-show vendor revision 8cb161e](https://github.com/goodtft/LCD-show/blob/8cb161e14073db9073bb1076cf86d61b8b55ed30/usr/tft35a-overlay.dtb) | Downloaded directly on a new installation if an overlay is absent, with SHA-256 verification. The existing overlay is preserved. The vendor revision has equivalent device-tree hardware properties to the previous overlay; fresh Kuman hardware testing remains pending. |

The system installs additional dependencies from Raspberry Pi OS repositories, including Hamlib, Dire Wolf, Python, GTK and WebKit. Their distribution packages contain their respective notices and licensing information.

## External services / Servizi esterni

The project interfaces with [Reverse Beacon Network](https://www.reversebeacon.net/), [DX Summit](https://www.dxsummit.fi/), [DXSpider](https://www.dxspider.co.uk/), [Marconi Club](https://www.marconiclub.it/), [QRZ Logbook](https://www.qrz.com/) and [eQSL](https://www.eqsl.cc/). Service names and data belong to their respective providers. Access is subject to their own terms and account requirements.

## Source distribution status / Stato dei sorgenti

The [release downloads](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases) include the corresponding-source companion with the recovered decoder sources, Debian JS8Call source package, derivative helper code, licence texts and build instructions. A complete repeat build of the decoders is pending. The vendor overlay is obtained directly from its provider.
