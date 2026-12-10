"""准备任务的机械步骤：更新镜像分支、算出待处理列表、把上游 commit 准备到工单分支上。

设计见 .github/upstream-sync/README.md 第 8、10、11 节。
"""

from __future__ import annotations

import fcntl
import os
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Iterator

from . import rules as rules_mod
from .gitcmd import GitError, entry, git, rev, succeeds

RULES_PATH = ".github/upstream-sync/rules.conf"
ZERO_OID = "0" * 40


class SyncError(Exception):
    pass


@dataclass
class Config:
    repo: str  # chezmoi 的源目录，始终停在 main 上
    worktree: str  # 工单分支检出的位置
    url: str = "https://github.com/liby/dotfiles.git"
    upstream_ref: str = "main"
    mirror: str = "upstream"
    ticket: str = "upstream-sync"
    main: str = "main"
    state_dir: str = os.path.expanduser("~/.local/state/upstream-sync")


@contextmanager
def lock(state_dir: str) -> Iterator[None]:
    """防止两次准备任务同时运行。进程退出时锁自动释放。"""
    os.makedirs(state_dir, exist_ok=True)
    handle = open(os.path.join(state_dir, "prepare.lock"), "w")
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SyncError("another preparation run is in progress") from None
        yield
    finally:
        handle.close()


def archive(cfg: Config, old: str, today: str) -> str:
    """返回指向旧镜像的 upstream-archive tag。同一次改写被多次遇到时沿用已有的 tag。"""
    existing = git(
        "for-each-ref", "--points-at", old, "--format=%(refname:strip=2)", "refs/tags/upstream-archive/",
        cwd=cfg.repo,
    ).split()
    if existing:
        return existing[0]
    tag = f"upstream-archive/{today}"
    n = 2
    while rev(f"refs/tags/{tag}", cfg.repo):
        tag = f"upstream-archive/{today}-{n}"
        n += 1
    # tag.gpgSign 会把它变成要写说明的签名 tag，后台运行时无法输入。
    git("tag", "--no-sign", tag, old, cwd=cfg.repo)
    return tag


def update_mirror(cfg: Config, today: str, accept_rewrite: bool = False) -> str:
    """把上游快进到镜像分支。

    上游改写了历史时保留旧镜像的 tag。用户明确接受改写（accept_rewrite）时才把镜像移到改写后的历史，否则停下来，不覆盖。
    """
    git("fetch", "--no-tags", "--quiet", cfg.url, cfg.upstream_ref, cwd=cfg.repo)
    new = rev("FETCH_HEAD", cfg.repo)
    old = rev(f"refs/heads/{cfg.mirror}", cfg.repo)
    if new is None:
        raise SyncError("fetch did not produce FETCH_HEAD")
    if old == new:
        return f"mirror {cfg.mirror} is up to date at {new[:9]}"
    rewritten = old is not None and not succeeds("merge-base", "--is-ancestor", old, new, cwd=cfg.repo)
    if rewritten:
        tag = archive(cfg, old, today)
        if not accept_rewrite:
            raise SyncError(
                f"upstream history was rewritten: {old[:9]} is not an ancestor of {new[:9]}. "
                f"Kept the old mirror as tag {tag} and stopped without updating {cfg.mirror}. "
                f"Rerun with --accept-rewrite to move {cfg.mirror} to the rewritten history."
            )
    git("update-ref", f"refs/heads/{cfg.mirror}", new, old or ZERO_OID, cwd=cfg.repo)
    moved = f"mirror {cfg.mirror} moved {old[:9] if old else '(new)'} -> {new[:9]}"
    if rewritten:
        return (
            f"{moved}, accepting rewritten upstream history; the old mirror stays as tag {tag}. "
            f"Push {cfg.mirror} with --force-with-lease and {tag} in the same atomic push (design 6.2)."
        )
    return moved


def recorded(cfg: Config, rev_range: str) -> list[str]:
    """rev_range 里所有 Upstream-Commit trailer 的值，去掉重复，按 log 的顺序，最近记录的在前。"""
    out = git("log", "--format=%(trailers:key=Upstream-Commit,valueonly)", rev_range, cwd=cfg.repo)
    return list(dict.fromkeys(line.strip() for line in out.splitlines() if line.strip()))


def upstream_commits(cfg: Config, base: str) -> list[str]:
    """起点之后的上游 commit，按上游顺序，跳过 merge commit。"""
    out = git("rev-list", "--reverse", "--no-merges", f"{base}..refs/heads/{cfg.mirror}", cwd=cfg.repo)
    return out.split()


