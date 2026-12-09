from app.modules.assembly.asm002 import expected_flag, TARGET, CHECKSUM, HINTS

def test_inverse():
    key = expected_flag()[6:-1]
    assert len(key)==8
    for i,c in enumerate(key):
        x=ord(c)^0x5a
        assert (((((x<<3)|(x>>5))&255)+i+7)&255)==TARGET[i]

def test_checksum():
    assert sum((i+1)*ord(c) for i,c in enumerate(expected_flag()[6:-1]))==CHECKSUM

def test_hints():
    assert all(expected_flag()[6:-1] not in h for h in HINTS)
