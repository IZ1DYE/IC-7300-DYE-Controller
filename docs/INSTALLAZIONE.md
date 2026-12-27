# Installazione

[English installation guide](INSTALLATION.md) · [README](../README.md)

## 1. Preparazione della microSD

Utilizzare Raspberry Pi Imager e selezionare Raspberry Pi OS 13 Trixie a 32 bit. Impostare nome host, utente locale `ic7300`, una propria password, Wi-Fi e accesso SSH. È necessaria una connessione Internet per scaricare i pacchetti APT.

Il pacchetto include binari armhf. I precedenti test di installazione sono stati eseguiti su Raspberry Pi 3 e su Raspberry Pi Zero 2 W Rev 1.0 con microSD nuova, Raspberry Pi OS 13 Trixie 32 bit e connessione Wi-Fi. Se si utilizzano più controller, scegliere un nome host diverso per ogni Raspberry oppure accedere tramite il suo indirizzo IP.

Per la V1.3.0 consulta le [verifiche del pacchetto](LICENSE-AUDIT-v1.3.0.md) e la [guida a CW e QRZ](CW-QRZ-XML.md).

**AI CW è facoltativo.** L’installazione, anche `--headless`, e l’aggiornamento verificano se ONNX Runtime funziona già. Su Raspberry Pi OS 13 Trixie armhf con Python 3.13, il controller può scaricare e verificare 12 pacchetti Debian (circa 11 MB) per il proprio account. Questa fase lascia invariati i pacchetti di sistema. Se ONNX manca, resta operativo il CW classico. Ripristina la connessione e premi **AI CW** per riprovare. [AI CW](DeepCW-Narrow.md) · [MARINE RX](MARINE-RX.md)

## 2. Trasferimento e installazione

Scarica [IC-7300_DYE_Controller.run](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run) dall'[ultima release pubblica](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest) e mantieni il nome originale. Se scarichi manualmente dalla sezione **Assets**, scegli il file `.run`. Non occorre un token GitHub.

Sul PC apri un terminale nella cartella dell'installer. Nei comandi seguenti sostituisci `IP_RASPBERRY` con l'indirizzo del tuo Raspberry.

```bash
scp IC-7300_DYE_Controller.run ic7300@IP_RASPBERRY:~/
ssh ic7300@IP_RASPBERRY
bash IC-7300_DYE_Controller.run --verify
sudo bash IC-7300_DYE_Controller.run
sudo reboot
```

Per una configurazione solo web, usare `sudo bash IC-7300_DYE_Controller.run --headless` prima del riavvio.

In alternativa, sullo Zero 2 W già collegato alla rete, apri SSH e scarica direttamente la release pubblica. Non occorre un token GitHub.

```bash
curl -fL -o IC-7300_DYE_Controller.run https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run
bash IC-7300_DYE_Controller.run --verify
sudo bash IC-7300_DYE_Controller.run
sudo reboot
```

Dalla V1.1.6, se il driver TFT35A non viene applicato, il controller adotta il profilo senza display ed è comunque raggiungibile via web. Per provare un display collegato in un secondo momento, riavviare il Raspberry.

## 3. Connessioni e primo avvio

- Collegare l'IC-7300 tramite USB per CI-V e audio.
- Collegare il display compatibile (Kuman 3,5 pollici, HDMI 10,1 pollici con XPT2046 oppure HDMI 7 pollici con touch USB).
- Selezionare lingua, calibrare il touch se richiesto, impostare nominativo e locator.
- Verificare che il baud rate CI-V corrisponda alla radio (115200 baud predefiniti) e la sorgente DATA MOD sia USB quando necessaria.

## 4. Accesso

Pannello web: `http://IP_RASPBERRY:8080/`.

Configurazione Wi-Fi HTTPS: `https://IP_RASPBERRY:8443/` con certificato locale generato dal dispositivo.

L'hotspot è disattivato inizialmente. Dopo l'attivazione, il pannello è raggiungibile da `http://10.42.0.1:8080/`. La password generata può essere letta localmente da un amministratore con `sudo cat /etc/ic7300/hotspot-password`.

Configura eQSL e la chiave QRZ Logbook nel Mini-log.

Per il feed RBN ufficiale impostare il proprio nominativo radioamatoriale. Il feed attende il login valido e gli spot vengono aggiornati periodicamente.

Sul VFO web, punta una cifra per evidenziarla e leggere il passo. Gira la rotellina sulla prima cifra dopo il secondo punto per spostarti di 100 Hz a scatto.

Per controllare la V1.3.0, apri **RBN** in CW, poi **Mappamondo**. Sul touch da 10 pollici usa prima **Full**. Prova la rotazione, porta lo zoom a 2× con la rotellina o con **+** e torna a 1× con **Centra**. Apri **Chi mi riceve?** per controllare i rapporti del tuo nominativo. Al primo avvio lo storico può essere vuoto. [Guida RBN](RBN.md)

Nella V1.3.0 il pulsante **QRZ** vicino a **Wi-Fi** apre il Callbook XML su `https://IP_RASPBERRY:8443/qrz`. È facoltativo e separato dal Mini-log. Prima di inserire credenziali verifica il certificato come indicato nella [guida a CW e QRZ](CW-QRZ-XML.md).

## Collaudo Zero 2 W (V1.1.5)

Installazione da nuova SD, riavvio, accesso Wi-Fi e verifica degli aggiornamenti senza token completati. Il rendering software è stato verificato sia a 480×320 sia a 1024×600. Su campioni WAV offline, FT8 ha decodificato 20 messaggi in 7,22 s, FT4 16 messaggi in 3,38 s e WSPR Fast 8 beacon in 10,26 s. Anche CW, RTTY, SSTV, MSK144, JS8Call nelle quattro velocità e APRS AFSK 300 baud hanno prodotto decodifiche valide. Il collaudo RF/CI-V, audio USB e touch fisico sullo Zero 2 W è ancora da effettuare; le prestazioni MULTI JS8Call in ascolto continuo richiedono una verifica dedicata.

Dopo l’avvio controlla **V1.3.0** e ricarica il browser con **Ctrl+F5**. In CW RX trovi **CLR** accanto ai comandi del decoder. Per i prossimi aggiornamenti, anche con `--headless`, verifica il certificato del Raspberry e segui la [procedura HTTPS](AGGIORNAMENTI.md). Se stai aggiornando dalla V1.2.0 o precedente, autorizza questo passaggio sul Raspberry o via SSH.

## 5. Integrità della V1.3.0

SHA-256 dell'installer:

```text
bbaa453f6671c605cc02e1de593e91a1727e63dab3f6ee317528b02c863264bd
```

La modalità --verify verifica il payload incorporato. L'installazione conserva i dati già presenti e non abilita automaticamente la trasmissione RF.
