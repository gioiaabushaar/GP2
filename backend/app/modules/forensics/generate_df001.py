"""Reproduce the DF-001 evidence files from the existing source constants."""
from pathlib import Path
from .evidence import ORIGINAL, EVIDENCE, digest


def generate(destination: Path) -> None:
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "evidence.txt").write_bytes(EVIDENCE)
    (destination / "original_hash.txt").write_bytes((digest(ORIGINAL) + "\n").encode("ascii"))


if __name__ == "__main__":
    generate(Path(__file__).resolve().parents[4] / "frontend/public/forensics/df-001")
