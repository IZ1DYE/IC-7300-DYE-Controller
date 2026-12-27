# IC-7300 DYE Controller V1.3.0

[V1.2.2](LICENSE-AUDIT-v1.2.2.md) · [Decoder sources](../sources/IC-7300_DYE_Controller_decoder_sources.zip) · [Third-party notices](../THIRD_PARTY_NOTICES.md)

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `IC-7300_DYE_Controller.run` | 9456300 | `bbaa453f6671c605cc02e1de593e91a1727e63dab3f6ee317528b02c863264bd` |
| `IC-7300_DYE_Controller_decoder_sources.zip` | 25254118 | `030dff2196127a6644c5f91271c522990d968fc9a221f898ec8b931be691ca38` |

## Italiano

Due build locali hanno prodotto lo stesso SHA-256. Rispetto alla V1.2.2 la V1.3.0 aggiunge 14 file e ne modifica 11, per un totale di 72. Il modello DeepCW Narrow e i relativi metadati e licenza sono inclusi. I pacchetti di ONNX Runtime vengono scaricati a parte solo quando necessario. I binari e lo ZIP dei sorgenti dei decoder nativi restano invariati. Restano aperti i punti della [verifica precedente](LICENSE-AUDIT-v1.2.2.md) su `names.json`, attribuzioni statiche e riproducibilità di JS8.

Il pacchetto estratto ha superato 142 test distinti, 141 su Linux e 125 su Windows. Ogni test escluso su una piattaforma è riuscito sull’altra. In cartelle temporanee abbiamo verificato aggiornamento dalla V1.2.2, ripristino, errore HTTPS e rifiuto di un pacchetto alterato. In Chrome abbiamo provato la rotellina sul VFO, i comandi CW, i tre modi MARINE RX e la conferma web con risposte simulate. I 12 pacchetti facoltativi per ONNX Runtime hanno superato la verifica delle dimensioni e dell’impronta SHA-256.

L’installer ha superato `--verify` su Linux e in memoria su Raspberry Pi 3 A+. La prova in ricezione del passo da 100 Hz ha usato il controller di sviluppo. Per MARINE RX mostriamo solo il menu Modo. Restano da provare un’installazione su microSD vuota e un aggiornamento dei servizi in uso.

## English

Two local builds produced an identical installer. V1.3.0 adds 14 files and changes 11 compared with V1.2.2, for 72 files in total. The DeepCW Narrow model, metadata and licence are included. ONNX Runtime packages are retrieved separately if needed. Native decoder binaries and the source archive are unchanged. The [previous review](LICENSE-AUDIT-v1.2.2.md) lists outstanding questions about `names.json`, static library attribution and exact JS8 reproducibility.

The extracted package passed 142 distinct tests, with 141 passing on Linux and 125 on Windows. Every test skipped on one platform passed on the other. Isolated tests covered upgrading from V1.2.2, restoring the previous version, handling an HTTPS failure and rejecting a modified installer. Chrome tests exercised VFO wheel tuning, CW controls, the three MARINE RX modes and web confirmation with simulated responses. All 12 optional ONNX Runtime packages passed size and SHA-256 checks.

The installer passed `--verify` on Linux and in RAM on a Raspberry Pi 3 A+. The 100 Hz receive-only tuning test used the development controller. The only MARINE RX illustration shows the Mode menu. A fresh microSD installation and a live service upgrade remain untested.