@dataclass
class Pending:
    commit: str
    subject: str
    prepared: bool


def pending(cfg: Config, base: str) -> list[Pending]:
    done = set(recorded(cfg, cfg.main))
    prepared: set[str] = set()
    if rev(f"refs/heads/{cfg.ticket}", cfg.repo):
        prepared = set(recorded(cfg, f"{cfg.main}..{cfg.ticket}"))
    result = []
    for commit in upstream_commits(cfg, base):
        if commit in done:
            continue
        subject = git("log", "-1", "--format=%s", commit, cwd=cfg.repo).strip()
        result.append(Pending(commit, subject, commit in prepared))
    return result


def _identities(cfg: Config, commits: list[str]) -> dict[str, tuple[str, ...]]:
    """每个 commit 的作者、作者邮箱、作者时间和标题，按传入的顺序。"""
    if not commits:
        return {}
    out = git(
        "log", "--no-walk=unsorted", "--stdin", "--date=raw", "--format=%H%x00%an%x00%ae%x00%ad%x00%s",
        cwd=cfg.repo,
        input="\n".join(commits) + "\n",
    )
    return {fields[0]: tuple(fields[1:]) for fields in (line.split("\0") for line in out.splitlines())}


def rewritten(cfg: Config, commits: list[str], head: str) -> dict[str, str]:
    """commits 中改写了 head 上已记录的上游 commit 的那些，对应到被改写的旧 commit（设计 4.1）。

    上游 rebase、amend 或 fixup 时保留作者和作者时间，标题一般也不变，所以按这几项对应。patch-id 只能对上内容没变的
    commit，改写的正是内容。旧 commit 要在本地找得到（比如通过 archive tag），而且不在镜像分支上，这样上游
    cherry-pick 出的副本不算改写。同样的作者、时间和标题对应几个旧 commit 时（同一个 commit 被改写了几次），
    取 head 上最近记录的那个，本地文件停在它的状态。
    """
    mirror = set(git("rev-list", f"refs/heads/{cfg.mirror}", cwd=cfg.repo).split())
    candidates = [c for c in recorded(cfg, head) if c not in mirror]
    if not candidates:
        return {}
    checked = git("cat-file", "--batch-check=%(objectname) %(objecttype)", cwd=cfg.repo, input="\n".join(candidates) + "\n")
    present = [line.split()[0] for line in checked.splitlines() if line.endswith(" commit")]
    old_by_identity: dict[tuple[str, ...], str] = {}
    for old, identity in _identities(cfg, present).items():
        old_by_identity.setdefault(identity, old)
    return {
        commit: old_by_identity[identity]
        for commit, identity in _identities(cfg, commits).items()
        if identity in old_by_identity
    }


def ensure_worktree(cfg: Config) -> None:
    """工单分支只在 worktree 里检出，源目录始终停在 main 上（设计 4.1）。

    处理会话进行中时 worktree 停在 detached HEAD 上，这里报错，准备任务就不会改动正在处理的工单（设计 4.3）。
    """
    if rev(f"refs/heads/{cfg.ticket}", cfg.repo) is None:
        git("branch", "--no-track", cfg.ticket, cfg.main, cwd=cfg.repo)
    if not os.path.isdir(cfg.worktree):
        git("worktree", "prune", cwd=cfg.repo)  # 目录被手动删掉时，先清掉 Git 里的旧登记
        git("worktree", "add", "--quiet", cfg.worktree, cfg.ticket, cwd=cfg.repo)
    head = git("symbolic-ref", "--quiet", "HEAD", cwd=cfg.worktree, check=False).strip()
    if head != f"refs/heads/{cfg.ticket}":
        raise SyncError(f"{cfg.worktree} is on {head or 'a detached HEAD'}, expected {cfg.ticket}")
    if git("status", "--porcelain", cwd=cfg.worktree).strip():
        raise SyncError(f"{cfg.worktree} has uncommitted changes")


def _read_text(path: str) -> str | None:
    try:
        with open(path, errors="replace") as handle:
            return handle.read()
    except (FileNotFoundError, IsADirectoryError):
        return None


