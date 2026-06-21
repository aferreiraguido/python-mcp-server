import os
import shutil
import tempfile
import urllib.request
import zipfile
import tarfile
from pathlib import Path


TEMP_BASE = Path(tempfile.gettempdir()) / "pymcp-projects"


def resolve_source(source: str) -> Path:
    if not source or not source.strip():
        raise ValueError("source is required")

    source = source.strip()

    if source.startswith("http://") or source.startswith("https://"):
        if _is_archive_url(source):
            return _download_and_extract(source)
        return _git_clone(source)

    if source.startswith("file://"):
        source = source[7:]

    local_path = Path(source).resolve()
    if not local_path.exists():
        raise FileNotFoundError(f"Path not found: {local_path}")

    if local_path.is_file() and _is_archive_file(local_path):
        return _extract_archive(local_path)

    if not local_path.is_dir():
        raise NotADirectoryError(f"Not a directory: {local_path}")

    return local_path


def cleanup(project_dir: Path) -> None:
    if not project_dir:
        return
    try:
        project_dir = project_dir.resolve()
        if not str(project_dir).startswith(str(TEMP_BASE.resolve())):
            return
        if project_dir.exists():
            shutil.rmtree(project_dir)
    except Exception:
        pass


def _git_clone(url: str) -> Path:
    import git

    repo_name = _extract_repo_name(url)
    dest = TEMP_BASE / f"{repo_name}_{int(Path().stat().st_mtime * 1000)}"
    TEMP_BASE.mkdir(parents=True, exist_ok=True)

    git.Repo.clone_from(url, str(dest), multi_options=["--recurse-submodules"])
    return dest


def _download_and_extract(url: str) -> Path:
    TEMP_BASE.mkdir(parents=True, exist_ok=True)
    tmp_file = TEMP_BASE / f"download_{int(Path().stat().st_mtime * 1000)}_{_extract_filename(url)}"
    try:
        urllib.request.urlretrieve(url, tmp_file)
        extracted = _extract_archive(tmp_file)
        return extracted
    finally:
        try:
            tmp_file.unlink(missing_ok=True)
        except Exception:
            pass


def _extract_archive(archive: Path) -> Path:
    TEMP_BASE.mkdir(parents=True, exist_ok=True)
    base_name = archive.stem
    if archive.suffix == ".gz" and archive.name.endswith(".tar.gz"):
        base_name = archive.name[:-7]
    elif archive.suffix == ".bz2" and archive.name.endswith(".tar.bz2"):
        base_name = archive.name[:-8]
    elif archive.suffix == ".tgz":
        base_name = archive.name[:-4]
    dest = TEMP_BASE / f"{base_name}_{int(Path().stat().st_mtime * 1000)}"
    dest.mkdir(parents=True, exist_ok=True)

    name_lower = archive.name.lower()
    if name_lower.endswith(".zip"):
        with zipfile.ZipFile(archive, "r") as zf:
            zf.extractall(dest)
    elif name_lower.endswith(".tar.gz") or name_lower.endswith(".tgz"):
        with tarfile.open(archive, "r:gz") as tf:
            tf.extractall(dest)
    elif name_lower.endswith(".tar.bz2"):
        with tarfile.open(archive, "r:bz2") as tf:
            tf.extractall(dest)
    elif name_lower.endswith(".tar") or name_lower.endswith(".tar.xz"):
        with tarfile.open(archive, "r:*") as tf:
            tf.extractall(dest)
    else:
        raise ValueError(f"Unsupported archive: {archive}")

    return _find_single_root(dest)


def _find_single_root(dest: Path) -> Path:
    try:
        dirs = [d for d in dest.iterdir() if d.is_dir()]
        if len(dirs) == 1 and _has_python_files(dirs[0]):
            return dirs[0]
    except Exception:
        pass
    return dest


def _has_python_files(directory: Path, max_depth: int = 3) -> bool:
    if max_depth <= 0:
        return False
    try:
        for entry in directory.iterdir():
            if entry.is_file() and entry.suffix == ".py":
                return True
            if entry.is_dir():
                if _has_python_files(entry, max_depth - 1):
                    return True
    except Exception:
        pass
    return False


def _is_archive_url(url: str) -> bool:
    lower = url.lower()
    return any(lower.endswith(ext) for ext in [".zip", ".tar.gz", ".tgz", ".tar", ".tar.bz2"])


def _is_archive_file(path: Path) -> bool:
    lower = path.name.lower()
    return any(lower.endswith(ext) for ext in [".zip", ".tar.gz", ".tgz", ".tar", ".tar.bz2"])


def _extract_repo_name(url: str) -> str:
    if url.endswith(".git"):
        url = url[:-4]
    return url.rstrip("/").rsplit("/", 1)[-1]


def _extract_filename(url: str) -> str:
    return url.rstrip("/").rsplit("/", 1)[-1]
