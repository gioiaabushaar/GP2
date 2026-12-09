from app.modules.assembly.asm001 import TARGET, KEY, expected_flag, HINTS

def test_password():
    assert expected_flag() == "NEXIS{NEXUS7}"

def test_transform():
    assert bytes(x ^ KEY for x in b"NEXUS7") == TARGET

def test_hints():
    assert all("NEXUS7" not in h for h in HINTS)
