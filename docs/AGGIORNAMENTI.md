# Aggiornamenti del controller

[English](UPDATES.md) · [Release GitHub](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases)

## Aggiornamenti dal browser nella V1.3.0

**Se usi la V1.2.0 o una versione precedente**, scarica la V1.3.0 e autorizza l’installazione un’ultima volta sul Raspberry oppure usa la [procedura SSH](#alternativa-ssh). La conferma via web diventa disponibile dopo il riavvio. La versione di prova V1.2.1 la include già.

Dalla V1.2.2 puoi completare i prossimi aggiornamenti anche senza display. La modalità `--headless` include il pannello HTTPS.

1. Apri **Aggiornamenti** e premi **Verifica**. Se la versione installata è aggiornata, hai finito.
2. Quando è disponibile una nuova release stabile, premi **Scarica**. Attendi **Download verificato**. Apri le note della release per consultare l’impronta SHA-256.
3. Premi **Stop** se MARINE RX è attivo. Ferma le sequenze di trasmissione, disattiva il TX automatico, termina le misure e attendi RX. Scegli **Installa via web** anche se è collegato un touch.
4. Il browser apre lo stesso controller in HTTPS sulla porta 8443. Controlla il certificato e la versione proposta. Inserisci la password locale dell’amministratore `ic7300` e premi **Conferma e installa**. Puoi annullare prima della conferma.
5. Lascia la pagina aperta durante la breve interruzione dei servizi. Attendi **Installazione completata** e controlla la nuova versione. Se l’esito rimane incerto, riapri la pagina e verifica la versione prima di riprovare.

Per eseguire tutti i passaggi in HTTPS fin dall’inizio, usa **Apri in HTTPS** oppure `https://NOME_RASPBERRY.local:8443/updates`. Il servizio richiede un account `ic7300` con password personale e permessi amministrativi tramite sudo. La conferma è monouso e dura tre minuti. Dopo tre tentativi in un minuto attendi un minuto. Le release pubbliche non richiedono un token GitHub.

### Certificato del Raspberry

Il certificato predefinito è autofirmato. Prima di inserire la password verifica la sua impronta SHA-256 tramite un canale fidato. All’installazione l’amministratore può leggerla con il comando seguente e conservarla per gli accessi successivi.

```bash
openssl x509 -in ~/.config/ic7300-web/wifi-cert.pem -noout -fingerprint -sha256
```

Se non puoi verificare il certificato o l’impronta è cambiata senza motivo, interrompi la procedura. Accedi al pannello soltanto dalla rete locale fidata.

**AI CW è facoltativo.** L’installazione, anche `--headless`, e l’aggiornamento verificano se ONNX Runtime funziona già. Su Raspberry Pi OS 13 Trixie armhf con Python 3.13, il controller può scaricare e verificare 12 pacchetti Debian (circa 11 MB) per il proprio account. Questa fase lascia invariati i pacchetti di sistema. Se ONNX manca, resta operativo il CW classico. Ripristina la connessione e premi **AI CW** per riprovare. [AI CW](DeepCW-Narrow.md) · [MARINE RX](MARINE-RX.md)

## Dopo il passaggio alla V1.3.0

Ricarica il browser con **Ctrl+F5** e controlla **V1.3.0** sul web e sull’eventuale display. Apri **Aggiornamenti** e premi **Verifica**. Quando la versione installata coincide con l’ultima release, **Scarica** resta disattivato.

In ricezione CW verifica che il testo resti visibile quando cambi tono. Usa [CLR](CW-QRZ-XML.md) solo quando vuoi cancellare tutti i canali. Su Spotpear da 10 pollici apri [RBN](RBN.md) e passa a **Full**. Con abbastanza spot disponibili vedrai 7 righe in vista divisa e 10 a schermo intero.

Le schede CW funzionano anche senza account. Per i dati facoltativi apri **QRZ** accanto a Wi-Fi e segui la [guida al Callbook](CW-QRZ-XML.md).

L’aggiornamento dell’applicazione conserva la configurazione e non installa pacchetti di sistema. Sullo Spotpear, se compare il link del profilo al posto del codice QR, puoi aggiungere la libreria con `sudo apt update && sudo apt install libqrencode4` e riavviare. L’installazione completa con display la include già. Per scambiare CW RX e spettro chiudi prima RBN, DX Cluster e panorama RF.

## Verifica e download

Sul web apri **↑ Aggiornamenti / Updates**. Sul touch premi l'icona **↑** nella barra principale. La verifica avviene anche all'avvio e ogni sei ore, con evidenziazione dell'icona quando è disponibile una nuova versione. Il pannello confronta la versione installata con l'ultima Release GitHub e, quando richiesto, scarica l'installer verificando dimensione e SHA-256 forniti da GitHub.

Il repository pubblico consente la verifica e il download senza token. Per un eventuale repository privato, crea un [fine-grained token GitHub](https://github.com/settings/personal-access-tokens/new) limitato a quel repository e al permesso **Contents: Read-only**. Configuralo come utente `ic7300` via SSH:

```bash
python3 ~/ic7300_updates.py configure
```

Il token viene salvato con accesso limitato all'utente nel Raspberry. Dopo una verifica riuscita compare l'indicatore verde **GitHub connesso**. Le istruzioni per la configurazione sono nascoste quando il token è già presente. Se il repository diventa pubblico, è possibile rimuoverlo usando lo stesso comando e lasciando il campo vuoto.

## Installazione e backup

### Conferma sul display del Raspberry

Con un display compatibile puoi scegliere **Conferma sul touch** e autorizzare l’installazione nella finestra locale del Raspberry. Nella V1.2.0 e nelle versioni precedenti il pulsante si chiama **Installa aggiornamento**. Attendi il riavvio dei servizi e controlla la versione installata.

### Alternativa SSH

Se usi la V1.2.0 o una versione precedente senza display, premi **Scarica** e attendi **Download verificato** prima di usare SSH. Questa alternativa richiede un account amministrativo sul Raspberry con SSH abilitato.

Apri PowerShell o un terminale sul computer e sostituisci `IP_RASPBERRY` con l’indirizzo del controller, senza `http://` e senza `:8080`.

```bash
ssh ic7300@IP_RASPBERRY
```

Dopo l’accesso esegui sul Raspberry i comandi seguenti. Procedi con il riavvio solo se l’aggiornamento è riuscito.

```bash
cd ~/.config/ic7300-web/updates &&
bash IC-7300_DYE_Controller.run --verify &&
sudo bash IC-7300_DYE_Controller.run --update
```

```bash
sudo reboot
```

Alla riconnessione ricarica il browser con **Ctrl+F5** e verifica che la versione installata sia quella prevista.

### Backup automatico

Tutte le procedure salvano una copia dei file esistenti prima della sostituzione. Il controller riavvia i servizi e controlla che il pannello torni in RX. Se la verifica fallisce, ripristina i file precedenti. L’aggiornamento conserva log ADIF, configurazioni, account, immagini, storico personale RBN e profili di rete.

## Ripristino manuale

Per tornare all'applicazione precedente, lascia la radio in RX e usa lo stesso installer:

```bash
cd ~/.config/ic7300-web/updates &&
sudo bash IC-7300_DYE_Controller.run --rollback &&
sudo reboot
```

I backup risiedono in `/var/backups/IC-7300_DYE_Controller/updates`. Il ripristino salva a sua volta la versione corrente. Per modifiche future a dipendenze o servizi di sistema, consulta le note della Release e usa l'installazione completa quando indicato.

## Pubblicazione futura

1. Aggiorna `VERSION` in `app/ic7300_updates.py` ed esegui `python3 tools/build_installer.py`. Il comando genera l'installer in locale e aggiorna il valore SHA-256 nelle due guide di installazione.
2. Verifica il pacchetto sul Raspberry Pi con `bash IC-7300_DYE_Controller.run --verify`. Registra in Git i sorgenti e le guide. Il file `.run` è escluso da Git tramite `.gitignore`.
3. Prepara una bozza di release `vMAJOR.MINOR.PATCH` sul commit verificato. Allega `IC-7300_DYE_Controller.run` con questo nome esatto, aggiungi i sorgenti dei decoder e le note, quindi pubblica la release come ultima versione stabile.
4. Controlla il [download dell'ultima versione](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/latest/download/IC-7300_DYE_Controller.run) e la verifica aggiornamenti sul controller. Il pannello cerca l'installer tra gli allegati della release e verifica dimensione e SHA-256.
