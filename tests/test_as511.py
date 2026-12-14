import pytest
from as511 import AS511, Errore
from as511.simulatore import PlcSimulato


@pytest.fixture
def plc():
    s = PlcSimulato()
    s.db[4] = (0x2000, 20)
    s.mem[0x2000:0x2004] = bytes([1, 0x10, 3, 4])      # contiene un DLE (0x10): prova il raddoppio
    p = AS511(f"socket://127.0.0.1:{s.porta}")
    yield s, p
    p.close()
    s.chiudi()


def test_sysinfo(plc):
    assert plc[1].sysinfo()["PAE"] == 0x1000


def test_indirizzo_e_lettura_db(plc):
    s, p = plc
    assert p.indirizzo_db(4) == (0x2000, 20)
    assert p.leggi_db(4, 0, 4) == bytes([1, 0x10, 3, 4])


def test_scrittura(plc):
    s, p = plc
    p.scrivi_byte(0x2010, bytes([0x10, 0x10, 7]))
    assert s.scritture == [(0x2010, bytes([0x10, 0x10, 7]))]
    assert p.leggi_byte(0x2010, 3) == bytes([0x10, 0x10, 7])


def test_errore_con_byte_grezzi(plc):
    s, p = plc
    with pytest.raises(Exception):
        p.indirizzo_db(9)                               # DB inesistente: il simulatore chiude


def test_nomi_inglesi(plc):
    import as511
    s, p = plc
    assert as511.Error is as511.Errore
    assert p.db_address(4) == (0x2000, 20)
    assert p.read_db(4, 0, 4) == p.read_bytes(0x2000, 4)
    p.write_bytes(0x2010, b"\x05")
    assert p.read_bytes(0x2010, 1) == b"\x05"
