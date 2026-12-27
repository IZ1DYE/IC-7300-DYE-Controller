# Installation guide (English)

[Project overview](../README.en.md) · [Italian guide](INSTALLAZIONE.md)

## 1. Prepare the microSD card

In Raspberry Pi Imager, choose your Raspberry Pi model and Raspberry Pi OS 13 Trixie **32-bit (armhf)**. Set a hostname, local username `ic7300`, your own password, Wi-Fi details and enable SSH. Internet access is needed to install package dependencies.

The installer includes armhf binaries. Previous installations were tested on Raspberry Pi 3 and a fresh microSD installation on Raspberry Pi Zero 2 W Rev 1.0 running Raspberry Pi OS 13 Trixie 32-bit over Wi-Fi. When operating multiple controllers, use distinct hostnames or their individual IP addresses.

For V1.3.0 see the [package checks](LICENSE-AUDIT-v1.3.0.md) and [CW and QRZ guide](CW-QRZ-XML.en.md).

**AI CW is optional.** A fresh installation (including `--headless`) or an update checks for a working ONNX Runtime. On Raspberry Pi OS 13 Trixie armhf with Python 3.13, the controller can download and verify 12 Debian packages (~11 MB) for its own account. The operating system packages remain unchanged by this step. If ONNX is unavailable, standard CW works. Reconnect and press **AI CW** to retry. [AI CW](DeepCW-Narrow.md#english) · [MARINE RX](MARINE-RX.md#english)

## 2. Download and transfer the installer

Download [IC-7300_DYE_Controller.run](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run) from the [latest public release](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest) and keep its original filename. If you browse the **Assets** list, select the `.run` file. No GitHub token is required.

Boot the Raspberry Pi and find its IP address. From the PC, in the folder containing the installer, run the following commands. Replace `PI_IP` with the Raspberry Pi address.

```bash
scp IC-7300_DYE_Controller.run ic7300@PI_IP:~/
ssh ic7300@PI_IP
bash IC-7300_DYE_Controller.run --verify
sudo bash IC-7300_DYE_Controller.run
sudo reboot
```

For web-only operation use `sudo bash IC-7300_DYE_Controller.run --headless` before rebooting.

Alternatively, on a Zero 2 W already connected to the network, open an SSH session and download the latest public release directly. A GitHub token is unnecessary.

```bash
curl -fL -o IC-7300_DYE_Controller.run https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run
bash IC-7300_DYE_Controller.run --verify
sudo bash IC-7300_DYE_Controller.run
sudo reboot
```

Since V1.1.6, if the TFT35A overlay cannot be applied, the controller selects a headless profile and remains accessible over the web. Reboot after attaching a display later to retry display detection.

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

Set your amateur-radio callsign before using the official RBN feed. The feed requires a valid login callsign and updates its spot list periodically.

On the web VFO, hover over a digit to highlight it and see the tuning step. Use the wheel on the first digit after the second dot to tune 100 Hz per click.

To check V1.3.0, open **RBN** in CW and select **Globe**. On the 10-inch touchscreen choose **Full** first. Try dragging, zoom to 2× with the wheel or **+**, then restore 1× with **Center**. Open **Who hears me?** to inspect reports for your callsign. The history may be empty at first. [RBN guide](RBN.en.md)

In V1.3.0 the **QRZ** button next to **Wi-Fi** opens XML Callbook settings at `https://PI_IP:8443/qrz`. This is separate from Mini-log and optional. Verify the certificate as described in the [CW and QRZ guide](CW-QRZ-XML.en.md) before entering credentials.

## Zero 2 W verification (V1.1.5)

A fresh SD installation, reboot, Wi-Fi access and anonymous update checking were successful. Software rendering passed for the 480×320 and 1024×600 layouts. With offline reference WAV files, FT8 decoded 20 messages in 7.22 s, FT4 16 in 3.38 s and WSPR Fast 8 beacons in 10.26 s. CW, RTTY, SSTV, MSK144, all four JS8Call speeds and 300-baud AFSK APRS also produced valid decodes. Physical touchscreen, CI-V and USB audio on Zero 2 W remain to be tested, as does continuous JS8Call MULTI reception under load.

After startup, check for **V1.3.0** and refresh the browser with **Ctrl+F5**. In CW RX, look for **CLR** next to the decoder controls. For future updates, including `--headless` installations, verify the Pi certificate and follow the [HTTPS instructions](UPDATES.md). To upgrade from V1.2.0 or earlier, approve this update on the Pi or use SSH.

## 5. Verify the V1.3.0 download

Expected SHA-256 for `IC-7300_DYE_Controller.run`:

```text
bbaa453f6671c605cc02e1de593e91a1727e63dab3f6ee317528b02c863264bd
```

On Raspberry Pi, `sha256sum IC-7300_DYE_Controller.run` displays the hash. The `--verify` option checks the embedded payload and parses the installation script and Python sources. The installer preserves existing data and leaves RF TX disabled by default.
