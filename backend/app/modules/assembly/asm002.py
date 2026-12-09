TITLE = "ASM-002 - The Broken License"
DESCRIPTION = "Recover an eight-character license by tracing registers, stack calls, memory, byte rotation and a weighted checksum. Submit NEXIS{license}. No Docker required."
TARGET = [79, 120, 225, 210, 147, 199, 40, 30]
CHECKSUM = 2462
HINTS = ("Derive BL from the first two instructions and follow the call stack.", "Undo the two additions modulo 256, rotate right by three, then XOR with BL.", "Recover all eight bytes and verify the weighted ASCII sum using the original bytes saved on the stack.")
KNOWLEDGE = " ".join(HINTS)
def expected_flag():
    out = []
    for i, v in enumerate(TARGET):
        x = (v-i-7)&255
        out.append((((x>>3)|(x<<5))&255)^0x5a)
    assert sum((i+1)*v for i,v in enumerate(out)) == CHECKSUM
    return "NEXIS{"+bytes(out).decode("ascii")+"}"
