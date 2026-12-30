# IC-7300 DYE Controller V1.3.0

<!-- traffic:start -->
**Installer downloads:** 21 · **Stars:** 0

**GitHub traffic (last 14 days):** 189 views · 30 unique visitors · updated 2026-12-30 UTC.

**Downloads by version**

| Version | Date UTC | Installer downloads | Download |
| --- | --- | ---: | --- |
| [v1.3.0](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.3.0) | 2026-12-27 | 2 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.3.0/IC-7300_DYE_Controller.run) |
| [v1.2.2](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.2.2) | 2026-12-26 | 4 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.2.2/IC-7300_DYE_Controller.run) |
| [v1.2.0](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.2.0) | 2026-12-25 | 4 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.2.0/IC-7300_DYE_Controller.run) |
| [v1.1.9](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.9) | 2026-12-24 | 1 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.9/IC-7300_DYE_Controller.run) |
| [v1.1.8](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.8) | 2026-12-24 | 2 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.8/IC-7300_DYE_Controller.run) |
| [v1.1.7](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.7) | 2026-12-24 | 1 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.7/IC-7300_DYE_Controller.run) |
| [v1.1.6](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.1.6) | 2026-12-21 | 7 | [Installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/download/v1.1.6/IC-7300_DYE_Controller.run) |
<!-- traffic:end -->

[🇮🇹 Italiano](README.md) | **🇬🇧 English** · [English installation guide](docs/INSTALLATION.md) · [Screenshots](docs/SCREENSHOTS.md)

