# IC-7300 DYE Controller · CW reception and QRZ

[Italiano](CW-QRZ-XML.md) · [README](../README.en.md) · [Screenshots](SCREENSHOTS.md#cw-rx)

## V1.3.0 · AI CW and confirmed callsigns

You can enable **AI CW** in either single-channel CW or Skimmer. Once the decoder confirms a callsign from repeated copies on the same signal, it can briefly keep the QRZ card visible through a noisy CQ. The original decoded text stays available. Before logging a QSO, check the callsign against the signal you hear.

Each channel keeps its own cards. **AI CW** runs locally on the Raspberry Pi. QRZ lookups require internet access. [AFC, Skimmer and DeepCW Narrow setup](DeepCW-Narrow.md#english)

## V1.2.2 · Keep decoded text while tuning

In CW and CW-R the controller keeps up to 480 decoded characters per channel in memory. Adjust the VFO, change the tone or select an audio peak while keeping decoded text and QRZ cards in view. A brief CI-V interruption also preserves reception history. After retuning, check that the displayed callsign still matches the station you hear.

The Skimmer keeps manual CW1 and CW2 channels separate. In **Auto**, inactive tracks can retain history without showing a live marker. Leaving CW or restarting the service can discard this in-memory history.

Select **CLR** in **CW RX** on the web or 10-inch Spotpear when you want to start fresh. In receive mode it clears text, callsigns and QRZ cards across all channels, including inactive tracks. The VFO, tones, markers, AFC and Mini-log stay unchanged.

## Choose the signals and layout

Single-channel CW uses the same decoder as CW Skimmer and retains software AFC. In **Auto**, the Skimmer follows up to four signals. To follow two signals manually, select **CW1** and tap a peak in the audio spectrum or waterfall. Select **CW2** and tap a different peak. The markers show audio frequencies. The VFO stays in place. Select **Auto** to clear manual selection.

On the 10-inch Spotpear, switch to CW or CW-R reception, close any open panels and return to the audio spectrum. Swipe horizontally or tap **⇄** to swap **CW RX** and the spectrum. Repeat to restore the previous layout. Avoid the level slider when swiping. The 3.5-inch Kuman shows callsigns as text in the Skimmer rows.

## Read the station cards

In `Q2DEMO DE Q1DEMO`, Q1DEMO is calling Q2DEMO. The two fictional callsigns illustrate a directed exchange. The decoder can show both cards once it detects a word break or `=` after the second callsign. It can also recognise an exchange sent without spaces. During a CQ or an incomplete exchange the decoder looks for two consistent readings. A new CQ clears the previous pair. Each channel keeps its own text and contacts. Check uncertain callsigns by ear before logging.

The country is inferred from the local prefix table. The eQSL badge indicates an exact match in the available AG list. A missing badge can also mean the list is unavailable. On the web select a callsign or the **QRZ** button in its row. On the 10-inch Spotpear tap the row or its compact QRZ button, scan the QR code with a phone and close the card with **X**. If the code is missing, see the [update guide](UPDATES.md) for the optional system library.

## Optional name, QTH and picture

QRZ XML is off by default. The controller works without an account and makes no purchases. XML lookups use your QRZ account credentials. Keep your Logbook API key separate. Names, locations and pictures depend on what QRZ returns for your account and the station. See the [XML specification](https://docs.qrz.com/development/xml-spec/) and [Callbook service](https://www.qrz.com/page/xml_data.html).

### Set up from the browser

1. After an update, refresh with **Ctrl+F5**. Select **QRZ** beside **Wi-Fi** in the top bar or use the configuration link in CW RX.
2. Check that the address is `https://PI_IP:8443/qrz`, replacing `PI_IP` with your Raspberry Pi address. The panel shares the Wi-Fi service certificate. If the browser warns you about it, compare its SHA-256 fingerprint with the output of `openssl x509 -in ~/.config/ic7300-web/wifi-cert.pem -noout -fingerprint -sha256` on the Pi. If you cannot verify the device, use SSH.
3. Enter your QRZ callsign and password. **Check login** tests them without saving. **Verify and save** stores them only after a successful login. Limited access can still provide some profile fields.
4. Close with **X**. Allow a few seconds for the decoder to load the settings. Single-channel CW and each Skimmer channel can now show **Name**, **QTH** and a thumbnail when available.

The form never sends a saved password back to the browser. To replace the account, also enter the password previously saved on this Pi. To remove it, enter only the saved password and choose **Disable and remove**. If you have lost it, use `--disable` over SSH and set up access again. This only removes the local configuration.

In **CW RX**, **QRZ XML · active** means the service is enabled. **QRZ settings** remains available to open the settings panel. You do not need to enter your credentials again. Photo lookup starts only after the decoder confirms the callsign and displays its card.

### Set up from the 10-inch Spotpear

Tap **QRZ** between **Wi-Fi** and the update arrow. Use the on-screen keyboard to enter the credentials and check or save them. The touch panel shares the account with the web interface. The password stays masked. Closing with **X** clears the fields. The panel closes automatically after three minutes of inactivity. To remove the account, enter the previously saved password and confirm removal.

### Set up over SSH

From PowerShell, replace `PI_IP` with your Raspberry Pi address and run

```powershell
ssh -t ic7300@PI_IP "python3 ~/ic7300_qrz_xml.py --configure"
```

The first prompt may be for the Pi login. Enter QRZ credentials only when prompted by the configuration program. Keep passwords out of command arguments, chat and URLs.

## Data on the Raspberry Pi

The program stores credentials in plain text in `~/.config/ic7300-web/qrz-xml.json` with mode `0600`. The service user and system administrator can read it. Exclude it from shared backups and exports. When enabled, XML lookup sends confirmed callsigns to QRZ over HTTPS. The in-memory cache holds up to 24 cards for 15 minutes. Anyone who can access the panel may see names, locations and pictures. Use a trusted local network.

## Automatic photos in CW and Skimmer

With QRZ XML enabled, the controller looks for a photo for every confirmed callsign, including on free accounts when QRZ supplies the data. No per-station setup is required.

1. The controller first checks the QRZ `image` field for the primary picture. If the picture is missing or unreadable, existing links and local photos take precedence.
2. If the station still has no picture, the controller requests its biography through the [Callbook API](https://docs.qrz.com/development/xml-spec/#biography-data) using the `html` parameter. It reads image references without running biography content. Only HTTPS files in the station's own folder on QRZ image servers are eligible.
3. The first suitable picture appears with a **Bio QRZ** label. It can differ from the primary picture and may show a station or antenna. The filters try to skip badges, counters, banners and tiny images. The controller tries up to two candidates. If neither works, the available text remains visible.

Photo lookups run in the background. Single-channel CW and Skimmer share a record for each base callsign. The controller caches results in memory for up to 15 minutes, including lookups with no picture.

Select the thumbnail on the web to enlarge it, then close with **X**. Tap the station row on the Spotpear for the picture and QR code. The image keeps its aspect ratio.

If a biography request times out or a configured link fails with no local image available, the controller retries once after 30 seconds if the card is still visible. It reuses the verified XML record.

## Optional picture settings

To keep a known cover image, you can put its public HTTPS link on one line in `~/.config/ic7300-web/qrz-photos/<CALL>.url`. The path on `cdn-bio.qrz.com` must match the base callsign. The link requires a verified XML record and may change if the operator replaces the picture.

For a local alternative, put an image you can use in `~/.config/ic7300-web/qrz-photos/`. Use an uppercase base callsign and a lowercase extension, such as `Q1DEMO.jpg`. JPEG and PNG files up to 2 MiB and 6 megapixels are supported. These pictures work without XML. The web panel marks them as local and receives a thumbnail without the original metadata. A valid QRZ image takes priority. To remove a local image, delete its file and close the open card. Cached pictures expire within 15 minutes.

## Check status or disable lookups

Run the first command on the Pi to check local settings without logging in. The second command removes the local XML credentials and stops lookups.

```sh
python3 ~/ic7300_qrz_xml.py --status
python3 ~/ic7300_qrz_xml.py --disable
```

Country, local pictures and manual QRZ links remain available. CW reception continues during timeouts and missing results. If sign-in fails, reconfigure access in the QRZ panel or over SSH.
