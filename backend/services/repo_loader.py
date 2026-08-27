import os
import shutil
import stat
import tempfile
from pathlib import Path

import git  # from GitPython

from config import ALLOWED_EXTENSIONS, IGNORED_DIRS, MAX_FILE_SIZE_BYTES, MAX_FILES_PER_REPO


def _remove_readonly(func, path, _):
    """Handles Windows/permission errors when deleting cloned .git folders."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def clone_repo(github_url: str) -> str:
    """
    Shallow-clones a public GitHub repo into a temp directory.
    Returns the local path to the cloned repo.
    """
    tmp_dir = tempfile.mkdtemp(prefix="repo_")
    try:
        git.Repo.clone_from(github_url, tmp_dir, depth=1)
    except Exception as e:
        shutil.rmtree(tmp_dir, onerror=_remove_readonly, ignore_errors=True)
        raise ValueError(f"Failed to clone repo: {e}")
    return tmp_dir


def collect_files(repo_path: str) -> list[dict]:
    """
    Walks the cloned repo and returns a list of {path, content, rel_path}
    for files worth indexing, respecting extension/size/dir filters.
    """
    collected = []
    repo_path_obj = Path(repo_path)

    for root, dirs, files in os.walk(repo_path):
        # prune ignored directories in-place so os.walk skips them
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS and not d.startswith(".")]

        for filename in files:
            if len(collected) >= MAX_FILES_PER_REPO:
                return collected

            file_path = Path(root) / filename
            ext = file_path.suffix.lower()

            if ext not in ALLOWED_EXTENSIONS:
                continue

            try:
                size = file_path.stat().st_size
                if size == 0 or size > MAX_FILE_SIZE_BYTES:
                    continue

                content = file_path.read_text(encoding="utf-8", errors="ignore")
                if not content.strip():
                    continue

                rel_path = str(file_path.relative_to(repo_path_obj))
                collected.append({
                    "rel_path": rel_path,
                    "content": content,
                    "extension": ext,
                })
            except Exception:
                # skip unreadable files (binary, permission issues, etc.)
                continue

    return collected


def cleanup_repo(repo_path: str):
    """Deletes the temp cloned repo folder after indexing."""
    shutil.rmtree(repo_path, onerror=_remove_readonly, ignore_errors=True)
