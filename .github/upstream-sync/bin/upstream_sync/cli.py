"""命令行入口。"""

from __future__ import annotations

import argparse
import datetime
import os
import sys

from . import sync
from .affected import AffectedError, affected
from .drift import drift
from .gitcmd import GitError, git
from .rules import REGISTERED, Report

DEFAULT_WORKTREE = os.path.expanduser("~/Code/worktrees/chezmoi-upstream-sync")
ACCEPT_REWRITE_HELP = "move the mirror branch to upstream's rewritten history instead of stopping"


def config() -> sync.Config:
    here = os.path.dirname(os.path.realpath(__file__))
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=here).strip()
    cfg = sync.Config(
        repo=os.path.dirname(common),
        worktree=os.environ.get("UPSTREAM_SYNC_WORKTREE", DEFAULT_WORKTREE),
    )
    cfg.url = os.environ.get("UPSTREAM_SYNC_URL", cfg.url)
    cfg.state_dir = os.environ.get("UPSTREAM_SYNC_STATE_DIR", cfg.state_dir)
    return cfg


def print_report(report: Report) -> None:
    for error in report.errors:
        print(f"error: {error}")
    for rule in report.unmatched:
        where = "local" if rule.kind in REGISTERED else "upstream"
        print(f"warning: line {rule.line}: '{rule.kind} {rule.pattern}' matches no {where} file")
    for rule in report.shadowed:
        print(f"warning: line {rule.line}: '{rule.kind} {rule.pattern}' is overridden by later rules or local rules for every file it matches")
    for path, rule in report.conflicts:
        print(f"warning: upstream file {path} lands on a path registered by line {rule.line} '{rule.kind} {rule.pattern}'")
    for path in report.unclassified:
        print(f"unclassified: {path}")
    for path in report.unregistered:
        print(f"unregistered: {path}")


def cmd_check(cfg: sync.Config, args: argparse.Namespace) -> int:
    tree = git("rev-parse", "--show-toplevel", cwd=os.getcwd()).strip()
    _rules, report = sync.load_rules(cfg, tree)
    print_report(report)
    return 1 if report.errors or report.unclassified or report.unregistered else 0


def cmd_drift(cfg: sync.Config, args: argparse.Namespace) -> int:
    checkout = git("rev-parse", "--show-toplevel", cwd=os.getcwd()).strip()
    found = drift(cfg, checkout)
    for d in found:
        where = f"before pending {d.pending[:9]}" if d.pending else f"on {cfg.mirror}"
        print(f"{d.kind:<8} {d.local}  (upstream {d.upstream} {where})")
    print(f"{len(found)} followed files differ from upstream")
    return 1 if found else 0


def cmd_mirror(cfg: sync.Config, args: argparse.Namespace) -> int:
    print(sync.update_mirror(cfg, datetime.date.today().isoformat(), args.accept_rewrite))
    return 0


def cmd_pending(cfg: sync.Config, args: argparse.Namespace) -> int:
    rules, report = sync.load_rules(cfg, cfg.worktree if os.path.isdir(cfg.worktree) else cfg.repo)
    if report.errors or rules.base is None:
        print_report(report)
        return 1
    items = sync.pending(cfg, rules.base)
    for item in items:
        state = "prepared" if item.prepared else "new"
        print(f"{item.commit[:9]}  {state:<8}  {item.subject}")
    print(f"{len(items)} pending")
    return 0


def cmd_affected(cfg: sync.Config, args: argparse.Namespace) -> int:
    # 在当前 checkout 里解析 ref：在 worktree 里写 HEAD，指的是 worktree 的 HEAD。
    checkout = git("rev-parse", "--show-toplevel", cwd=os.getcwd()).strip()
    targets, config_changed = affected(checkout, args.old, args.new)
    home = os.path.expanduser("~")
    for t in targets:
        kind = "script" if t.is_script else "file"
        print(f"{t.change:<8} {kind:<6} {os.path.join(home, t.path)}")
    print(f"{len(targets)} targets affected")
    if config_changed:
        print("warning: .chezmoi.toml.tmpl changed; run chezmoi init to regenerate the config")
    return 0


def cmd_prepare(cfg: sync.Config, args: argparse.Namespace) -> int:
    result = sync.run_task(
        cfg, datetime.date.today().isoformat(), update_mirror_first=not args.no_mirror, accept_rewrite=args.accept_rewrite
    )
    if result.report:
        print_report(result.report)
    for line in result.messages:
        print(line)
    for p in result.prepared:
        flag = "FAILED" if p.failed else f"{len(p.applied)} applied"
        rewrites = f"  (rewrites {p.rewrites[:9]})" if p.rewrites else ""
        print(f"{p.commit[:9]}  {flag:<10}  {p.subject}{rewrites}")
    print(f"prepared {len(result.prepared)} commits on {cfg.ticket} in {cfg.worktree}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="upstream-sync", description="Prepare upstream liby/dotfiles changes for review.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="validate the rules file and check that every upstream and local file has a handling")
    sub.add_parser("drift", help="list followed files in the current checkout that differ from upstream")
    mirror = sub.add_parser("mirror", help="fast-forward the local mirror branch from upstream")
    mirror.add_argument("--accept-rewrite", action="store_true", help=ACCEPT_REWRITE_HELP)
    sub.add_parser("pending", help="list upstream commits that are not in main yet")
    affected_cmd = sub.add_parser("affected", help="list targets whose rendered content differs between two commits")
    affected_cmd.add_argument("old")
    affected_cmd.add_argument("new")
    prepare = sub.add_parser("prepare", help="prepare pending upstream commits on the ticket branch")
    mirror_options = prepare.add_mutually_exclusive_group()
    mirror_options.add_argument("--no-mirror", action="store_true", help="skip updating the mirror branch")
    mirror_options.add_argument("--accept-rewrite", action="store_true", help=ACCEPT_REWRITE_HELP)
    args = parser.parse_args(argv)
    handlers = {"affected": cmd_affected, "check": cmd_check, "drift": cmd_drift, "mirror": cmd_mirror, "pending": cmd_pending, "prepare": cmd_prepare}
    try:
        return handlers[args.command](config(), args)
    except (sync.SyncError, GitError, AffectedError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