def load_rules(cfg: Config, tree: str) -> tuple[rules_mod.Rules, rules_mod.Report]:
    path = os.path.join(tree, RULES_PATH)
    try:
        with open(path) as handle:
            text = handle.read()
    except FileNotFoundError:
        raise SyncError(f"rules file not found: {path}") from None
    files = git("ls-tree", "-r", "--name-only", f"refs/heads/{cfg.mirror}", cwd=cfg.repo).splitlines()
    return rules_mod.validate(
        text,
        files,
        base_exists=lambda base: succeeds(
            "merge-base", "--is-ancestor", base, f"refs/heads/{cfg.mirror}", cwd=cfg.repo
        ),
        local_exists=lambda p: os.path.lexists(os.path.join(tree, p)),
        read_local=lambda p: _read_text(os.path.join(tree, p)),
        local_files=git("ls-files", "--cached", "--others", "--exclude-standard", cwd=tree).splitlines(),
    )


@dataclass
class Change:
    status: str  # A、M、D 或 T
    path: str
    old: tuple[str, str] | None
    new: tuple[str, str] | None
    renamed: str | None = None  # 改名时另一边的路径

    def notes(self) -> list[str]:
        if self.status == "A":
            return ["added"] + ([f"renamed from {self.renamed}"] if self.renamed else [])
        if self.status == "D":
            return ["deleted"] + ([f"renamed to {self.renamed}"] if self.renamed else [])
        return []


def changes(cfg: Config, before: str, after: str) -> list[Change]:
    """两个上游 commit 之间的改动。改名拆成旧路径的删除和新路径的新增，两边各自按规则处理，并互相记下对方的路径。"""
    out = git("diff-tree", "-r", "-z", "-M", "--no-commit-id", before, after, cwd=cfg.repo)
    fields = out.split("\0")
    result = []
    i = 0
    while i + 1 < len(fields):
        old_mode, new_mode, old_oid, new_oid, status = fields[i].lstrip(":").split()
        old, new = (old_mode, old_oid), (new_mode, new_oid)
        if status[0] == "R":
            src, dst = fields[i + 1], fields[i + 2]
            result.append(Change("D", src, old, None, renamed=dst))
            result.append(Change("A", dst, None, new, renamed=src))
            i += 3
            continue
        path = fields[i + 1]
        result.append(Change(status[0], path, None if status == "A" else old, None if status == "D" else new))
        i += 2
    return result


def _label(text: str, notes: list[str]) -> str:
    return f"{text} ({', '.join(notes)})" if notes else text


@dataclass
class Prepared:
    commit: str
    subject: str
    rewrites: str | None = None  # 这个 commit 改写的旧上游 commit，已经记录在 main 上
    applied: list[str] = field(default_factory=list)
    not_applied: list[str] = field(default_factory=list)
    new_files: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


def plan(
    cfg: Config, rules: rules_mod.Rules, commit: str, tree_commit: str, rewrites: str | None = None
) -> tuple[Prepared, list[tuple[str, tuple[str, str] | None]]]:
    """算出一个上游 commit 在本地要做的改动。tree_commit 是要在其上应用的本地 commit。

    rewrites 是这个 commit 改写的、已经记录在 main 上的旧 commit。本地文件停在旧 commit 的状态，所以比较的是
    两个 commit 的整棵树，不是这个 commit 自己的改动：旧历史里被去掉的 commit 留下的改动也要撤回（设计 4.1）。
    """
    subject = git("log", "-1", "--format=%s", commit, cwd=cfg.repo).strip()
    result = Prepared(commit, subject, rewrites)
    ops: list[tuple[str, tuple[str, str] | None]] = []
    follow_lines: list[str] = []
    for change in changes(cfg, rewrites or f"{commit}^", commit):
        c = rules_mod.classify(rules, change.path)
        if c.local is None:
            result.not_applied.append(_label(change.path, [c.kind or "unclassified"] + change.notes()))
            continue
        target = change.path if c.local == change.path else f"{change.path} -> {c.local}"
        shown = _label(target, change.notes())
        follow_lines.append(_label(target, [c.kind] + change.notes()))
        current = entry(tree_commit, c.local, cfg.repo)
        if current == change.new:
            continue  # 本地已经是上游这个 commit 之后的内容
        if current == change.old:
            if change.status == "A":
                result.new_files.append(c.local)
            ops.append((c.local, change.new))
            result.applied.append(shown)
        elif change.status == "A":
            result.failed.append(f"{c.local}: already exists locally with different content")
        elif current is None:
            result.failed.append(f"{c.local}: missing locally")
        elif rewrites:
            result.failed.append(f"{c.local}: differs from both {rewrites[:9]} and this commit")
        else:
            result.failed.append(f"{c.local}: differs from upstream before this commit")
    if result.failed:
        result.not_applied = follow_lines + result.not_applied
        result.applied, result.new_files, ops = [], [], []
    return result, ops


