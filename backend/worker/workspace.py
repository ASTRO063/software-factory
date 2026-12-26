"""Per-run workspace: checkout, shell commands, and publishing (branch + PR)."""

import asyncio
import shutil
from dataclasses import dataclass
from pathlib import Path

from app.config import settings
from app.models import Project, ProjectKind

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"


@dataclass
class CommandResult:
    code: int
    output: str

    @property
    def ok(self) -> bool:
        return self.code == 0


async def sh(cmd: str, cwd: Path, timeout: int = 900) -> CommandResult:
    proc = await asyncio.create_subprocess_shell(
        cmd, cwd=cwd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
    )
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except TimeoutError:
        proc.kill()
        return CommandResult(124, f"Timed out after {timeout}s: {cmd}")
    return CommandResult(proc.returncode or 0, out.decode(errors="replace")[-20_000:])


async def prepare(project: Project, run_id: int) -> tuple[Path, str]:
    """Create an isolated checkout for this run and switch to a fresh branch."""
    path = (settings.workspaces_dir / f"run-{run_id}").resolve()
    if path.exists():
        shutil.rmtree(path)
    branch = f"factory/run-{run_id}"

    if project.local_path:
        # Worktree of the user's checkout: shares its objects, remotes, identity and credentials.
        src = Path(project.local_path)
        await _drop_worktree(src, path)
        await sh(f"git branch -D {branch}", cwd=src)
        await sh("git fetch -q origin", cwd=src)  # best effort; fine offline or without a remote
        base = await _base_ref(src, project.default_branch)
        await _check(sh(f"git worktree add -q -b {branch} {_q(str(path))} {_arg(base)}", cwd=src))
    elif project.kind == ProjectKind.existing:
        res = await sh(f"git clone -- {_arg(project.repo_url)} {_q(str(path))}", cwd=settings.workspaces_dir)
        if not res.ok:
            raise RuntimeError(f"git clone failed:\n{res.output}")
        await _check(sh(f"git checkout -b {branch} {_q('origin/' + project.default_branch)}", cwd=path))
    else:
        template = TEMPLATES_DIR / (project.template or "")
        if template.is_dir():
            shutil.copytree(template, path)
        else:
            path.mkdir(parents=True)
        await _check(sh(f"git init -b {_arg(project.default_branch)} && git add -A && "
                        "git commit --allow-empty -qm 'chore: scaffold from template'", cwd=path))
        await _check(sh(f"git checkout -b {branch}", cwd=path))

    if project.install_command:
        await sh(project.install_command, cwd=path)
    return path, branch


async def checkout_default(project: Project, name: str) -> Path:
    """Fresh read-only checkout of the default branch, for analysis jobs."""
    path = (settings.workspaces_dir / name).resolve()
    if path.exists():
        shutil.rmtree(path)
    settings.workspaces_dir.mkdir(parents=True, exist_ok=True)
    if project.local_path:
        src = Path(project.local_path)
        await _drop_worktree(src, path)
        base = await _base_ref(src, project.default_branch)
        await _check(sh(f"git worktree add -q --detach {_q(str(path))} {_arg(base)}", cwd=src))
        return path
    res = await sh(
        f"git clone --depth 1 --branch {_arg(project.default_branch)} "
        f"-- {_arg(project.repo_url)} {_q(str(path))}",
        cwd=settings.workspaces_dir,
    )
    if not res.ok:
        raise RuntimeError(f"git clone failed:\n{res.output}")
    return path


async def publish(project: Project, path: Path, branch: str, title: str, body: str) -> str:
    """Commit, push the branch and open a PR. Never pushes to or merges the default branch."""
    await sh(f"git add -A && git commit -qm {_q('feat: ' + title)}", cwd=path)
    if project.kind == ProjectKind.new_app and not project.repo_url:
        # New app: create a private GitHub repo with the default branch, then push the work branch.
        await _check(sh(f"git checkout -q {_arg(project.default_branch)} && "
                        f"gh repo create {_arg(project.name)} --private --source . --push && "
                        f"git checkout -q {branch}", cwd=path))
    await _check(sh(f"git push -u origin {branch}", cwd=path))
    res = await _check(sh(
        f"gh pr create --base {_arg(project.default_branch)} --head {branch} "
        f"--title {_q(title)} --body {_q(body)}", cwd=path))
    return res.output.strip().splitlines()[-1]


async def _drop_worktree(src: Path, path: Path) -> None:
    await sh(f"git worktree remove --force {_q(str(path))}", cwd=src)
    if path.exists():
        shutil.rmtree(path)
    await sh("git worktree prune", cwd=src)


async def _base_ref(src: Path, branch: str) -> str:
    """Prefer the remote's copy of the default branch, else the local one."""
    remote = await sh(f"git rev-parse -q --verify {_q('origin/' + branch)}", cwd=src)
    return f"origin/{branch}" if remote.ok else branch


async def _check(coro) -> CommandResult:
    res = await coro
    if not res.ok:
        raise RuntimeError(res.output)
    return res


def _q(s: str) -> str:
    return "'" + s.replace("'", "'\"'\"'") + "'"


def _arg(s: str) -> str:
    """Quote a project-supplied value and refuse ones git or gh would read as an option."""
    if s.startswith("-"):
        raise ValueError(f"Value may not start with '-': {s}")
    return _q(s)
