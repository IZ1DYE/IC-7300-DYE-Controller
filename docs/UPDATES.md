# Controller updates

[Italiano](AGGIORNAMENTI.md) · [GitHub releases](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases)

## Check and download

Open **↑ Updates** in the web interface or tap the **↑** icon in the touchscreen header. The panel also checks at startup and every six hours, highlighting the update icon when a newer version is available. It compares the installed version with the latest GitHub release and downloads a newer installer on request. It verifies the size and SHA-256 provided by GitHub.

The public repository allows checks and downloads without a token. For a private repository, create a [fine-grained GitHub token](https://github.com/settings/personal-access-tokens/new) restricted to that repository with **Contents: Read-only**. Configure it using SSH as the `ic7300` user:

```bash
python3 ~/ic7300_updates.py configure
```

The token is stored locally with user-only permissions. After a successful check, the green **GitHub connected** badge appears. Token configuration instructions are hidden once a token is present. If the repository becomes public, run the same command with an empty value to remove the token.

## Install and back up

Once the panel reports a verified download, connect by SSH as `ic7300`, cancel any TX sequences, disarm RF TX and wait for RX.

```bash
cd ~/.config/ic7300-web/updates
bash IC-7300_DYE_Controller.run --verify
sudo bash IC-7300_DYE_Controller.run --update
sudo reboot
```

The application update replaces the controller software and binaries. It creates a file manifest and backup, stops the services, applies the package and verifies that the panel returns to RX. If the application fails to recover, it restores the previous files automatically. Reboot to reload the touchscreen. ADIF logs, settings, accounts, images and network profiles are preserved.

Since V1.1.4, press **Install update** on the web or touchscreen after the download has been verified. Approve the local Raspberry Pi administrator authentication prompt. The controller verifies the installer again, creates a backup and restarts the interfaces. Since V1.1.6, when the Raspberry Pi is operating without a display the web panel directly presents the SSH procedure for administrative installation. The display profile is detected again at the next boot.

## Roll back manually

With the radio in RX, use the same installer to restore the previous application:

```bash
sudo bash IC-7300_DYE_Controller.run --rollback
sudo reboot
```

Backups are stored in `/var/backups/IC-7300_DYE_Controller/updates`. A rollback also backs up the current version. For future dependency or system service changes, follow the release notes and perform a full installation when indicated.

## Publish a future release

Update `VERSION` in `app/ic7300_updates.py`, build with `python3 tools/build_installer.py`, verify the package on Raspberry Pi, commit the changes and create a GitHub release named `vMAJOR.MINOR.PATCH` with the asset `IC-7300_DYE_Controller.run` and release notes. The controller compares numeric versions and requires a valid installer and SHA-256 digest.