def message(cfg: Config, p: Prepared) -> str:
    original = git("log", "-1", "--format=%B", p.commit, cwd=cfg.repo).rstrip()
    author = git("log", "-1", "--format=%an", p.commit, cwd=cfg.repo).strip()

    def section(title: str, items: list[str]) -> str:
        return title + ":\n" + "\n".join(f"  {item}" for item in (items or ["none"]))

    parts = [original, ""]
    if p.rewrites:
        parts += [section("Rewrites", [f"{p.rewrites} (recorded in {cfg.main})"])]
    if p.failed:
        parts += [section("Failed to apply", p.failed)]
    parts += [
        section("Applied", p.applied),
        section("Not applied", p.not_applied),
        section("New upstream files", p.new_files),
        "",
        f"Upstream-Commit: {p.commit}",
        f"Upstream-Author: {author}",
        "Upstream-Decision: pending",
    ]
    return "\n".join(parts) + "\n"


def commit_prepared(cfg: Config, p: Prepared, ops: list[tuple[str, tuple[str, str] | None]]) -> None:
    wt = cfg.worktree
    for path, new in ops:
        if new is None:
            git("update-index", "--force-remove", "--", path, cwd=wt)
        else:
            git("update-index", "--add", "--cacheinfo", f"{new[0]},{new[1]},{path}", cwd=wt)
    git(
        "-c", "commit.gpgsign=false",
        "commit", "--quiet", "--allow-empty", "--no-verify", "-F", "-",
        cwd=wt,
        input=message(cfg, p),
    )
    # 提交只更新了 index，再把工作目录同步到新的 HEAD。
    for path, new in ops:
        full = os.path.join(wt, path)
        if new is None:
            if os.path.lexists(full):
                os.remove(full)
                _remove_empty_parents(os.path.dirname(full), wt)
        else:
            git("checkout", "--", path, cwd=wt)


def _remove_empty_parents(directory: str, stop: str) -> None:
    while directory != stop and os.path.isdir(directory) and not os.listdir(directory):
        os.rmdir(directory)
        directory = os.path.dirname(directory)


def prepare(cfg: Config) -> tuple[list[Prepared], rules_mod.Report]:
    """把还没准备的上游 commit 逐个准备到工单分支上（设计 5.2 第 4 步）。"""
    ensure_worktree(cfg)
    rules, report = load_rules(cfg, cfg.worktree)
    if report.errors:
        raise SyncError("rules file has errors:\n" + "\n".join(f"  {e}" for e in report.errors))
    assert rules.base is not None
    done = set(recorded(cfg, cfg.main)) | set(recorded(cfg, f"{cfg.main}..{cfg.ticket}"))
    todo = [commit for commit in upstream_commits(cfg, rules.base) if commit not in done]
    rewrites = rewritten(cfg, todo, cfg.main)
    results = []
    for commit in todo:
        head = rev("HEAD", cfg.worktree)
        assert head is not None
        p, ops = plan(cfg, rules, commit, head, rewrites.get(commit))
        try:
            commit_prepared(cfg, p, ops)
        except GitError as error:
            raise SyncError(f"failed to commit {commit[:9]}: {error}") from error
        results.append(p)
    return results, report


@dataclass
class TaskResult:
    messages: list[str] = field(default_factory=list)
    prepared: list[Prepared] = field(default_factory=list)
    report: rules_mod.Report | None = None


def reset_ticket(cfg: Config) -> str | None:
    """工单分支不包含 main 时重置到 main，之后按当前规则重新准备全部待处理 commit（设计 5.2）。

    处理会话合并以后，或者在 main 上直接改了规则以后，旧的准备结果按旧规则生成，不能 rebase。
    """
    if succeeds("merge-base", "--is-ancestor", cfg.main, cfg.ticket, cwd=cfg.repo):
        return None
    git("reset", "--quiet", "--hard", cfg.main, cwd=cfg.worktree)
    return f"reset {cfg.ticket} to {cfg.main}"


def run_task(cfg: Config, today: str, update_mirror_first: bool = True, accept_rewrite: bool = False) -> TaskResult:
    """准备任务的完整步骤（设计 5.2）。只改本地的镜像分支和工单分支，不 push。"""
    result = TaskResult()
    with lock(cfg.state_dir):
        if update_mirror_first:
            result.messages.append(update_mirror(cfg, today, accept_rewrite))
        ensure_worktree(cfg)
        reset = reset_ticket(cfg)
        if reset:
            result.messages.append(reset)
        result.prepared, result.report = prepare(cfg)
    return result