[Official project website](https://iz1dye.github.io/IC-7300-DYE-Controller/en/) · **[Download the installer (.run)](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run)** · [Release notes](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest) · [Updates and rollback](docs/UPDATES.md)

[V1.3.0 decoder source companion](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller_decoder_sources.zip) · [Licences, credits and source audit](docs/LICENSE-AUDIT-v1.3.0.md) · [WSJT-X and JS8Call acknowledgements](licenses/wsjtx-js8call-acknowledgements.txt)

Open-source Icom IC-7300 radio controller for Raspberry Pi Zero 2 W and Raspberry Pi 3, with USB CI-V control, digital audio, FT8 RX/TX, CW, RBN, SSTV, FT4, WSPR, MSK144 and transverter support. Use a local touchscreen or the web interface on a PC, tablet or smartphone.

## V1.3.0 · AI CW and MARINE RX

- **Web VFO tuning.** Hover over a digit to highlight it in blue and see the tuning step. Point at the first digit after the second dot to tune **100 Hz** per wheel click. Over the MHz digits or the dots, the wheel uses the **Step** setting, just like the **+** and **−** buttons.
- **AI CW** runs DeepCW Narrow alongside the standard CW decoder. Press the blue button to switch back. With AFC enabled, pick a signal on the audio spectrum without retuning the VFO. Skimmer tracks two manually selected tones or up to four in Auto, keeping decoded text and callsigns separate. A confirmed caller can stay on the QRZ card through a short, noisy CQ restart. [DeepCW guide](docs/DeepCW-Narrow.md#english)
- **MARINE RX** opens from **Mode** on the web and the 3.5″ and 10″ displays. Check the NAVTEX countdown, read DSC calls that pass ECC and save complete WXFAX charts from the browser. **Stop** restores the original tuning unless you have retuned the radio manually. [Marine receiver guide](docs/MARINE-RX.md#english)
- **Setup and upgrades** check ONNX Runtime and can download about 11 MB from Debian if needed on a supported system. If the optional download fails, standard CW keeps working. Reconnect the Pi to the internet and press **AI CW** to retry.

![AI CW on two channels with demonstration data](docs/screenshots/cw-ai-130-en.png)

*10″ touchscreen example using simulated signals and fictional callsigns. [Mode menu with MARINE RX on the 3.5″ screen](docs/screenshots/modo-130-en.png)*

MARINE RX is experimental. Do not rely on it for distress watchkeeping or navigation.

## V1.2.2 · CW reception, RBN spots and browser updates

- **Keep reading while you tune.** Adjust the VFO or select an audio peak. Single-channel CW and CW Skimmer retain decoded text and QRZ cards. **CLR** in CW RX clears all channels while keeping the markers in place. [How it works](docs/CW-QRZ-XML.en.md)
- **See more spots at once.** The web panel uses compact RBN rows. The 10-inch Spotpear shows up to 7 spots beside the spectrum and 10 in full screen, even with the globe open. [Panel and controls](docs/RBN.en.md)
- **Update a headless Raspberry Pi.** Once V1.2.2 is installed, check, download and approve future updates in the browser. Verify the HTTPS certificate before entering your local password. Public releases require no GitHub token.

**Coming from V1.2.0 or earlier?** Approve once more on the Raspberry Pi or use SSH. The V1.2.1 test build already supports browser approval. [Updating and recovery](docs/UPDATES.md)

![Spotpear showing seven RBN spots and the CLR button with simulated data](docs/screenshots/rbn-compact-122-en.png)

*Example rendered by V1.2.2 using simulated data.*

## V1.2.0 · RBN reports and interactive globe

In CW, open **RBN** on the web or the 10-inch Spotpear touchscreen. Select **Who hears me?** to see which receivers reported your callsign over the past 24 hours. Each report shows UTC, frequency, speed, country, SNR and estimated S units above the receiver’s noise floor.

Open **Globe** and drag to rotate. Use the mouse wheel on the web or **+** and **−** on the touchscreen to zoom from **1× to 8×**. **Center** restores the initial view. The VFO stays unchanged.

[RBN guide and sample reports](docs/RBN.en.md) · [Update and rollback](docs/UPDATES.md)

![Who hears me on the Spotpear touchscreen with the globe at 4×](docs/screenshots/rbn-touch-4x-en.png)

*Five simulated reports. Zoom and orientation stay in place as spots refresh.*

### Introduced in V1.1.9

- **Automatic QRZ photos** on the web and the 10-inch Spotpear touchscreen. Enable **QRZ XML** once. In single-channel CW and on each Skimmer channel, the controller looks up a picture for every confirmed callsign, including both stations in a QSO.
- **Bio QRZ** identifies the first suitable image from a station’s biography. The controller checks the biography when neither the QRZ cover nor a previously associated image is available. This also works with a free account when QRZ supplies the data. Cards still show available details if there is no photo.
- **CW card fixes**. The touchscreen updates an open card when the image arrives. If a biography request times out, the controller retries after 30 seconds while the callsign is still visible. Sicily now appears with the Italian flag.

### Introduced in V1.1.8

- **Single-channel CW and Skimmer** now use the same Morse decoder. Software AFC follows the received tone. Each channel keeps its own transcript, with better separation of callsigns from `DE`, `K` and `KN`.
- **Two station cards per QSO**. A CQ shows the caller. A directed exchange can show both stations on each channel, including country, an eQSL badge when matched and a QRZ link.
- **Optional QRZ XML**. Open **QRZ** next to **Wi-Fi** to check and save the account. Name, QTH and photos depend on the profile and available data. Local images are also supported.
- **10-inch Spotpear touchscreen**. Swipe horizontally or tap **⇄** to swap CW RX and the audio spectrum. Tap a card for details and a QR code. On the 3.5-inch Kuman, each Skimmer row can show two callsigns.

[CW and QRZ XML guide](docs/CW-QRZ-XML.en.md) · [Both touch layouts](docs/SCREENSHOTS.md#cw-rx) · [Upgrading from V1.1.x](docs/UPDATES.md)

### Features introduced in V1.1.7

- **Multichannel CW Skimmer** on the web and touchscreen. **Auto** tracks up to four signals. To select two manually, choose **CW1** or **CW2** and tap a peak on the audio spectrum or waterfall. The VFO stays on frequency.
- **RBN and DX Cluster** on the web and 10-inch touchscreen. Use **⇄** to swap the panel with the audio spectrum. Select **Full** for full screen and the **X** in the upper right to restore the previous layout.
- **IC-7300 band menu**. The controller stops requesting RF spectrum data when you close the scope. To use the radio’s MHz menu, switch the touchscreen back to the audio spectrum and close the RF scope in every browser tab.

After rebooting, refresh the browser with **Ctrl+F5**. The [V1.3.0 installer](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run) is available only from GitHub Releases.

<a href="docs/screenshots/physical-touch-cw-rbn-v1.0.jpg"><img src="docs/screenshots/physical-touch-cw-rbn-v1.0.jpg" alt="Real photograph of the DYE Controller prototype with IC-7300, CW decoder and RBN" width="520"></a>

*Photograph by IZ1DYE Michele showing the V1.0 prototype with a 10-inch touchscreen and IC-7300, CW on 80 metres with AFC and RBN Spotter (20 December 2026). Cropped from the original photograph.*

### 3.5-inch touchscreen

<a href="docs/screenshots/physical-touch-35-cw.jpg"><img src="docs/screenshots/physical-touch-35-cw.jpg" alt="40 m CW on the 3.5-inch touchscreen" width="310"></a>
<a href="docs/screenshots/physical-touch-35-ft8-rx.jpg"><img src="docs/screenshots/physical-touch-35-ft8-rx.jpg" alt="FT8 RX on the 3.5-inch touchscreen" width="310"></a>
<a href="docs/screenshots/physical-touch-35-ft8-globe.jpg"><img src="docs/screenshots/physical-touch-35-ft8-globe.jpg" alt="FT8 globe on the 3.5-inch touchscreen" width="310"></a>

*Real photographs by IZ1DYE Michele (22 December 2026): 40 m CW with spectrum and waterfall, FT8 RX at 7.074 MHz with 24 messages, and the FT8 globe with 12 spots. Click a photograph to enlarge it.*

[Download the project presentation (PDF, English)](https://github.com/IZ1DYE/IC-7300-DYE-Controller/raw/main/docs/presentations/IC-7300_DYE_Controller_Presentazione_EN.pdf)

## Support the project

If you enjoy DYE Controller, you can support its development with a voluntary donation. The software remains free and open source.

<a href="https://paypal.me/IZ1DYE"><img src="docs/paypal-donate-en.svg" alt="Donate now via PayPal" width="200"><br><img src="https://www.paypalobjects.com/webstatic/i/logo/rebrand/ppcom.svg" alt="PayPal" width="250"></a>

73 de IZ1DYE Michele

## FT8 RX and automatic TX

Live waterfall, UTC slot timing, decoded SNR, CQ filtering, country flags, Maidenhead locators and distance. Select a station to prepare a reply using its decoded report and audio tone, or choose a separate TX tone. Automatic QSO sequencing, configurable retries, watchdog and ADIF Mini-log are available.

![Live FT8 RX on the 10-inch touchscreen](docs/screenshots/ft8-rx-live-touch.png)

![FT8 TX response selection on the touchscreen](docs/screenshots/ft8-tx-touch.png)

[Web FT8 TX screenshot](docs/screenshots/ft8-tx-web.jpg) · [FT8 and DX Cluster on 8 m](docs/screenshots/ft8-touch-8m.png)

## Live FT8 globe

Interactive globe with mouse or touch rotation, spots updated from FT8 decoding, country flags, Maidenhead locators, distance and signal reports. The Only CQ filter is available inside the globe. Optional green lines connect the station's own locator to received stations.

![FT8 globe with flags, connection lines and Only CQ filter, illustrative screens](docs/screenshots/ft8-globe-flags-links-example.png)

## Transverters and additional bands

Digital presets include 8 m (40 MHz) and 4 m (70 MHz). TRV mode displays the RF frequency and the intermediate frequency. Profiles cover 144, 432, 1296, 2320, 5760, 10368 and 24048 MHz when used with compatible external transverter hardware.

![FT8 band selection and TRV, illustrative screen](docs/screenshots/ft8-band-trv-example.png)

![VHF and UHF transverter profiles, illustrative screens](docs/screenshots/trv-vhf-uhf-example.png)

![Microwave transverter profiles, illustrative screens](docs/screenshots/trv-microwave-example.png)

## SSTV reception and image gallery

Receive SSTV images, acquire VIS or line synchronization automatically, view images alongside the waterfall and reopen saved images in the SSTV gallery.

![IZ1DYE SSTV postcard with the Langhe landscape, simulated example](docs/screenshots/sstv-gallery-photo-example.png)

*Simulated Martin M1 example. Cropped photograph by Helge Høifødt, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:View_of_Langhe_from_La_Morra.JPG), [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). The photographic adaptation retains the same license.*


## CW decoder with software AFC

Real-time Morse decoding, WPM estimation, selectable 500–900 Hz pitch, CW/CW-R, waterfall click-to-center and software AFC enabled at startup. The AFC follows the audio tone while keeping the physical VFO stable. Recognized callsigns may show an eQSL badge and a direct QRZ link on the web panel.

In CW or CW-R, the **Skimmer** button turns blue when active. Coloured markers identify the channels. Each row shows tone frequency, speed and decoded text. Manual tones range from 150 to 2,800 Hz with a minimum spacing of 150 Hz. CW2 changes appear on both interfaces. **Auto** clears manual selections, including any pending tap.

A complete exchange such as `Q2DEMO DE Q1DEMO` identifies two stations at the end of the second callsign. For a CQ or an isolated callsign, the decoder waits for confirmation. A new CQ ends the previous exchange. Check the received text before logging the contact.

<a href="docs/screenshots/cw-skimmer-qso-demo.png"><img src="docs/screenshots/cw-skimmer-qso-demo.png" alt="CW1 and CW2 with simultaneous simulated QSOs at 600 and 1,100 Hz" width="650"></a>

*Illustrated example with two simulated signals and four fictional profiles. Green marks CW1 at 600 Hz and blue marks CW2 at 1,100 Hz.*

[CW and QRZ XML guide](docs/CW-QRZ-XML.en.md)

![Live CW: F6ARC decoded on 40 m with FIL2 and software AFC at 602 Hz](docs/screenshots/cw-afc-fil2-touch.png)

## RTTY decoder

RTTY and reverse RTTY reception, automatic baud-rate detection, Mark/Space markers, AFC and signal centering by clicking or tapping the waterfall. Amateur-band frequency presets are available.

![Live RTTY at 45.45 baud and 170 Hz shift on touch](docs/screenshots/rtty-auto-touch.jpg)

## DX Cluster

Live spots from DX Summit, G6NHU-2 / EA4RCH-5 and manually configured nodes. Filter by band and mode, select history from 5 minutes to 6 hours and tune the VFO to a selected spot. On the touchscreen, the cluster can follow the active band and mode automatically.

![Web DX Cluster filtered to FT8, 20 m and six-hour history](docs/screenshots/dx-cluster-web.jpg)

![DX Cluster on touch with spot frequency selection](docs/screenshots/dx-cluster-touch.jpg)

## Official RBN for CW

In CW mode, open **RBN** on the web or the 10-inch touchscreen. The list shows the latest report for each callsign in the past 20 minutes. **RX / Countries** counts distinct receivers and receiving countries. Open **Details** on the web or tap a callsign on the touchscreen for individual reports. Only the frequency control on a live spot can tune the VFO.

- **Who hears me?** shows up to 2,048 reports of your configured callsign collected locally in the past 24 hours. Open RBN after each startup to begin collecting spots. Personal reports survive a restart. Viewing reports requires no transmission.
- **SNR** is the signal-to-noise ratio reported by the receiver. **ΔS** expresses that difference relative to its noise floor, assuming 6 dB per S unit. For example, 14 dB is about +2.3 S units. An absolute S-meter reading or a level in dBµV requires the receiver’s noise level.
- **Globe** plots up to 240 distinct paths matching the current filters. Locations are approximate, based on the DXCC entity and your configured grid locator for your own station. Drag the globe horizontally or vertically with your finger or mouse. Use the mouse wheel over the globe in the browser or the **+** and **−** buttons on the touchscreen to zoom from **1× to 8×**. Zoom and orientation stay in place as spots refresh. Use the arrows to turn in steps and **Center** to restore the initial view.
- Filter by band, WPM, TX region, RX country, minimum SNR, eQSL or Marconi Club. Sort by UTC, MHz, WPM, SNR or receiver count. **Full** opens the expanded view on the touchscreen. **X** restores the compact view.

![Official RBN on touch alongside the CW decoder and waterfall](docs/screenshots/rbn-official-touch-live.png)

[Official RBN web panel with filters and AFC status](docs/screenshots/rbn-official-web-live.jpg)

## Mini-log, eQSL and QRZ Logbook

The built-in Mini-log reads and exports ADIF, supports callsign search, and displays band, Maidenhead locator, distance, reports and eQSL status. Green eQSL badges in decoders and RBN spots identify callsigns in the Authenticity Guaranteed membership list.

![Green eQSL badges in live FT4 reception](docs/screenshots/eqsl-ft4-live.png)

**eQSL:** configure your username and password in Mini-log, verify the account, enable automatic eQSL for completed FT8 QSOs and synchronize received cards. The QSL gallery supports year, band and mode filters and viewing saved cards.

![eQSL account configuration, earlier interface capture](docs/screenshots/eqsl-account-config.png)

**QRZ:** configure the API key in Mini-log, verify access and upload the log to your QRZ Logbook account. Upload requires the applicable API access from QRZ. Recognized callsigns in the web CW decoder also link directly to their QRZ pages.

![QRZ Logbook configuration with the key hidden](docs/screenshots/qrz-logbook-config.png)

## WSPR RX

Monitor beacons and propagation using 120-second UTC slots and selectable Fast and Standard profiles. Results include callsign, locator, RF frequency, SNR, beacon power in mW or W, distance, country flag and an eQSL badge when available.

![Live WSPR on 40 m with power, distance and eQSL badge](docs/screenshots/wspr-rx-live.png)

[WSPR Standard profile with decoded beacons](docs/screenshots/wspr-standard-live.png)

## FT4 RX

FT4 messages with 7.5-second slots, band-specific frequency presets, waterfall, SNR, audio tone, country, distance, CQ filter and eQSL badge.

![Live FT4 on 20 m with flags and eQSL badges](docs/screenshots/eqsl-ft4-live.png)

## MSK144 RX and TX

Meteor scatter presets for 10, 8, 6 and 4 m. Receive MSK144 pings and prepare QSO sequences with selectable T/R periods, Call First, retries, watchdog, automatic logging and TX cancellation.

![MSK144 listening on 6 m, capture with no decoded messages](docs/screenshots/msk144-rx-live.png)

![Simulated MSK144 CQ-to-73 sequence on touchscreen](docs/screenshots/msk144-qso-touch-simulation.jpg)

[MSK144 simulation on the web panel](docs/screenshots/msk144-qso-web-simulation.jpg)

## JS8Call RX and chat

HF messaging and reception with Slow, Normal, Fast, Turbo and MULTI speed selection. The list shows UTC, callsign, SNR, audio tone and message. The chat supports typed replies with dedicated TX controls and explicit confirmation.

![Live JS8Call MULTI on 40 m showing Normal and Fast messages](docs/screenshots/js8-rx-multi-live.png)

## Other features

- Dual VFO A/B, Split, memories, band and mode presets, antenna tuner and SWR tools.
- Live RX audio, audio spectrum and RF spectrum waterfall with click-to-tune.
- FT4, MSK144, WSPR, CW, RTTY, JS8Call, APRS and RPR reception (RPR requires a compatible external modem).
- Dedicated MSK144 and JS8Call TX functions.
- CW software AFC enabled at startup, decoded callsign QRZ lookup, official RBN spots and live DX Cluster with filters and history.
- Mini-log and ADIF export, QRZ Logbook and eQSL integration, QSL gallery and authenticity badges.
- Wi-Fi client and hotspot setup, language selection, display profiles and touchscreen calibration.

## Quick installation

Download [IC-7300_DYE_Controller.run](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run) from GitHub Releases and keep its original filename. The self-extracting installer includes the application, ARM binaries and service configuration. You can install the controller without cloning the repository.

Use Raspberry Pi OS 13 Trixie **32-bit (armhf)**. If the display driver is unavailable, the controller starts in web-only mode. The band menu fix was tested in receive mode on an IC-7300 with the web interface and a 10-inch touchscreen. Testing with CI-V, USB audio and a physical touchscreen on the Zero 2 W is still pending.

```bash
bash IC-7300_DYE_Controller.run --verify
sudo bash IC-7300_DYE_Controller.run
sudo reboot
```

For web-only operation use `sudo bash IC-7300_DYE_Controller.run --headless`.

See the full [English installation guide](docs/INSTALLATION.md) for SD card setup, file transfer and first startup.

Personal credentials, API keys, private ADIF logs and operational backups are excluded. QRZ and eQSL require your own account. Third-party components remain subject to their own licences. The public [GitHub Releases](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest) page provides the installer and decoder source companion; updates do not require a GitHub access token.

## Licence and acknowledgements

Original IC-7300 DYE Controller code is licensed under [GNU GPLv3](LICENSE), copyright IZ1DYE. Third-party components and images retain their respective licences. See [sources, authors and licence notices](THIRD_PARTY_NOTICES.md) and corresponding-source availability.
