"""Client AS511 (porta di programmazione Siemens S5, es. S5-100U) in Python.

Funzioni: sysinfo (0x18), indirizzo di un DB (0x1A), lettura memoria (0x04) e scrittura memoria (0x03).
ATTENZIONE: la scrittura modifica la memoria del PLC; non usarla con la macchina in marcia.

Copyright (C) 2026 Emanuele Lobascio. Licenza: GNU LGPL 2.1 o successiva (vedi LICENSE).
La sequenza della transazione AS511 e' ricavata da libnodave (Thomas Hergenhahn, parti S5 di Andrew Rostovtsew,
LGPL 2) e verificata sul comportamento di un programma DOS originale: vedi NOTICE.
Non affiliato a Siemens."""
import time
import serial

DLE, STX, ETX, EOT, ACK = 0x10, 0x02, 0x03, 0x04, 0x06
FN_SYSINFO, FN_BLOCK_ADDR, FN_READ = 0x18, 0x1A, 0x04
AREA_DB = 1
MAX_DATI = 0x10000 + 16   # massimo di byte accettati in un blocco di risposta (la memoria S5 e' di 64 KB)


def _indirizzo(x, nome):
    if not isinstance(x, int) or not 0 <= x <= 0xFFFF:
        raise ValueError(f"{nome} deve essere un intero tra 0 e 65535, ricevuto {x!r}")


class Errore(Exception):
    pass


def dle_dup(b: bytes) -> bytes:
    return b.replace(b"\x10", b"\x10\x10")


class AS511:
    def __init__(self, porta="COM1", baud=9600, parity="E", dtr=True, rts=False, timeout=2.0, log=None):
        self.log = log or (lambda m: None)
        self.timeout = timeout
        # serial_for_url accetta sia "COM1" sia "socket://host:porta" (per provare col simulatore)
        self.ser = serial.serial_for_url(porta, baudrate=baud, bytesize=8, parity=parity,
                                         stopbits=1, timeout=timeout, do_not_open=True)
        self.ser.dtr = dtr
        self.ser.rts = rts
        self.ser.open()
        self.ser.dtr = dtr
        self.ser.rts = rts
        time.sleep(0.3)  # lascia alimentarsi l'adattatore
        self.ser.reset_input_buffer()

    def close(self):
        self.ser.close()

    def _tx(self, b: bytes, nota=""):
        self.ser.write(b)
        self.ser.flush()
        self.log(f"TX {b.hex(' ')}  {nota}")

    def _rx(self, n: int, nota="") -> bytes:
        b = self.ser.read(n)
        self.log(f"RX {b.hex(' ') or '(nulla)'}  {nota}")
        return b

    def _attendi(self, atteso: bytes, nota):
        b = self._rx(len(atteso), nota)
        if b != atteso:
            raise Errore(f"{nota}: atteso {atteso.hex(' ')}, ricevuto {b.hex(' ') or 'nulla (timeout)'}")

    def _leggi_blocco(self) -> bytes:
        out, esc = bytearray(), False
        while True:
            c = self.ser.read(1)
            if not c:
                raise Errore("timeout leggendo i dati")
            if len(out) > MAX_DATI:
                raise Errore(f"risposta troppo lunga (oltre {MAX_DATI} byte): interrotta")
            x = c[0]
            if esc:
                esc = False
                if x == ETX:
                    self.log(f"RX dati {len(out)} byte")
                    return bytes(out)
                out.append(x)  # DLE DLE -> DLE
            elif x == DLE:
                esc = True
            else:
                out.append(x)

    def transazione(self, fn: int, msg: bytes = b"") -> bytes:
        self._tx(bytes([STX]), "richiesta collegamento")
        self._attendi(bytes([DLE, ACK]), "risposta PLC (DLE ACK)")
        self._tx(bytes([fn]), f"codice funzione {fn:02x}")
        self._attendi(bytes([STX]), "STX dal PLC")
        self._tx(bytes([DLE, ACK]))
        self._attendi(bytes([0x16, DLE, ETX]), "accettazione")
        self._tx(bytes([DLE, ACK]) + dle_dup(msg) + bytes([DLE, EOT]), "messaggio")
        self._attendi(bytes([DLE, ACK]), "ACK messaggio")
        dati = b""
        if fn not in (3, 7, 9):
            self._attendi(bytes([STX]), "STX prima dei dati")
            self._tx(bytes([DLE, ACK]))
            dati = self._leggi_blocco()
            self._tx(bytes([DLE, ACK]))
        self._attendi(bytes([STX]), "STX fine")
        self._tx(bytes([DLE, ACK]))
        self._attendi(bytes([0x12, DLE, ETX]), "fine transazione")
        self._tx(bytes([DLE, ACK]))
        return dati

    def sysinfo(self) -> dict:
        d = self.transazione(FN_SYSINFO)
        if len(d) < 17:  # l'S5-100U risponde con 45 byte (non 47+)
            raise Errore(f"risposta sysinfo troppo corta ({len(d)} byte): {d.hex(' ')}")
        w = lambda i: d[i] << 8 | d[i + 1]
        return dict(PAE=w(5), PAA=w(7), merker=w(9), timer=w(11), contatori=w(13), sistema=w(15))

    def indirizzo_db(self, n: int) -> tuple[int, int]:
        if not isinstance(n, int) or not 0 <= n <= 255:
            raise ValueError(f"numero del blocco tra 0 e 255, ricevuto {n!r}")
        d = self.transazione(FN_BLOCK_ADDR, bytes([AREA_DB, n]))
        if len(d) < 13 or d[0] != 0 or d[3] != 0x70 or d[4] != 0x70 or d[5] != 0x40 + AREA_DB or d[6] != n:
            raise Errore(f"firma indirizzo DB{n} non valida: {d.hex(' ')}")
        return d[1] << 8 | d[2], ((d[11] << 8 | d[12]) - 5) * 2  # indirizzo, lunghezza in byte

    def leggi_byte(self, inizio: int, quanti: int) -> bytes:
        _indirizzo(inizio, "inizio")
        if not isinstance(quanti, int) or quanti < 1:
            raise ValueError(f"quanti deve essere un intero >= 1, ricevuto {quanti!r}")
        fine = inizio + quanti - 1
        _indirizzo(fine, "inizio + quanti - 1")
        d = self.transazione(FN_READ, bytes([inizio >> 8, inizio & 255, fine >> 8, fine & 255]))
        if len(d) < quanti + 5 or d[:5] != bytes(5):
            raise Errore(f"risposta lettura non valida ({len(d)} byte)")
        return d[5:5 + quanti]

    def scrivi_byte(self, inizio: int, dati: bytes):
        """Funzione 03. ATTENZIONE: scrive nella memoria del PLC (solo con la macchina ferma). Controlla che indirizzi e lunghezza stiano nei 64 KB."""
        _indirizzo(inizio, "inizio")
        dati = bytes(dati)
        if not dati:
            raise ValueError("dati vuoti: niente da scrivere")
        _indirizzo(inizio + len(dati) - 1, "inizio + lunghezza - 1")
        self.transazione(3, bytes([inizio >> 8, inizio & 255]) + dati)

    def leggi_db(self, n: int, offset: int, quanti: int) -> bytes:
        ind, _ = self.indirizzo_db(n)
        return self.leggi_byte(ind + offset, quanti)

    # Nomi in inglese (stessi metodi): English names for the same methods
    db_address = indirizzo_db
    read_bytes = leggi_byte
    read_db = leggi_db
    write_bytes = scrivi_byte
    transaction = transazione


Error = Errore  # English name of the exception
