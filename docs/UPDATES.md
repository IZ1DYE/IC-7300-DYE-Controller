# Controller updates

[Italiano](AGGIORNAMENTI.md) · [GitHub releases](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases)

## Browser updates in V1.3.0

**If you use V1.2.0 or earlier**, download V1.3.0 and approve the installation once more on the Pi or use the [SSH instructions](#ssh-alternative). Browser approval becomes available after restart. The V1.2.1 test build already includes it.

From V1.2.2 onward you can complete future updates without a display. The `--headless` installation includes the HTTPS panel.

1. Open **Updates** and select **Check**. If the installed version is up to date, you are done.
2. When a new stable release is available, select **Download**. Wait for **Download verified**. Expand the release notes to see the SHA-256 digest.
3. Select **Stop** in MARINE RX if active. Stop transmit sequences, disarm automatic TX, end measurements and wait for RX. Select **Install via web** even if a touchscreen is attached.
4. The browser opens the same controller over HTTPS on port 8443. Verify its certificate and the proposed version. Enter the local password for the `ic7300` administrator account and select **Confirm and install**. You can cancel before confirming.
5. Keep the page open while the services restart. Wait for **Installation complete** and check the new version. If the result is unclear, reopen the page and check the installed version before retrying.

To start over HTTPS, select **Open in HTTPS** or visit `https://PI_HOSTNAME.local:8443/updates`. The `ic7300` account needs a personal password and sudo administrator privileges. Each confirmation is valid once for three minutes. After three attempts within a minute, wait one minute. Public releases require no GitHub token.

### Raspberry Pi certificate

The default certificate is self-signed. Verify its SHA-256 fingerprint over a trusted channel before entering a password. During initial setup the administrator can record the fingerprint for later use with the following command.

```bash
openssl x509 -in ~/.config/ic7300-web/wifi-cert.pem -noout -fingerprint -sha256
```

If you cannot verify the certificate or the fingerprint has changed unexpectedly, stop. Only use the panel on a trusted local network.

**AI CW is optional.** A fresh installation (including `--headless`) or an update checks for a working ONNX Runtime. On Raspberry Pi OS 13 Trixie armhf with Python 3.13, the controller can download and verify 12 Debian packages (~11 MB) for its own account. The operating system packages remain unchanged by this step. If ONNX is unavailable, standard CW works. Reconnect and press **AI CW** to retry. [AI CW](DeepCW-Narrow.md#english) · [MARINE RX](MARINE-RX.md#english)

## After upgrading to V1.3.0

Refresh with **Ctrl+F5** and check **V1.3.0** on the web and on any attached display. Open **Updates** and select **Check**. When the installed and latest versions match, **Download** stays disabled.

In CW receive mode, check that text remains visible when you change the tone. Use [CLR](CW-QRZ-XML.en.md) only to clear all channels. On the 10-inch Spotpear, open [RBN](RBN.en.md) and choose **Full**. With enough spots available, you will see 7 rows in split view and 10 in full screen.

CW cards work without an account. For optional data open **QRZ** next to Wi-Fi and follow the [Callbook guide](CW-QRZ-XML.en.md).

The application update preserves settings and leaves system packages unchanged. On the Spotpear, if you see only the profile link in place of its QR code, you can run `sudo apt update && sudo apt install libqrencode4` and reboot. Full installations with a display already include this library. Close RBN, DX Cluster and the RF scope before swapping CW RX and the spectrum.

## Check and download

Open **↑ Updates** in the web interface or tap the **↑** icon in the touchscreen header. The panel also checks at startup and every six hours, highlighting the update icon when a newer version is available. It compares the installed version with the latest GitHub release and downloads a newer installer on request. It verifies the size and SHA-256 provided by GitHub.

The public repository allows checks and downloads without a token. For a private repository, create a [fine-grained GitHub token](https://github.com/settings/personal-access-tokens/new) restricted to that repository with **Contents: Read-only**. Configure it using SSH as the `ic7300` user:

```bash
python3 ~/ic7300_updates.py configure
```

The token is stored locally with user-only permissions. After a successful check, the green **GitHub connected** badge appears. Token configuration instructions are hidden once a token is present. If the repository becomes public, run the same command with an empty value to remove the token.

## Install and back up

### Approval on the Raspberry Pi display

With a compatible display, select **Approve on touchscreen** and confirm in the Raspberry Pi’s local authorization dialog. On V1.2.0 and earlier the button is labelled **Install update**. Wait for services to restart and check the installed version.

### SSH alternative

If you use V1.2.0 or earlier without a display, select **Download** and wait for **Download verified** before using SSH. This alternative requires an administrator account on the Pi and SSH enabled.

Open PowerShell or a terminal on your computer. Replace `PI_IP` with the controller address, omitting `http://` and `:8080`.

```bash
ssh ic7300@PI_IP
```

After signing in, run these commands on the Pi. Reboot only after the update has succeeded.

```bash
cd ~/.config/ic7300-web/updates &&
bash IC-7300_DYE_Controller.run --verify &&
sudo bash IC-7300_DYE_Controller.run --update
```

```bash
sudo reboot
```

When the Pi reconnects, refresh the browser with **Ctrl+F5** and confirm the installed version.

### Automatic backup

All three procedures back up the existing files before replacing them. The controller restarts the services and checks that the panel returns to RX. If that check fails, it restores the previous files. The update preserves ADIF logs, settings, accounts, images, personal RBN history and network profiles.

## Roll back manually

With the radio in RX, use the same installer to restore the previous application:

```bash
cd ~/.config/ic7300-web/updates &&
sudo bash IC-7300_DYE_Controller.run --rollback &&
sudo reboot
```

Backups are stored in `/var/backups/IC-7300_DYE_Controller/updates`. A rollback also backs up the current version. For future dependency or system service changes, follow the release notes and perform a full installation when indicated.

## Publish a future release

1. Update `VERSION` in `app/ic7300_updates.py` and run `python3 tools/build_installer.py`. This builds the installer locally and updates the SHA-256 in both installation guides.
2. Run `bash IC-7300_DYE_Controller.run --verify` on the Raspberry Pi. Commit the sources and guides. The `.gitignore` file keeps the generated installer out of Git.
3. Draft a `vMAJOR.MINOR.PATCH` release from the verified commit. Attach `IC-7300_DYE_Controller.run` with this exact filename, add the decoder sources and release notes, then publish it as the latest stable release.
4. Check the [latest installer download](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run) and the controller's update check. The controller finds the installer in the release assets and verifies its size and SHA-256.
