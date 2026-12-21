# V1.1.6 licence and source review / Verifica licenze e sorgenti

This inventory documents the distributed V1.1.6 artifacts and the evidence reviewed. It is a technical compliance review, with the remaining checks identified below. / Inventario tecnico dei file distribuiti nella V1.1.6 e delle verifiche ancora da completare.

## Release artifacts / File della release

The local release files match the SHA-256 values published with [V1.1.6](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.6). The embedded payload was extracted and its SHA-256 also matches the installer header.

| Artifact | SHA-256 |
| --- | --- |
| [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.6/IC-7300_DYE_Controller.run) | `d3069908d11289620ae07225eb92a6dd60f8857c13acf6c81d9eef41fc535a2e` |
| [Decoder source companion](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.6/IC-7300_DYE_Controller_decoder_sources.zip) | `c6927d90f5b2b7db87f0b471769be417e3058282c6362ad81d6a867d49db0290` |
| Embedded gzip payload | `11093d65c3c5e95556a93121e0ee88c8ed9e5e6b37f9a5ac2dea6c2cc1ef3d50` |

## Distributed components / Componenti distribuiti

| Installed component or data | Applicable licence or notice | Source or evidence |
| --- | --- | --- |
| Controller Python modules, JS8 RX wrapper, system scripts and installer | GNU GPLv3 for original controller code | [V1.1.6 tree](https://github.com/IZ1DYE/IC-7300-DYE-Controller/tree/v1.1.6), [licence](../LICENSE) |
| `bin/ic7300-ft8-preview` | MIT, bundled KISS FFT BSD-3-Clause | `ft8-lib/` in the companion, [FT8 library](https://github.com/kgoba/ft8_lib), [KISS FFT](https://github.com/mborgerding/kissfft) |
| `bin/msk144decoder` | GPLv3 for the combined binary; MIT for individual upstream files as stated by its author | `msk144decoder/` and `deps/wsjtx/` in the companion, [upstream](https://github.com/alexander-sholohov/msk144decoder) |
| `lib/ic7300-js8/js8` | GPL-3-or-later, with file-specific notices | Debian package `js8call_2.2.0+ds-5+b2_armhf.deb`; `.dsc`, original and Debian patch archives in `debian-js8call/`; [Debian copyright](https://sources.debian.org/src/js8call/2.2.0%2Bds-5/debian/copyright/) |
| `lib/ic7300-js8/pack-tx` and `unpack-multi` | GPLv3 for combined helpers | `js8-helpers/` and `js8-console/`; [JS8Call](https://github.com/js8call/js8call) and [UberSDR fork](https://github.com/madpsy/ubersdr-js8call) |
| JS8 console vendor sources | Eigen 3.4.0 MPL-2.0 and individual file notices, CRC++ 1.2.0.0 BSD-3-Clause, SQLite public domain | Original headers in `js8-console/vendor/`; [additional notices](../THIRD_PARTY_NOTICES.md) |
| `app/FT8-geografia.zip` | Country-file permission notice, flag images public domain | `cty.dat_copyright.txt` and `flags-source.txt` embedded in ZIP; [AD1C Country Files](https://www.country-files.com/), [Flagpedia](https://flagpedia.net/download/images) |
| TFT35A display overlay | Vendor licensing requires further verification for redistribution | No overlay binary in V1.1.6 payload. Installer downloads the pinned vendor revision, subject to supplier terms. |
| System dependencies | Individual package licences | Installed from Raspberry Pi OS via APT; copyright records reside in `/usr/share/doc/<package>/copyright`. This includes WSJT-X, Hamlib, Dire Wolf, Python, GTK, WebKit and their runtime libraries. |
| SSTV example photograph | CC BY-SA 3.0 | [Helge Høifødt, original photo](https://commons.wikimedia.org/wiki/File:View_of_Langhe_from_La_Morra.JPG). Cropped/adapted photo remains under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). |

The full decoder build instructions are in `BUILD.md` inside the companion ZIP. Original upstream notices are retained in the recovered trees. The [WSJT-X and JS8Call acknowledgement](../licenses/wsjtx-js8call-acknowledgements.txt) and [CRC++ notice](../licenses/crcpp-BSD-3-Clause.txt) are also available directly in the repository. See [Third-party notices](../THIRD_PARTY_NOTICES.md) for all listed credits and external services.

## Remaining verification / Verifiche da completare

- GPLv3 section 6 requires corresponding source for covered object code. The recovered FT8, MSK144 and custom JS8 sources and build instructions exist, but a full clean ARM build and comparison of the generated binaries has not been completed. The archive alone does not establish exact source correspondence.
- The Debian JS8Call source version and packaging are identified in the companion. Validate the installed binary against the corresponding Debian build and document the link dependencies of each executable, including any statically incorporated third-party code.
- Preserve the file-specific notices of every bundled third-party source file. The supplementary notices in this repository should be included in the next installer build. The existing V1.1.6 artifact hashes are unchanged.
- Verify the provenance and permission of `names.json` in the geographic archive, and verify the rights of the exact TFT35A vendor overlay before any future redistribution.
- External data and trademarks remain subject to the providers' terms. The repository and presentations identify an independent amateur-radio project; the software licence does not grant rights to third-party marks or service data.

The technical review does not certify complete legal compliance. / La verifica tecnica non certifica la conformità legale complessiva.
