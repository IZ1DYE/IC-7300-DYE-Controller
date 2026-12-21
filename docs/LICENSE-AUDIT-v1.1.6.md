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

## ARM rebuild verification / Verifica ricompilazione ARM

Native builds were completed on Raspberry Pi Zero 2 W running Raspberry Pi OS 13 Trixie, armhf, GCC and GFortran 14.2.0 (Raspbian 14.2.0-19+rpi1). The installed files on the test Pi were independently compared with those in the repository. No radio or transmission was involved.

| Component | Distributed SHA-256 | Rebuild evidence |
| --- | --- | --- |
| FT8 preview | `0b63e51e2c09573d3b17cc074274e470ac81c297005b92a055a4746811462006` | Exact byte-for-byte match after applying the corrected LDPC source below. |
| MSK144 | `da8a16a9b43b074053b0fd35b058137868d778e2c56f30c58160c75a1826a8b8` | Exact byte-for-byte match from the companion source, rebuilt at the original absolute path. |
| JS8 `js8` | `303ce0479ae8fe8f7a623ace577a7df1b6f9ae0a886024be2d6ee6f5068478d3` | Exact match with the official Raspbian `js8call_2.2.0+ds-5+b2_armhf.deb` executable. Both independent source builds completed and their output matched the original on all four reference WAVs; their binary hashes differ. |
| JS8 `pack-tx` | `e2e2aff8318d077868bcdfb4905f1d532f61d492e493adb0a146d04120b5ef1f` | Exact byte-for-byte match from the companion source; helper linked with `-O0` and original Fortran paths. |
| JS8 `unpack-multi` | `7bd2efac9ad910870d2d5e365dd7fe02b81fb4b3530d1449add0edbe69f1616a` | Exact byte-for-byte match from the companion source; helper linked with `-O0`. |

### FT8 corresponding source correction

