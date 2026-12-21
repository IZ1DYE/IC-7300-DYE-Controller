# Aggiornamenti del controller

[English](UPDATES.md) · [Release GitHub](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases)

## Verifica e download

Sul web apri **↑ Aggiornamenti / Updates**. Sul touch premi l'icona **↑** nella barra principale. La verifica avviene anche all'avvio e ogni sei ore, con evidenziazione dell'icona quando è disponibile una nuova versione. Il pannello confronta la versione installata con l'ultima Release GitHub e, quando richiesto, scarica l'installer verificando dimensione e SHA-256 forniti da GitHub.

Il repository pubblico consente la verifica e il download senza token. Per un eventuale repository privato, crea un [fine-grained token GitHub](https://github.com/settings/personal-access-tokens/new) limitato a quel repository e al permesso **Contents: Read-only**. Configuralo come utente `ic7300` via SSH:

```bash
python3 ~/ic7300_updates.py configure
```

Il token viene salvato con accesso limitato all'utente nel Raspberry. Dopo una verifica riuscita compare l'indicatore verde **GitHub connesso**. Le istruzioni per la configurazione sono nascoste quando il token è già presente. Se il repository diventa pubblico, è possibile rimuoverlo usando lo stesso comando e lasciando il campo vuoto.

## Installazione e backup

Quando il pannello indica che il download è verificato, accedi via SSH come `ic7300`. Annulla eventuali sequenze TX, disabilita TX RF e attendi RX.

```bash
cd ~/.config/ic7300-web/updates
bash IC-7300_DYE_Controller.run --verify
sudo bash IC-7300_DYE_Controller.run --update
sudo reboot
```

L'aggiornamento dell'applicazione sostituisce i file software e i binari del controller. Prima del cambio crea un backup con manifest dei file esistenti, ferma i servizi, applica il pacchetto e controlla che il pannello ritorni in RX. Se l'applicazione non torna operativa, ripristina automaticamente i file precedenti. Il riavvio finale ricarica anche il touch. Log ADIF, configurazioni, account, immagini e profili di rete sono conservati.

Da V1.1.4, dopo il download verificato, premi **Installa aggiornamento** sul web oppure sul touch. Conferma nella finestra di autenticazione amministrativa locale del Raspberry. Il controller verifica nuovamente il pacchetto, crea il backup e riavvia le interfacce. Dalla V1.1.6, se il Raspberry è in modalità senza display, il pannello web mostra direttamente la procedura SSH per l'installazione amministrativa. Il profilo del display viene rilevato nuovamente al riavvio.

## Ripristino manuale

Per tornare all'applicazione precedente, lascia la radio in RX e usa lo stesso installer:

```bash
sudo bash IC-7300_DYE_Controller.run --rollback
sudo reboot
```

I backup risiedono in `/var/backups/IC-7300_DYE_Controller/updates`. Il ripristino salva a sua volta la versione corrente. Per modifiche future a dipendenze o servizi di sistema, consulta le note della Release e usa l'installazione completa quando indicato.

## Pubblicazione futura

Aggiorna `VERSION` in `app/ic7300_updates.py`, costruisci l'installer con `python3 tools/build_installer.py`, verifica il pacchetto su Raspberry Pi, registra le modifiche nel repository e crea una Release GitHub `vMAJOR.MINOR.PATCH` con l'asset `IC-7300_DYE_Controller.run` e le note di rilascio. Il pannello interpreta le versioni numeriche e accetta solo Release con installer e checksum SHA-256 validi.
