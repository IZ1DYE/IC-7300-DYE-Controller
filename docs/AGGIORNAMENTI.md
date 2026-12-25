# Aggiornamenti del controller

[English](UPDATES.md) · [Release GitHub](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases)

## Passaggio alla V1.2.0

Dalla V1.1.6, V1.1.7, V1.1.8 o V1.1.9 segui la procedura qui sotto. Dopo il riavvio controlla **V1.2.0** e ricarica il web con **Ctrl+F5**.

Per controllare la V1.2.0, apri **RBN** in CW, poi **Mappamondo**. Sul touch da 10 pollici usa prima **Full**. Prova la rotazione, porta lo zoom a 2× con la rotellina o con **+** e torna a 1× con **Centra**. Apri **Chi mi riceve?** per controllare i rapporti del tuo nominativo. Al primo avvio lo storico può essere vuoto. [Guida RBN](RBN.md)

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

**Con il solo browser puoi verificare e scaricare la V1.2.0.** Per installarla scegli una delle due procedure sotto. Il Raspberry richiede l’autorizzazione di un amministratore. Il token GitHub non serve per la Release pubblica.

Prima di procedere controlla la versione installata e quella disponibile. Se leggi già **V1.2.0** e **Versione aggiornata**, hai finito. Altrimenti attendi **Download verificato**, interrompi le sequenze TX, disattiva la trasmissione automatica e attendi RX. Scegli una sola procedura.

### Con accesso al display del Raspberry

1. Premi **Installa aggiornamento** sul web oppure sul touch.
2. Conferma nella finestra di autenticazione sul Raspberry usando l’account amministrativo locale. Non inserire la password nel pannello radio HTTP.
3. Attendi che il controller verifichi il pacchetto e riavvii le interfacce. Ricarica il browser con **Ctrl+F5** e controlla la versione installata.

### Senza display o con solo accesso remoto

Dopo il download, apri **Installazione SSH** nel pannello web. Senza display la procedura si apre automaticamente. Se il touch è collegato ma sei lontano dalla radio, espandi la stessa sezione senza premere **Installa aggiornamento**.

Occorrono SSH attivo sul Raspberry e un account con permessi amministrativi. Se hai soltanto il browser e SSH non è disponibile, lascia il pacchetto scaricato e attendi l’accesso locale di un amministratore.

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

Entrambe le procedure salvano una copia dei file esistenti prima della sostituzione. Il controller riavvia i servizi e controlla che il pannello torni in RX. Se la verifica fallisce, ripristina i file precedenti. L’aggiornamento conserva log ADIF, configurazioni, account, immagini, storico personale RBN e profili di rete.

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
