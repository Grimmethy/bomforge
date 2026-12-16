"""Run the cadforge export command inside a project's virtual environment.

The runner starts ``<venv python> -m cadforge.export <project-repo> <config>``
[``--test-fit``] [``--out <dir>``] as a child process, streams its stdout and
stderr line by line to a callback as they arrive, and returns the child's exit
code. Standard library only.
"""

from __future__ import annotations

import subprocess
import threading
from pathlib import Path
from typing import Callable, List, Optional, Sequence

# on_line(stream_name, line) where stream_name is "stdout" or "stderr".
OnLine = Callable[[str, str], None]


def build_argv(
    venv_python: Path | str,
    project_repo: Path | str,
    config: str,
    test_fit: bool = False,
    out_dir: Optional[Path | str] = None,
) -> List[str]:
    """Return the argv for the export child process."""
    argv = [str(venv_python), "-m", "cadforge.export", str(project_repo), str(config)]
    if test_fit:
        argv.append("--test-fit")
    if out_dir is not None:
        argv.extend(["--out", str(out_dir)])
    return argv


def _pump(stream_name: str, pipe, on_line: OnLine, errors: List[BaseException]) -> None:
    """Read one child pipe to EOF, passing each line to on_line."""
    try:
        for line in pipe:
            on_line(stream_name, line.rstrip("\n"))
    except BaseException as exc:  # re-raised by run_export after join
        errors.append(exc)
    finally:
        pipe.close()


def run_export(
    venv_python: Path | str,
    project_repo: Path | str,
    config: str,
    test_fit: bool = False,
    out_dir: Optional[Path | str] = None,
    on_line: Optional[OnLine] = None,
) -> int:
    """Run the cadforge export under venv_python and return its exit code.

    Raises FileNotFoundError before starting anything if venv_python is not a file.
    If the on_line callback raises, the child is killed and the error is re-raised.
    """
    venv_path = Path(venv_python)
    if not venv_path.is_file():
        raise FileNotFoundError(f"venv interpreter not found: {venv_path}")

    emit: OnLine = on_line if on_line is not None else (lambda stream, line: None)
    argv: Sequence[str] = build_argv(venv_python, project_repo, config, test_fit, out_dir)

    proc = subprocess.Popen(
        list(argv),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    errors: List[BaseException] = []
    readers = [
        threading.Thread(target=_pump, args=("stdout", proc.stdout, emit, errors)),
        threading.Thread(target=_pump, args=("stderr", proc.stderr, emit, errors)),
    ]
    for reader in readers:
        reader.start()
    for reader in readers:
        reader.join()

    if errors:
        proc.kill()
        proc.wait()
        raise errors[0]

    return proc.wait()