The original companion ZIP included a later LDPC optimisation that is absent from the V1.1.6 executable. The exact [replacement LDPC source](../sources/v1.1.6-ft8-ldpc.c) is from the [upstream FT8 library revision](https://github.com/kgoba/ft8_lib/commit/cbc656c3757f1c19b5887e6d6008494b53654117), with the original [MIT licence](../sources/v1.1.6-ft8-ldpc-LICENSE.txt). Its SHA-256 is `43160c8b9512d1760347e4f3047f2e6fcac67a83bfe4815fbcf2a0fa76f91104`.

After extracting the original companion ZIP, replace `ft8-lib/ft8/ldpc.c` with this file, then run `make clean && make decode_ft8` in `ft8-lib`. The resulting executable matches the distributed FT8 preview SHA-256 exactly. The later optimisation remains available in the original archive. Both versions produced identical output on the two reference WAV files checked, including the sample that produced 14 decoder candidates.

### MSK144 build path

The original absolute path is `/home/ic7300/kuman-complete-stage/msk144decoder`. Extract the corresponding source tree there in a clean environment and use `cmake -S . -B build -DCMAKE_BUILD_TYPE=Release`, followed by `cmake --build build --target msk144decoder`. A different directory produces a distinct hash because Fortran bounds-check diagnostics embed absolute source paths. Rebuilding at the original path reproduces the release binary exactly.

### Distribution JS8 decoder rebuild

The executable extracted from the official Raspbian package is identical to the distributed binary. The exact Debian source package from the companion was extracted with `dpkg-source -x js8call_2.2.0+ds-5.dsc`. After applying the package's own Debian patches, the `js8` CMake target built successfully both with the default Debian flags and with `DEB_BUILD_MAINT_OPTIONS="hardening=+all optimize=-lto"` from `debian/rules`. The hardened build used `dh_auto_configure --builddirectory=obj-hardening -- -DBoost_INCLUDE_DIR=/usr/include -Dhamlib_LIBRARY_DIRS=/usr/lib`, `cmake --build obj-hardening --target js8` and `strip --strip-unneeded`.

- Default stripped build SHA-256: `d37a5870135b4a8851e7f17aa86efaab0001704ec4428f4253aaa74aca330ea5`.
- Hardened stripped build SHA-256: `788501a08e260a685cc246d94225ed09bdfa87e9c719e97b99441a05a67fd9ad`.
- Both produced identical standard output to the official binary on four saved reference WAVs (Slow, Normal, Fast and Turbo), each yielding one decoded frame. The original distribution build environment has not been reproduced byte-for-byte. This is a distinction between upstream package identity, source build success and reproducible binary output.

### Dynamic link dependencies

`readelf -d` on the files installed from V1.1.6 identified the following directly linked libraries (the normal ARM C runtime and ELF interpreter are omitted from this summary).

| Executable | Direct additional libraries |
| --- | --- |
| FT8 preview | `libm` |
| MSK144 | `libfftw3f`, `libcurl`, `libgfortran`, `libstdc++`, `libm`, `libgcc_s` |
| JS8 | `libQt5Core`, `libfftw3f_threads`, `libfftw3f`, `libgfortran`, `libstdc++`, `libm`, `libgomp`, `libgcc_s` |
| `pack-tx` | `libQt6Core`, `libgfortran`, `libstdc++`, `libgcc_s` |
| `unpack-multi` | `libQt6Core`, `libstdc++`, `libgcc_s` |

These dynamically linked runtime libraries are obtained through APT, with package licence metadata in `/usr/share/doc/<package>/copyright`. The statically linked decoder libraries remain covered by their respective source notices in the companion.

### Custom JS8 helpers: exact reproduction

The companion's `BUILD.md` gives `-O2` for linking the custom helpers. The original build used `-O0` for the two helper source files and `Release` for the static libraries. Build the console source with CMake in release mode as instructed, then use:

```bash
cd js8-console
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DWSJT_SKIP_MANPAGES=ON
cmake --build build --target js8_message wsjt_fort wsjt_qt -j1
g++ -std=gnu++20 -O0 -I. -Ibuild $(pkg-config --cflags Qt6Core Qt6Network) \
  ../js8-helpers/unpack.cpp -o unpack-multi \
  -Wl,--start-group build/libjs8_message.a build/libwsjt_fort.a build/libwsjt_qt.a -Wl,--end-group \
  $(pkg-config --libs Qt6Core Qt6Network fftw3f libcurl) -lfftw3f_threads -lopus -lzstd -latomic -lgfortran -pthread
```

The `unpack-multi` result is byte-identical. For `pack-tx`, the original Fortran diagnostics also embed `/home/ic7300/js8-rx-build/engine/lib/js8/genjs8.f90` and `/home/ic7300/js8-rx-build/engine/lib/ft8/encode174.f90`. The following tested procedure reproduced the original hash without rebuilding the other static objects: expose the console source at `/home/ic7300/js8-rx-build/engine` (a symlink to the extracted source tree is sufficient); recompile these two Fortran source files using the `Fortran_DEFINES`, `Fortran_INCLUDES` and `Fortran_FLAGS` from `build/CMakeFiles/wsjt_fort.dir/flags.make` in the build directory, passing the original absolute source paths to `gfortran`; replace the same-named objects in a copy of `libwsjt_fort.a` with `ar r`. Link `pack-tx.cpp` using `-O0`, the command above and the corrected `libwsjt_fort.a` copy. Both custom helper hashes then matched exactly.

## Remaining verification / Verifiche da completare

- GPLv3 section 6 requires corresponding source for covered object code. All four custom ARM executables (FT8 preview, MSK144, `pack-tx`, `unpack-multi`) have been reproduced exactly as documented above.
- The Debian JS8Call binary matches the official distribution package, with successful source rebuilds and matching reference decodes. Exact byte reproducibility of the distribution package itself remains unconfirmed. Verify all remaining file-specific static-library notices.
- Preserve the file-specific notices of every bundled third-party source file. The supplementary notices in this repository should be included in the next installer build. The existing V1.1.6 artifact hashes are unchanged.
- Verify the provenance and permission of `names.json` in the geographic archive, and verify the rights of the exact TFT35A vendor overlay before any future redistribution.
- External data and trademarks remain subject to the providers' terms. The repository and presentations identify an independent amateur-radio project; the software licence does not grant rights to third-party marks or service data.

The technical review does not certify complete legal compliance. / La verifica tecnica non certifica la conformità legale complessiva.
