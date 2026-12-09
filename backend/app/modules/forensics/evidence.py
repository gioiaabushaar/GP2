import hashlib

TITLE = "DF-001 - Evidence Integrity"
ORIGINAL = b"Case DF-001 | Item USB-07 | Custody status: sealed"
EVIDENCE = b"Case DF-001 | Item USB-07 | Custody status: opened"
DESCRIPTION = (
    "A synthetic USB custody record was collected for a forensic investigation. "
    "Download evidence.txt and original_hash.txt. Calculate the SHA-256 of evidence.txt "
    "and compare it with the recorded original digest. Submit NEXIS{status_digest}, "
    "where status is intact or modified and digest is the full lowercase SHA-256 of evidence.txt. "
    "No Docker container is required."
)
HINTS = (
    "A cryptographic digest is a fingerprint of the exact bytes of a file. Even a small change affects it.",
    "Use the SHA-256 calculator on evidence.txt, not on original_hash.txt. Compare the resulting hexadecimal digest with the reference.",
    "If the two digests differ, use modified; otherwise use intact. Append the calculated lowercase digest after an underscore inside the required flag format.",
)
KNOWLEDGE = " ".join(HINTS) + " Preserve the original evidence and analyze a copy. A hash mismatch indicates different bytes, not who changed them."


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def expected_flag() -> str:
    status = "intact" if digest(ORIGINAL) == digest(EVIDENCE) else "modified"
    return f"NEXIS{{{status}_{digest(EVIDENCE)}}}"
