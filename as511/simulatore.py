"""PLC S5 simulato minimo per provare la libreria senza macchina (ascolta su TCP, usare "socket://host:porta").
Implementa 0x18, 0x1A, 0x04 e 0x03 su una memoria da 64 KB. Dati inventati, nessun dato di macchine reali."""
import socket, threading

DLE, STX, ETX, EOT, ACK = 0x10, 2, 3, 4, 6


class PlcSimulato:
    def __init__(self, porta=0):
        self.mem = bytearray(65536)
        self.db = {}          # numero blocco -> (indirizzo, lunghezza in byte)
        self.scritture = []   # (indirizzo, dati) ricevuti con la funzione 0x03
        self._s = socket.socket()
        self._s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._s.bind(("127.0.0.1", porta))
        self._s.listen(1)
        self.porta = self._s.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def chiudi(self):
        self._s.close()

    def _serve(self):
        try:
            c, _ = self._s.accept()
        except OSError:
            return
        c.settimeout(2)
        try:
            while True:
                self._transazione(c)
        except (OSError, EOFError, KeyError):
            c.close()

    @staticmethod
    def _rd(c, n=1):
        b = b""
        while len(b) < n:
            x = c.recv(n - len(b))
            if not x:
                raise EOFError
            b += x
        return b

    def _transazione(self, c):
        assert self._rd(c)[0] == STX
        c.sendall(bytes([DLE, ACK]))
        fn = self._rd(c)[0]
        c.sendall(bytes([STX]))
        self._rd(c, 2)                       # DLE ACK
        c.sendall(bytes([0x16, DLE, ETX]))
        self._rd(c, 2)                       # DLE ACK
        msg, esc = bytearray(), False
        while True:
            x = self._rd(c)[0]
            if esc:
                esc = False
                if x == EOT:
                    break
                msg.append(x)
            elif x == DLE:
                esc = True
            else:
                msg.append(x)
        c.sendall(bytes([DLE, ACK]))
        dati = self._esegui(fn, bytes(msg))
        if fn not in (3, 7, 9):
            c.sendall(bytes([STX]))
            self._rd(c, 2)
            c.sendall(dati.replace(b"\x10", b"\x10\x10") + bytes([DLE, ETX]))
            self._rd(c, 2)
        c.sendall(bytes([STX]))
        self._rd(c, 2)
        c.sendall(bytes([0x12, DLE, ETX]))
        self._rd(c, 2)

    def _esegui(self, fn, msg):
        if fn == 0x18:
            d = bytearray(45)
            for k, v in enumerate((0x1000, 0x1100, 0x1200, 0x1300, 0x1400, 0x1500)):
                d[5 + 2 * k], d[6 + 2 * k] = v >> 8, v & 255
            return bytes(d)
        if fn == 0x1A:
            ind, lung = self.db[msg[1]]
            p = (lung // 2) + 5
            return bytes([0, ind >> 8, ind & 255, 0x70, 0x70, 0x41, msg[1], 0, 0, 0, 0, p >> 8, p & 255])
        if fn == 4:
            a, b = msg[0] << 8 | msg[1], msg[2] << 8 | msg[3]
            return bytes(5) + bytes(self.mem[a:b + 1])
        if fn == 3:
            a = msg[0] << 8 | msg[1]
            self.scritture.append((a, msg[2:]))
            self.mem[a:a + len(msg) - 2] = msg[2:]
            return b""
        raise EOFError
