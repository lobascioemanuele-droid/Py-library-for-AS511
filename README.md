# Py library for AS511

Python client for the **AS511** programming-port protocol of Siemens SIMATIC **S5** PLCs (tested on an **S5-100U**), built on `pyserial`.
It reads and writes PLC memory, finds the address of a data block (DB) and reads the size of the memory areas.
It also ships a **simulated PLC** for trying things without a machine, and a [byte-by-byte protocol document](docs/PROTOCOLLO_AS511.md) (in Italian).

> Independent project, **not affiliated with Siemens**. "Siemens", "SIMATIC", "S5" and "AS511" are names of their respective owners, used here only to say which devices the library works with.

## Warning
The write function (`write_bytes` / `scrivi_byte`, AS511 function 0x03) changes the PLC memory. On a running machine it can be **dangerous**. The software is provided **"as is", without any warranty**: whoever uses it is solely responsible. Before writing, try it on the simulator and back up your data.

## Install
The library is published on **PyPI**, the official Python package index: [pypi.org/project/AS511-EL](https://pypi.org/project/AS511-EL/). The name on PyPI is `AS511-EL`, but in code you import it as `as511`. `pip` also installs `pyserial` for you.
```
pip install AS511-EL
# or the latest development version from GitHub (it may be newer than the PyPI one):
pip install git+https://github.com/lobascioemanuele-droid/Py-library-for-AS511
```
From source: `pip install .` · tests: `pip install pytest && pytest`. Requires Python 3.9 or newer.

## Quick start
```python
from as511 import AS511, Error

p = AS511("COM1")                   # 9600 baud, 8E1; use "socket://127.0.0.1:5000" for a simulator
try:
    addr, length = p.db_address(4)  # address and length (bytes) of data block 4
    data = p.read_bytes(addr, 54)
except Error as e:
    print("PLC:", e)                # the message contains the raw bytes
finally:
    p.close()
```
Serial link: 9600 baud, 8 data bits, even parity, 1 stop bit, DTR on and RTS off (already the constructor defaults). The Siemens 6ES5 734-1BD20 adapter is powered by the control lines.

## Methods
Every method has an English name and an Italian one (the code base is Italian); they are the same function.

| Method (Italian alias) | AS511 function | What it does |
|---|---|---|
| `sysinfo()` | 0x18 | sizes of the PLC areas (inputs, outputs, flags, timers, counters) |
| `db_address(n)` (`indirizzo_db`) | 0x1A | address and length in bytes of data block `n` |
| `read_bytes(start, count)` (`leggi_byte`) | 0x04 | reads memory |
| `read_db(n, offset, count)` (`leggi_db`) | 0x1A + 0x04 | reads inside a data block |
| `write_bytes(start, data)` (`scrivi_byte`) | 0x03 | **writes** memory (see the warning) |

The exception is `Error` (alias `Errore`). Wrong arguments (address outside 0–65535, empty data, block number outside 0–255) raise `ValueError` before anything is sent to the PLC. A reply longer than the 64 KB of S5 memory is cut off with `Error`.

## Try it without a machine
```python
from as511 import AS511
from as511.simulatore import PlcSimulato

plc = PlcSimulato(); plc.db[1] = (0x2000, 20)
p = AS511(f"socket://127.0.0.1:{plc.porta}")
print(p.sysinfo())
```

## Contributing
**Pull requests are welcome**, including for the write side. I review and approve each one myself. A change to the protocol must come with a test (on the simulator, or with a capture of real bytes) and must not remove the checks on received bytes. If you tried the library on another S5 model, please open an issue with the bytes exchanged.

## License
GNU LGPL 2.1 or later (file `LICENSE`). The protocol sequence is derived from libnodave: see `NOTICE`.
