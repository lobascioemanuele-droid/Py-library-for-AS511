# Protocollo AS511 e libreria Python `as511`

Documento ricavato dal codice di `as511/__init__.py`.

> **Attenzione:** la funzione 0x03 scrive nella memoria del PLC. Con una macchina in marcia può essere pericoloso: usala solo se sai cosa stai facendo.

## 1. Collegamento fisico

| Parametro | Valore |
|---|---|
| Porta | porta seriale (anche un adattatore USB/seriale) → adattatore Siemens 6ES5 734-1BD20 → porta di programmazione del PLC (S5-100U) |
| Velocità | 9600 baud |
| Formato | 8 bit dati, parità **pari (E)**, 1 bit di stop |
| Linee di controllo | DTR **acceso**, RTS **spento** (l'adattatore si alimenta dalle linee) |
| Attesa all'apertura | 0,3 s, poi si svuota il buffer di ingresso |
| Timeout di lettura | 2 s per ogni lettura |

`porta` accetta anche `socket://127.0.0.1:5000` (la libreria usa `serial.serial_for_url`): è il modo per provarla sul simulatore `as511.simulatore`.

## 2. Caratteri di controllo

| Nome | Byte | Uso |
|---|---|---|
| STX | `02` | inizio / richiesta di collegamento |
| ETX | `03` | fine blocco (sempre preceduto da DLE) |
| EOT | `04` | fine del messaggio inviato dal PC (preceduto da DLE) |
| ACK | `06` | conferma (preceduto da DLE) |
| DLE | `10` | carattere di escape |

**Raddoppio del DLE.** Dentro i dati un byte `10` viene trasmesso come `10 10`. Il PC lo fa sul messaggio che invia (`dle_dup`); in ricezione `_leggi_blocco` toglie il raddoppio e riconosce la fine del blocco da `10 03`.

## 3. La transazione (`transazione(fn, msg)`)

Ogni operazione è una transazione di questa forma. «PC» è la libreria, «PLC» è la macchina.

| # | Direzione | Byte | Significato |
|---|---|---|---|
| 1 | PC → PLC | `02` | richiesta di collegamento |
| 2 | PLC → PC | `10 06` | il PLC risponde |
| 3 | PC → PLC | `fn` | codice funzione (1 byte) |
| 4 | PLC → PC | `02` | il PLC accetta |
| 5 | PC → PLC | `10 06` | conferma |
| 6 | PLC → PC | `16 10 03` | accettazione della funzione |
| 7 | PC → PLC | `10 06` + *msg* (con DLE raddoppiati) + `10 04` | messaggio con i parametri |
| 8 | PLC → PC | `10 06` | conferma del messaggio |
| 9 | PLC → PC | `02` | **solo se `fn` non è 3, 7, 9**: inizia la risposta con i dati |
| 10 | PC → PLC | `10 06` | conferma |
| 11 | PLC → PC | *dati* (DLE raddoppiati) + `10 03` | blocco dati |
| 12 | PC → PLC | `10 06` | conferma |
| 13 | PLC → PC | `02` | inizio chiusura |
| 14 | PC → PLC | `10 06` | conferma |
| 15 | PLC → PC | `12 10 03` | fine transazione |
| 16 | PC → PLC | `10 06` | conferma finale |

I passi 9-12 mancano per le funzioni che non restituiscono dati (3 = scrittura, 7, 9): la risposta passa dal passo 8 direttamente al 13.

Ogni attesa confronta i byte ricevuti con quelli previsti (`_attendi`). Se differiscono, o se scade il timeout, la libreria solleva `Errore` con il passo, i byte attesi e quelli ricevuti (oppure «nulla (timeout)»). `_leggi_blocco` solleva «timeout leggendo i dati» se il blocco non si chiude.

### Esempio: lettura di 4 byte a 0x2000

PC invia il messaggio `20 00 20 03` (inizio e fine, entrambi inclusi):

```
TX 02
RX 10 06
TX 04                      (codice funzione 04)
RX 02
TX 10 06
RX 16 10 03
TX 10 06 20 00 20 03 10 04
RX 10 06
RX 02
TX 10 06
RX 00 00 00 00 00 d0 d1 d2 d3 10 03     (5 byte a zero + 4 dati)
TX 10 06
RX 02
TX 10 06
RX 12 10 03
TX 10 06
```

Il registro completo di una sessione si ottiene passando `log=print` al costruttore: ogni riga è `TX …` o `RX …` con il commento del passo.

## 4. Funzioni implementate

| Codice | Nome nel codice | Messaggio inviato | Risposta (dati) | Uso |
|---|---|---|---|---|
| `0x18` | `FN_SYSINFO` | vuoto | 45 byte sul S5-100U | dimensioni delle aree del PLC |
| `0x1A` | `FN_BLOCK_ADDR` | `01 nn` (area DB, numero blocco) | almeno 13 byte | indirizzo e lunghezza del blocco dati |
| `0x04` | `FN_READ` | `inizio_H inizio_L fine_H fine_L` | 5 byte a zero + i dati richiesti | lettura di memoria |
| `0x03` | scrittura  | `inizio_H inizio_L` + dati | nessuno | scrittura di memoria: **solo con la macchina ferma** |

Gli indirizzi sono interi a 16 bit big-endian. `fine = inizio + quanti - 1` (estremo incluso).

### 4.1 `sysinfo()` → dict

Risposta di 45 byte. Si leggono parole big-endian agli offset 5, 7, 9, 11, 13, 15: `PAE`, `PAA`, `merker`, `timer`, `contatori`, `sistema`. Il controllo richiede almeno 17 byte.

> **Lunghezze.** Una libreria scritta per altri modelli si aspetta 47 byte; l'S5-100U risponde con 45. Controlla le firme dei campi, non la lunghezza esatta.

### 4.2 `indirizzo_db(n)` → (indirizzo, lunghezza in byte)

Invia `01 n`. La risposta valida ha almeno 13 byte e questa firma:

| Offset | Valore | Significato |
|---|---|---|
| 0 | `00` | |
| 1-2 | indirizzo (big-endian) | **indirizzo di partenza del DB** nella memoria |
| 3-4 | `70 70` | firma |
| 5 | `0x40 + 1` = `41` | firma area DB |
| 6 | `n` | numero del blocco richiesto |
| 11-12 | parole (big-endian) | lunghezza in parole **più 5** di intestazione |

La lunghezza restituita è `(parole - 5) × 2` byte. Se la firma non corrisponde la libreria solleva `Errore` con i byte ricevuti.


### 4.3 `leggi_byte(inizio, quanti)` → bytes

Invia gli indirizzi di inizio e fine. La risposta deve avere almeno `quanti + 5` byte e i primi 5 devono essere a zero; i dati sono i `quanti` byte successivi. Altrimenti `Errore("risposta lettura non valida (N byte)")`.

### 4.4 `leggi_db(n, offset, quanti)`

Scorciatoia: chiama `indirizzo_db(n)` e poi `leggi_byte(indirizzo + offset, quanti)`. Sono due transazioni.

### 4.5 `scrivi_byte(inizio, dati)`

Funzione `03`, messaggio `inizio_H inizio_L` + dati; nessun dato in risposta. 

## 5. Uso della libreria

```python
from as511 import AS511, Errore

p = AS511("COM1")                         # oppure "socket://127.0.0.1:5000"
try:
    ind, lung = p.indirizzo_db(4)
    b = p.leggi_byte(ind, 54)              # 27 parole del DB4
    parole = [b[i] << 8 | b[i + 1] for i in range(0, len(b), 2)]
except Errore as e:
    print("PLC:", e)                       # contiene i byte grezzi
finally:
    p.close()
```

Costruttore: `AS511(porta="COM1", baud=9600, parity="E", dtr=True, rts=False, timeout=2.0, log=None)`. `log` è una funzione che riceve ogni riga di registro.


## 6. Cosa vale la pena sapere

- **Una transazione alla volta.** La libreria non è thread-safe.
- **Dopo un errore** chiudi e riapri la porta.
- **Interpretazione dei dati:** il significato delle parole di un DB dipende dal programma del PLC, non dal protocollo.
- **Verificato** su un S5-100U vero (solo lettura: sysinfo, indirizzo DB, lettura memoria); la scrittura 0x03 è provata solo sul simulatore incluso.
- **Non verificato qui:** i codici 7 e 9 sono nella libreria solo come funzioni «senza dati»; non sono usati dal programma e non so a quale operazione corrispondano.
