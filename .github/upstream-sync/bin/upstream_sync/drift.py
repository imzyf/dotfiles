"""逐字节比较跟随文件和上游，找出偏离上游的本地文件（设计 3.4）。"""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass

from . import rules as rules_mod
from . import sync
from .gitcmd import entry, git


@dataclass(frozen=True)
class Drift:
    local: str
    upstream: str
    kind: str  # content、mode、missing 或 extra
    pending: str | None  # 期望的版本停在这个待处理 commit 之前；None 表示镜像分支的最新版本


def _local_entry(checkout: str, path: str) -> tuple[str, str] | None:
    """工作目录里一个文件的 (mode, blob id)，按 Git 记录的方式计算，不经过 attributes 里的转换。"""
    full = os.path.join(checkout, path)
    try:
        info = os.lstat(full)
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode):
        oid = git("hash-object", "--stdin", cwd=checkout, input=os.readlink(full)).strip()
        return "120000", oid
    if not stat.S_ISREG(info.st_mode):
        return "directory", ""
    mode = "100755" if info.st_mode & stat.S_IXUSR else "100644"
    return mode, git("hash-object", "--no-filters", "--", path, cwd=checkout).strip()


def _touched(cfg: sync.Config, base: str) -> dict[str, list[str]]:
    """起点之后每个非 merge 上游 commit 改动的路径。改名按删除旧路径、新增新路径记两条。"""
    out = git(
        "log", "--no-merges", "--no-renames", "--name-only", "-z", "--format=%x01%H",
        f"{base}..refs/heads/{cfg.mirror}",
        cwd=cfg.repo,
    )
    result: dict[str, list[str]] = {}
    for record in out.split("\x01")[1:]:
        # 每条记录是 commit id、NUL、换行，然后是以 NUL 结尾的路径。
        commit, _, names = record.partition("\0")
        result[commit] = [n for n in names.removeprefix("\n").split("\0") if n]
    return result


def drift(cfg: sync.Config, checkout: str) -> list[Drift]:
    """checkout 的工作目录里，内容或权限和上游期望版本不一致的跟随文件。

    期望版本按 checkout 的 HEAD 已经记录的 Upstream-Commit 算：改过某个路径的待处理 commit 还没应用，
    这个路径就应该停在第一个这样的 commit 之前的上游版本；没有待处理 commit 改它时，就是镜像分支的最新版本。
    待处理 commit 改写了已记录的旧 commit 时，本地停在旧 commit 的状态：它改过的路径是两棵树里内容不同的路径，
    之前的版本是旧 commit 里的版本（设计 4.1）。
    """
    rules, report = sync.load_rules(cfg, checkout)
    if report.errors:
        raise sync.SyncError("rules file has errors:\n" + "\n".join(f"  {e}" for e in report.errors))
    assert rules.base is not None
    head = git("rev-parse", "HEAD", cwd=checkout).strip()
    done = set(sync.recorded(cfg, head))
    touched = _touched(cfg, rules.base)
    todo = [commit for commit in sync.upstream_commits(cfg, rules.base) if commit not in done]
    rewrites = sync.rewritten(cfg, todo, head)
    for commit, old in rewrites.items():
        touched[commit] = git("diff-tree", "-r", "-z", "--no-renames", "--name-only", old, commit, cwd=cfg.repo).split("\0")[:-1]

    first_pending: dict[str, str] = {}
    for commit in todo:
        for path in touched.get(commit, []):
            first_pending.setdefault(path, commit)

    mirror = f"refs/heads/{cfg.mirror}"
    # 起点以后删掉的上游文件也要检查，本地不能还留着它们。
    paths = set(git("ls-tree", "-r", "--name-only", mirror, cwd=cfg.repo).splitlines())
    paths.update(git("ls-tree", "-r", "--name-only", rules.base, cwd=cfg.repo).splitlines())
    for names in touched.values():
        paths.update(names)

    result = []
    for path in sorted(paths):
        c = rules_mod.classify(rules, path)
        if c.kind != "follow" or c.local is None:
            continue
        pending = first_pending.get(path)
        expected = entry(rewrites.get(pending, f"{pending}^") if pending else mirror, path, cfg.repo)
        actual = _local_entry(checkout, c.local)
        if actual == expected:
            continue
        if expected is None:
            kind = "extra"
        elif actual is None:
            kind = "missing"
        elif actual[1] == expected[1]:
            kind = "mode"
        else:
            kind = "content"
        result.append(Drift(c.local, path, kind, pending))
    return result
