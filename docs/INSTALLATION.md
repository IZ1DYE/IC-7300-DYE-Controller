# Installation guide (English)

[Project overview](../README.en.md) · [Italian guide](INSTALLAZIONE.md)

## 1. Prepare the microSD card

In Raspberry Pi Imager, choose your Raspberry Pi model and Raspberry Pi OS 13 Trixie **32-bit (armhf)**. Set a hostname, local username `ic7300`, your own password, Wi-Fi details and enable SSH. Internet access is needed to install package dependencies.

The installer includes armhf binaries. It has been tested on Raspberry Pi 3. Installation and full functional performance on Raspberry Pi Zero 2 W still need to be tested.

## 2. Download and transfer the installer

Download `IC-7300_DYE_Controller.run` from the public [GitHub Release](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest) and save it with its original filename.

Boot the Raspberry Pi and find its IP address. From the PC, in the folder containing the installer, run the following commands. Replace `PI_IP` with the Raspberry Pi address.

```bash
scp IC-7300_DYE_Controller.run ic7300@PI_IP:~/
ssh ic7300@PI_IP
bash IC-7300_DYE_Controller.run --verify
sudo bash IC-7300_DYE_Controller.run
sudo reboot
```

For web-only operation use `sudo bash IC-7300_DYE_Controller.run --headless` before rebooting.

## 3. Connect the radio and display

- Connect the IC-7300 to the Raspberry Pi by USB for CI-V and audio.
- Connect a supported display (Kuman 3.5-inch, 10.1-inch HDMI with XPT2046, or 7-inch HDMI with USB touch).
- Select the language, calibrate the touchscreen if prompted and enter your callsign and Maidenhead locator.
- Verify CI-V baud rate matches the radio. The controller preset is 115200 baud. Select USB DATA MOD when needed for digital TX.

## 4. Open the controller

- Web panel: `http://PI_IP:8080/`
- Wi-Fi setup: `https://PI_IP:8443/` (local device-generated certificate).
- The hotspot starts disabled. When enabled, the controller is accessible at `http://10.42.0.1:8080/`. A local administrator can read its generated password with `sudo cat /etc/ic7300/hotspot-password`.

Configure your own QRZ Logbook and eQSL accounts in Mini-log if you use these services. RF TX must be explicitly enabled and appropriate radio, antenna and band settings must be in place.

## 5. Verify the download

Expected SHA-256 for `IC-7300_DYE_Controller.run`:

```text
36766107c80a78b41f1831f6df9a32d7f5046354ad73aee53a88ee2b7db8a02c
```

On Raspberry Pi, `sha256sum IC-7300_DYE_Controller.run` displays the hash. The `--verify` option checks the embedded payload and parses the installation script and Python sources. The installer preserves existing data and leaves RF TX disabled by default.
