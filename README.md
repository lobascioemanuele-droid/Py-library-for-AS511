# Py library for AS511 — libreria Python per la porta di programmazione Siemens S5

Client del protocollo **AS511** (porta di programmazione dei PLC Siemens SIMATIC S5, provato su **S5-100U**) in Python con `pyserial`:
legge e scrive la memoria del PLC, ricava l'indirizzo di un blocco dati, legge le dimensioni delle aree.
Include un **PLC simulato** per provare senza macchina e il [documento del protocollo](docs/PROTOCOLLO_AS511.md) byte per byte.

> Progetto indipendente, **non affiliato a Siemens**. «Siemens», «SIMATIC», «S5» e «AS511» sono nomi dei rispettivi titolari, citati solo per dire con quali apparecchi funziona.

## Avviso
La funzione di scrittura (`scrivi_byte`, 0x03) modifica la memoria del PLC. Su una macchina in marcia può essere **pericolosa**. Il software è fornito **«così com'è», senza alcuna garanzia**: chi lo usa ne è l'unico responsabile. Prima di scrivere, prova sul simulatore e fai una copia dei dati.

## Uso
```python
from as511 import AS511, Errore      # also: from as511 import Error

p = AS511("COM1")                   # 9600 baud, 8E1; "socket://127.0.0.1:5000" per il simulatore
try:
    ind, lung = p.indirizzo_db(4)
    dati = p.leggi_byte(ind, 54)
except Errore as e:
    print("PLC:", e)                # contiene i byte grezzi
finally:
    p.close()
```
Il pacchetto si importa come `as511`. Metodi ed eccezione hanno anche nomi inglesi (`Error`, `read_bytes`, `write_bytes`, `read_db`, `db_address`).

Collegamento: 9600 baud, 8 bit, parità pari, 1 bit di stop, DTR acceso e RTS spento (valori già impostati nel costruttore); l'adattatore Siemens 6ES5 734-1BD20 prende l'alimentazione dalle linee.

## Funzioni
| Metodo (English alias) | Funzione AS511 | Cosa fa |
|---|---|---|
| `sysinfo()` | 0x18 | dimensioni delle aree del PLC (ingressi, uscite, merker, timer, contatori) |
| `indirizzo_db(n)` (`db_address`) | 0x1A | indirizzo e lunghezza in byte del blocco dati `n` |
| `leggi_byte(inizio, quanti)` (`read_bytes`) | 0x04 | legge la memoria |
| `leggi_db(n, offset, quanti)` (`read_db`) | 0x1A + 0x04 | legge dentro un blocco dati |
| `scrivi_byte(inizio, dati)` (`write_bytes`) | 0x03 | **scrive** la memoria (vedi avviso) |

Per provare senza macchina:
```python
from as511 import AS511
from as511.simulatore import PlcSimulato

plc = PlcSimulato(); plc.db[1] = (0x2000, 20)
p = AS511(f"socket://127.0.0.1:{plc.porta}")
print(p.sysinfo())
```

## Installazione
La libreria è pubblicata su **PyPI** (il catalogo ufficiale dei pacchetti Python): [pypi.org/project/AS511-EL](https://pypi.org/project/AS511-EL/). Il nome su PyPI è `AS511-EL`, ma nel codice si importa come `as511`. Per installarla basta `pip`, che scarica anche `pyserial`:
```
pip install AS511-EL
# oppure l'ultima versione di sviluppo da GitHub (può essere più recente di quella su PyPI):
pip install git+https://github.com/lobascioemanuele-droid/Py-library-for-AS511
```
Da sorgente: `pip install .` · prove: `pip install pytest && pytest`. Serve Python 3.9 o più recente e `pyserial` (si installa da solo).

## Contribuire
Le **pull request sono benvenute**, anche per la parte di scrittura. Le approvo io, una per una: ogni modifica al protocollo va accompagnata da una prova (sul simulatore o con la cattura dei byte reali) e non deve togliere i controlli sui byte ricevuti. Se hai provato la libreria su un altro modello di PLC S5, dimmelo aprendo una issue con i byte scambiati.

## Licenza
GNU LGPL 2.1 o successiva (file `LICENSE`). La sequenza del protocollo deriva da libnodave: vedi `NOTICE`.

---
### English summary
**Py library for AS511** — Python client for the Siemens S5 **AS511** programming-port protocol (tested on an S5-100U): read/write PLC memory, block addresses, system info; includes a simulated PLC and a byte-level protocol document. Independent project, not affiliated with Siemens. Writing to a PLC can be dangerous: provided "as is", without warranty. Pull requests welcome, reviewed one by one by the maintainer. LGPL-2.1-or-later; protocol sequence derived from libnodave (see `NOTICE`). Install it with `pip install AS511-EL` ([PyPI](https://pypi.org/project/AS511-EL/)) and import it as `as511`; every method has an English name: `read_bytes`, `write_bytes`, `read_db`, `db_address`, exception `Error`.
