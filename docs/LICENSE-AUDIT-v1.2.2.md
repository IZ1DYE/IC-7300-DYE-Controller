# IC-7300 DYE Controller V1.2.2 · 2026-12-26

[Release](https://github.com/IZ1DYE/IC-7300-DYE-Controller/releases/tag/v1.2.2) · [V1.2.0](LICENSE-AUDIT-v1.2.0.md) · [Decoder sources](../sources/IC-7300_DYE_Controller_decoder_sources.zip) · [Third-party notices](../THIRD_PARTY_NOTICES.md)

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `IC-7300_DYE_Controller.run` | 8610548 | `1f4fb1ea2032d80cb1234aea29e78b3d35427e577d1961341ef9d60d0a1ae926` |
| `IC-7300_DYE_Controller_decoder_sources.zip` | 25254118 | `030dff2196127a6644c5f91271c522990d968fc9a221f898ec8b931be691ca38` |

## Italiano

L’installer è disponibile soltanto nella Release. Due build locali hanno prodotto lo stesso SHA-256. I 58 file del pacchetto includono le modifiche a CW, RBN e agli aggiornamenti da browser. Rispetto alla V1.2.0, i binari dei decoder, le librerie, l’archivio geografico e lo ZIP dei sorgenti dei decoder sono invariati. Restano aperti i punti della [verifica precedente](LICENSE-AUDIT-v1.2.0.md) su `names.json`, attribuzioni delle librerie statiche e riproducibilità esatta del pacchetto JS8.

Sul contenuto estratto in Ubuntu x86-64 sono passati 93 test e il controllo `--verify`. In una directory temporanea abbiamo provato il passaggio dalla V1.2.0 alla V1.2.2 (da 41 a 43 file), il ripristino, una nuova applicazione e il ripristino automatico dopo un errore HTTPS simulato. La configurazione QRZ e lo storico RBN di prova sono rimasti intatti. Abbiamo verificato la conferma web in Chrome con risposte simulate, compresi password errata, riconnessione e blocco durante TX. Le nuove immagini RBN usano il codice del display con dati simulati. Anche sul Raspberry Pi il comando `--verify` ha confermato il payload della V1.2.2. Il controllo si è svolto in una cartella temporanea, senza installare la release o riavviare servizi.

## English

The installer is available only as a release asset. Two local builds produced the same SHA-256. The 58 packaged files include the CW, RBN and browser update changes. Decoder binaries, libraries, geographic archive and decoder source ZIP are unchanged from V1.2.0. The [previous review](LICENSE-AUDIT-v1.2.0.md) lists outstanding questions about `names.json`, attribution for individual static libraries and exact reproducibility of the JS8 distribution.

All 93 tests and `--verify` passed on the extracted package in Ubuntu x86-64. An isolated test covered upgrading from V1.2.0 to V1.2.2 (41 to 43 files), restoring, reapplying and automatic recovery after a simulated HTTPS failure. Sample QRZ settings and RBN history survived. Chrome tests used simulated responses to exercise browser approval, incorrect passwords, reconnection and the TX guard. The new RBN illustrations use the display code with simulated data. The V1.2.2 installer also passed `--verify` on a Raspberry Pi in a temporary directory, without installation or service restarts.
