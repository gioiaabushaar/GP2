# Lab verification evidence

## What was checked

- **Commit:** `e2484d9`
- **System:** Windows 10, Python 3.12.0, Docker 29.9.3
- **Script:** `backend/scripts/lab_evidence.py`, covering the general lab and the Linux lab (not the Web Security lab)
- **Result:** `ALL PASSED` ([evidence/lab_evidence.txt](evidence/lab_evidence.txt))
- **Test suite:** 128 passed, 1 warning ([evidence/pytest_output.txt](evidence/pytest_output.txt); local machine paths removed)

## How to run `lab_evidence.py`

Prerequisites, all local:

- Docker is running, with the images `nexis-demo-lab:latest` (from `docker/demo-lab`) and `nexis-linux-uni02:v0.1` (from `docker/linux/uni-02-basic-linux`).
- `backend/.venv` has the packages from `backend/requirements.txt`.
- `backend/.env` sets `NEXIS_ALLOW_DOCKER=true`.
- `backend/nexis-demo.db` exists, migrated with `alembic upgrade head` and seeded with `app.seed` and `app.modules.linux_labs.seed`.
- Port 8010 is free.

Then run from the `backend` folder:

```powershell
.\.venv\Scripts\python.exe scripts\lab_evidence.py
```

The script starts its own server on port 8010 against a temporary copy of `nexis-demo.db` and removes the containers it started. It writes `lab_evidence.txt` next to itself (`backend/scripts/`). The `setup_demo` helper mentioned in its messages is not part of this repository; prepare the prerequisites above instead.

## Known gap (FR2)

The lab container **keeps running after the flag is accepted**. It is removed only when the student stops the lab or the session expires. The script reports this as `INFO`, so `ALL PASSED` does not mean this behavior is fixed.
