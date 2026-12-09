TITLE = "ASM-001 - Crack the Password"
DESCRIPTION = "A recovered toy password checker uses x86-style instructions. Inspect the target bytes and trace the comparisons. Recover the six-character input and submit NEXIS{password}. No Docker required."
HINTS = ("Track EAX and ECX. ECX indexes the input.", "XOR is reversible: applying the same key twice restores the original byte.", "Compare each transformed input byte with the corresponding target byte. Reverse the transformation for all six positions.")
KNOWLEDGE = " ".join(HINTS)
TARGET = bytes([121, 114, 111, 98, 100, 0])
KEY = 0x37

def expected_flag():
    return "NEXIS{" + bytes(x ^ KEY for x in TARGET).decode("ascii") + "}"
