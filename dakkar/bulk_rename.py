"""
Prepare and apply reviewed, non-overwriting UUID4T8 file renames.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
import ctypes
import errno
import os
from pathlib import Path
import stat
import uuid

from .duplicates import (
    FileChangedError, FileVersion, ScanCancelled, ScanIssue, check_cancelled,
    file_version, is_trash_path, open_directory,
)


RENAME_NOREPLACE = 1
MAX_NAME_ATTEMPTS = 1000


@dataclass(frozen=True, slots=True)
class RenameRequest:
    source: Path
    target_name: str
    version: FileVersion
    parent_identity: tuple[int, int]

    @property
    def target(self) -> Path:
        return self.source.with_name(self.target_name)


@dataclass(frozen=True, slots=True)
class RenamePreview:
    requests: tuple[RenameRequest, ...] = ()
    issues: tuple[ScanIssue, ...] = ()
    cancelled: bool = False


@dataclass(frozen=True, slots=True)
class RenameOutcome:
    request: RenameRequest
    status: str
    reason: str = ""
    reverse: RenameRequest | None = None


@dataclass(frozen=True, slots=True)
class RenameResult:
    outcomes: tuple[RenameOutcome, ...]
    error: str = ""
    version_updates: tuple[tuple[FileVersion, FileVersion], ...] = ()

    @property
    def summary(self) -> str:
        return "; ".join(
            f"{label}: {sum(item.status == status for item in self.outcomes)}"
            for label, status in (("Renamed", "renamed"), ("Skipped", "skipped"), ("Failed", "failed"))
        )


@dataclass(slots=True)
class RenameHistory:
    """
    Retain pending inverses across partial undo or redo attempts.
    """

    pending: tuple[RenameRequest, ...]
    completed: list[RenameRequest] = field(default_factory=list)

    def accept(self, result: RenameResult) -> bool:
        """
        Record successful inverses and switch direction only after full completion.
        """

        successful = set()
        for outcome in result.outcomes:
            if outcome.reverse is not None:
                successful.add(outcome.request)
                self.completed.append(outcome.reverse)
        versions = dict(result.version_updates)
        self.pending = tuple(
            replace(request, version=versions.get(request.version, request.version))
            for request in self.pending if request not in successful
        )
        self.completed = [
            replace(request, version=versions.get(request.version, request.version))
            for request in self.completed
        ]
        if self.pending:
            return False
        self.pending = tuple(reversed(self.completed))
        self.completed.clear()
        return True


def generated_filename(filename: str, tag: str, replace_basename: bool) -> str:
    """
    Preserve leading dots and the final extension when adding or replacing a basename.
    """

    basename = filename.lstrip(".")
    prefix = filename[:len(filename) - len(basename)]
    stem, dot, extension = basename.rpartition(".")
    if not dot:
        stem = basename
        extension = ""
    name = tag if replace_basename else f"{stem}_{tag}"
    return f"{prefix}{name}{dot}{extension}"


def preview_renames(
    root: Path,
    replace_basename: bool = False,
    uppercase: bool = False,
    include_hidden: bool = False,
    cancelled: Callable[[], bool] = lambda: False,
) -> RenamePreview:
    """
    Review immediate regular files and reserve distinct IDs and unused target names.
    """

    root = Path(os.path.abspath(root))
    if is_trash_path(root):
        raise ValueError("Trash storage cannot be renamed through this review.")
    requests = []
    issues = []
    try:
        with open_directory(root) as descriptor, os.scandir(descriptor) as entries:
            parent_info = os.fstat(descriptor)
            identity = parent_info.st_dev, parent_info.st_ino
            name_limit = os.fpathconf(descriptor, "PC_NAME_MAX")
            candidates = []
            occupied = set()
            used_tags = set()
            for entry in entries:
                check_cancelled(cancelled)
                occupied.add(entry.name.casefold())
                if not include_hidden and (entry.name.startswith(".") or entry.name.endswith("~")):
                    continue
                try:
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISREG(info.st_mode):
                        candidates.append((entry.name, file_version(info)))
                except OSError as error:
                    issues.append(ScanIssue(root / entry.name, str(error)))
            for name, version in sorted(candidates):
                check_cancelled(cancelled)
                for _attempt in range(MAX_NAME_ATTEMPTS):
                    check_cancelled(cancelled)
                    tag = str(uuid.uuid4())[:8]
                    if not any(character.isalpha() for character in tag) or tag in used_tags:
                        continue
                    target = generated_filename(name, tag.upper() if uppercase else tag, replace_basename)
                    if name_limit > 0 and len(os.fsencode(target)) > name_limit:
                        issues.append(ScanIssue(root / name, "Generated name exceeds the filesystem name limit."))
                        break
                    if target.casefold() not in occupied:
                        requests.append(RenameRequest(root / name, target, version, identity))
                        occupied.add(target.casefold())
                        used_tags.add(tag)
                        break
                else:
                    issues.append(ScanIssue(root / name, "An unused UUID4T8 name could not be generated."))
    except ScanCancelled:
        return RenamePreview((), tuple(issues), True)
    return RenamePreview(tuple(requests), tuple(issues), cancelled())


def _validate_request(request: RenameRequest, descriptor: int) -> None:
    """
    Check the reviewed file, containing directory and vacant target name.
    """

    if (not request.target_name or request.target_name in {".", ".."}
            or "/" in request.target_name or "\0" in request.target_name):
        raise ValueError("A target name must be a single non-empty filename.")
    parent_info = os.fstat(descriptor)
    if (parent_info.st_dev, parent_info.st_ino) != request.parent_identity:
        raise FileChangedError(f"Directory or filesystem changed: {request.source.parent}")
    with open_directory(request.source.parent) as current:
        current_info = os.fstat(current)
        if (current_info.st_dev, current_info.st_ino) != request.parent_identity:
            raise FileChangedError(f"Directory or filesystem changed: {request.source.parent}")
    info = os.stat(request.source.name, dir_fd=descriptor, follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or file_version(info) != request.version:
        raise FileChangedError(f"File changed since review: {request.source}")
    try:
        os.stat(request.target_name, dir_fd=descriptor, follow_symlinks=False)
    except FileNotFoundError:
        return
    raise FileExistsError(f"Target name is already occupied: {request.target}")


def validate_rename(request: RenameRequest) -> None:
    """
    Revalidate one pending rename without modifying the filesystem.
    """

    with open_directory(request.source.parent) as descriptor:
        _validate_request(request, descriptor)


def _rename_no_replace(descriptor: int, source_name: str, target_name: str) -> None:
    """
    Use Linux renameat2 to reject target collisions atomically, without a fallback.
    """

    library = ctypes.CDLL(None, use_errno=True)
    rename = getattr(library, "renameat2", None)
    if rename is None:
        raise OSError(errno.ENOSYS, "Non-overwriting batch rename is unavailable on this system.")
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(descriptor, os.fsencode(source_name), descriptor, os.fsencode(target_name), RENAME_NOREPLACE):
        error_number = ctypes.get_errno()
        if error_number in {errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP}:
            raise OSError(error_number, "This filesystem does not support non-overwriting batch rename.")
        raise OSError(error_number, os.strerror(error_number), target_name)


def apply_rename(request: RenameRequest) -> RenameRequest:
    """
    Rename a reviewed file and return its inverse with the post-rename version.

    Target replacement is prohibited atomically. Concurrent source replacement
    between validation and rename cannot be excluded by the filesystem API.
    """

    with open_directory(request.source.parent) as descriptor:
        _validate_request(request, descriptor)
        file_descriptor = os.open(request.source.name, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=descriptor)
        try:
            if file_version(os.fstat(file_descriptor)) != request.version:
                raise FileChangedError(f"File changed since review: {request.source}")
            _rename_no_replace(descriptor, request.source.name, request.target_name)
            return RenameRequest(
                request.target, request.source.name, file_version(os.fstat(file_descriptor)),
                request.parent_identity,
            )
        finally:
            os.close(file_descriptor)
