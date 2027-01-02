"""Bounded, read-only inspection helpers shared by Linux lab verifiers.

Everything under the student's home is hostile input: nothing here follows a symlink,
waits on a FIFO, extracts an archive or reads more than a fixed number of bytes.
Callers report hashes and yes/no facts only, never file contents.
"""
import gzip
import hashlib
import io
import os
import stat
import tarfile

MAX_READ_BYTES = 8192
MAX_ARCHIVE_BYTES = 65_536  # An empty-looking tar is already 10 KiB because of its padding.
MAX_ARCHIVE_MEMBERS = 64


class Inspector:
    """Inspects paths and remembers the ones that are not plain files or directories."""

    def __init__(self):
        self.invalid_paths = []
        self.diagnostics = []

    def _reject(self, path, reason, errno=None):
        self.invalid_paths.append(str(path))
        self.diagnostics.append({"path": path.name, "reason": reason, "errno": errno})

    def directory(self, path):
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            return False
        except OSError as exc:
            self._reject(path, type(exc).__name__, exc.errno)
            return False
        if not stat.S_ISDIR(mode):
            self._reject(path, "not_a_directory")
            return False
        return True

    def is_empty(self, path):
        try:
            with os.scandir(path) as entries:
                return next(entries, None) is None
        except OSError as exc:
            self._reject(path, type(exc).__name__, exc.errno)
            return False

    def read(self, path, limit=MAX_READ_BYTES):
        """Return the bytes of a regular file of at most `limit` bytes, else None."""
        try:
            if not stat.S_ISREG(path.lstat().st_mode):
                self._reject(path, "not_regular_file")
                return None
            # The path may be swapped after lstat: O_NOFOLLOW refuses a symlink, O_NONBLOCK
            # keeps a FIFO from blocking open(), and fstat rejects anything but a file.
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            with open(os.open(path, flags | getattr(os, "O_BINARY", 0)), "rb") as stream:
                meta = os.fstat(stream.fileno())
                if not stat.S_ISREG(meta.st_mode) or meta.st_size > limit:
                    self._reject(path, "size_or_type_mismatch")
                    return None
                data = stream.read(limit + 1)
        except FileNotFoundError:
            return None
        except OSError as exc:
            self._reject(path, type(exc).__name__, exc.errno)
            return None
        if len(data) > limit:
            self._reject(path, "size_or_type_mismatch")
            return None
        return data


def sha256(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def file_info(data):
    return {"exists": data is not None, "size": None if data is None else len(data), "sha256": sha256(data)}


def text_hashes(data):
    """Hash the text as typed by hand: ignore line-end spaces and blank lines at the end.

    `compact` also ignores spaces and tabs inside lines.
    """
    if data is None:
        return {"text": None, "compact": None}
    text = b"\n".join(line.rstrip() for line in data.split(b"\n")).rstrip(b"\n")
    return {"text": sha256(text), "compact": sha256(text.replace(b" ", b"").replace(b"\t", b""))}


def gunzip(data, limit=MAX_READ_BYTES):
    """Return the decompressed bytes, or None if invalid or larger than `limit`."""
    if data is None:
        return None
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            plain = stream.read(limit + 1)  # Bounded, so a compression bomb stays small.
    except Exception:  # Crafted input can fail in many ways; all mean "not a valid file".
        return None
    return plain if len(plain) <= limit else None


def tar_members(data, limit=MAX_READ_BYTES):
    """Return {file name without directories: sha256} for a plain tar, or None if invalid."""
    if data is None:
        return None
    members = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
            for _ in range(MAX_ARCHIVE_MEMBERS + 1):
                member = archive.next()
                if member is None:
                    return members
                if member.isdir():
                    continue
                body = archive.extractfile(member).read(limit + 1) if member.isreg() else b""
                members[member.name.rsplit("/", 1)[-1]] = sha256(body)
    except Exception:
        return None
    return None  # Too many members.
