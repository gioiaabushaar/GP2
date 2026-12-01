from pathlib import Path
from app.modules.forensics.evidence import EVIDENCE, ORIGINAL, HINTS, KNOWLEDGE, digest, expected_flag


def test_evidence_matches_download():
    public = Path(__file__).resolve().parents[2] / "frontend/public/forensics/df-001"
    assert (public / "evidence.txt").read_bytes() == EVIDENCE
    assert (public / "original_hash.txt").read_text().strip() == digest(ORIGINAL)


def test_expected_answer():
    assert digest(EVIDENCE) != digest(ORIGINAL)
    assert expected_flag() == "NEXIS{modified_" + digest(EVIDENCE) + "}"


def test_hints_do_not_contain_answer():
    assert len(HINTS) == 3
    assert digest(EVIDENCE) not in KNOWLEDGE
    assert expected_flag() not in KNOWLEDGE
