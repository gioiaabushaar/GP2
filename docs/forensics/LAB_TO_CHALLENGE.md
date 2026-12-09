# CY484 Digital Forensics: Lab-to-Challenge Mapping

NEXIS converts selected learning objectives into scenario-based CTF investigations. The original labs also teach acquisition and tool operation; the current challenges focus on analysis of prepared evidence, not live acquisition.

| Original laboratory | NEXIS challenge | Implementation and assessment |
| --- | --- | --- |
| Lab 1: Software Write Blocking and Creating Forensic Images | DF-001 Evidence Integrity | Selected objective: compare hashes before and after modification. Browser SHA-256 calculation and server-side flag assessment. Does not implement live write blocking or FTK acquisition. |
| Lab 2: Creating Forensic Images in Linux and Capturing RAM | DF-002 Operation Silent Transfer | Analyze a FAT16 disk image, synthetic volatile records and a PCAP. Correlate transfer, process and network evidence. Network analysis is an extension. The memory artifact is not a native AVML or DumpIt capture. |
| Lab 3: File System Identification | DF-003 The Hidden Partition | Inspect MBR and BPB, infer FAT type from geometry, identify inconsistent partition metadata and extract case evidence. |

## Technical architecture

- Python/FastAPI: challenge seed modules, expected answers and progressive hints; existing submission and scoring infrastructure.
- Next.js/TypeScript: forensic-integrity.tsx, forensic-transfer.tsx and forensic-partitions.tsx, integrated into the existing lab page.
- Evidence: static synthetic training artifacts under frontend/public/forensics.
- Testing: nine focused tests covering evidence, geometry, expected answers and hints. These do not replace browser/API end-to-end tests.

## Reproducibility and limitations

From backend, with the project virtual environment active:

```powershell
python -m app.modules.forensics.generate_df001
python -m app.modules.forensics.df003
python -m pytest tests/test_df001.py tests/test_df002.py tests/test_df003.py -v
```

DF-001 is regenerated from the original and modified byte constants. DF-003 contains its original deterministic disk generator. DF-002 artifacts are versioned binary fixtures: the original installer embeds their Git binary patches, not the original generation program. Rebuilding DF-002 from a higher-level specification remains future work. Do not claim that a native memory capture or full forensic suite is implemented.

The backend seed commands are `python -m app.modules.forensics.seed`, `python -m app.modules.forensics.seed_df002`, and `python -m app.modules.forensics.seed_df003`. Run against the intended local database. IDs depend on the database state.

## Assessment security

This repository contains server-side expected answers and deterministic evidence generation. Keep source and instructor solutions restricted to authorized staff/developers if challenge secrecy is required. Do not distribute the backend source to students as part of the public frontend. Static evidence is intentionally available to learners.
