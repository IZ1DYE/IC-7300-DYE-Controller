# Controller updates

[Italiano](AGGIORNAMENTI.md) · [GitHub releases](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases)

## Upgrading to V1.2.0

Follow the steps below from V1.1.6, V1.1.7, V1.1.8 or V1.1.9. After rebooting, confirm **V1.2.0** and reload the web panel with **Ctrl+F5**.

To check V1.2.0, open **RBN** in CW and select **Globe**. On the 10-inch touchscreen choose **Full** first. Try dragging, zoom to 2× with the wheel or **+**, then restore 1× with **Center**. Open **Who hears me?** to inspect reports for your callsign. The history may be empty at first. [RBN guide](RBN.en.md)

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

**With a browser alone you can check for updates and download V1.2.0.** To install it, follow one of the two procedures below. Installation requires administrator approval on the Raspberry Pi. A public release requires no GitHub token.

Check the installed and available versions first. If you see **V1.2.0** and **Up to date**, you are done. Otherwise wait for **Download verified**, stop TX sequences, disarm automatic transmission and wait for RX. Use only one procedure.

### With access to the Raspberry Pi display

1. Select **Install update** on the web or touchscreen.
2. Approve the prompt on the Raspberry Pi using the local administrator account. Do not enter this password in the HTTP radio panel.
3. Wait for the controller to verify the package and restart the interfaces. Refresh the browser with **Ctrl+F5** and check the installed version.

### Headless or remote operation

After downloading, expand **SSH installation** on the web panel. This section opens automatically on headless systems. If a touchscreen is connected but you are away from the radio, open the same section without selecting **Install update**.

SSH must be enabled on the Pi and the account must have administrator privileges. If you have only a browser and no SSH access, leave the downloaded package in place until an administrator can approve the installation locally.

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

Both procedures back up the existing files before replacing them. The controller restarts the services and checks that the panel returns to RX. If that check fails, it restores the previous files. The update preserves ADIF logs, settings, accounts, images, personal RBN history and network profiles.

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
