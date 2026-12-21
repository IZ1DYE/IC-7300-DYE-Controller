# Installazione

[English installation guide](INSTALLATION.md) · [README](../README.md)

## 1. Preparazione della microSD

Utilizzare Raspberry Pi Imager e selezionare Raspberry Pi OS 13 Trixie a 32 bit. Impostare nome host, utente locale `ic7300`, una propria password, Wi-Fi e accesso SSH. È necessaria una connessione Internet per scaricare i pacchetti APT.

Il pacchetto include binari armhf. Verificato su Raspberry Pi 3, riuso sul Pi Zero 2 W da collaudare con una nuova installazione.

## 2. Trasferimento e installazione

Scaricare `IC-7300_DYE_Controller.run` dalla [Release GitHub](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest) pubblica. Dal PC, nella cartella dell'installer, sostituire IP_RASPBERRY con l'indirizzo del proprio Raspberry:

```bash
scp IC-7300_DYE_Controller.run ic7300@IP_RASPBERRY:~/
ssh ic7300@IP_RASPBERRY
bash IC-7300_DYE_Controller.run --verify
sudo bash IC-7300_DYE_Controller.run
sudo reboot
```

Per una configurazione solo web, usare `sudo bash IC-7300_DYE_Controller.run --headless` prima del riavvio.

## 3. Connessioni e primo avvio

- Collegare l'IC-7300 tramite USB per CI-V e audio.
- Collegare il display compatibile (Kuman 3,5 pollici, HDMI 10,1 pollici con XPT2046 oppure HDMI 7 pollici con touch USB).
- Selezionare lingua, calibrare il touch se richiesto, impostare nominativo e locator.
- Verificare che il baud rate CI-V corrisponda alla radio (115200 baud predefiniti) e la sorgente DATA MOD sia USB quando necessaria.

## 4. Accesso

Pannello web: `http://IP_RASPBERRY:8080/`.

Configurazione Wi-Fi HTTPS: `https://IP_RASPBERRY:8443/` con certificato locale generato dal dispositivo.

L'hotspot è disattivato inizialmente. Dopo l'attivazione, il pannello è raggiungibile da `http://10.42.0.1:8080/`. La password generata può essere letta localmente da un amministratore con `sudo cat /etc/ic7300/hotspot-password`.

Configurare eventuali account QRZ ed eQSL dal Mini-log.

## 5. Integrità

SHA-256 dell'installer:

```text
36766107c80a78b41f1831f6df9a32d7f5046354ad73aee53a88ee2b7db8a02c
```

La modalità --verify verifica il payload incorporato. L'installazione conserva i dati già presenti e non abilita automaticamente la trasmissione RF.
