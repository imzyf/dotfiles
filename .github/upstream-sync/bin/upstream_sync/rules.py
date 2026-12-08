"""解析、匹配和校验上游同步的规则文件。格式见 .github/upstream-sync/README.md 9.1。"""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass, field
from typing import Callable, Iterable

HANDLING = ("follow", "own", "watch", "skip")
REGISTERED = ("local",)
GLOB_CHARS = frozenset("*?[")


@dataclass(frozen=True)
class Rule:
    line: int
    kind: str
    pattern: str
    dest: str | None = None
    overlay: str | None = None  # `= 覆盖层` 写明的本地覆盖层；None 时按 registered() 的默认路径


@dataclass
class Rules:
    base: str | None = None
    handling: list[Rule] = field(default_factory=list)
    local: list[Rule] = field(default_factory=list)  # local 规则，模式匹配本地路径，不是上游路径

    def registered(self) -> list[Rule]:
        """local 规则，加上每条 `follow X > 副本` 隐含的本地覆盖层。

        覆盖层引入副本再修改，代替上游 X，所以不用另外登记。规则用 `= 覆盖层` 写明时就是它；否则 X 本来
        就按模板渲染时是 X，不是模板时是加了 chezmoi .tmpl 后缀的 X.tmpl。
        """
        implied = [
            Rule(r.line, "local", r.overlay or (r.pattern if is_template(r.pattern) else r.pattern + ".tmpl"))
            for r in self.handling
            if r.dest
        ]
        return self.local + implied


def is_template(path: str) -> bool:
    """chezmoi 按模板渲染的源路径。"""
    return path.endswith(".tmpl") or path.startswith(".chezmoitemplates/")


@dataclass(frozen=True)
class Classification:
    kind: str | None  # None 表示未分类；local 表示落到了登记的本地路径上
    local: str | None  # 只有会被应用的跟随文件才有本地路径
    rule: Rule | None


def parse(text: str) -> tuple[Rules, list[str]]:
    """返回解析结果和语法错误。有错误时，出错的行不进入结果。"""
    rules = Rules()
    errors: list[str] = []
    bases: list[int] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split()
        kind = fields[0]
        if kind == "base":
            if len(fields) != 2:
                errors.append(f"line {number}: base takes exactly one commit")
                continue
            bases.append(number)
            rules.base = fields[1]
        elif kind in HANDLING:
            if len(fields) == 2:
                rules.handling.append(Rule(number, kind, fields[1]))
            elif len(fields) in (4, 6) and fields[2] == ">" and (len(fields) == 4 or fields[4] == "="):
                overlay = fields[5] if len(fields) == 6 else None
                if kind != "follow":
                    errors.append(f"line {number}: '>' is only allowed on follow rules")
                elif GLOB_CHARS & set(fields[1]) or (overlay and GLOB_CHARS & set(overlay)):
                    errors.append(f"line {number}: the paths of a '>' rule must be literal paths")
                else:
                    rules.handling.append(Rule(number, kind, fields[1], dest=fields[3], overlay=overlay))
            else:
                errors.append(
                    f"line {number}: expected '{kind} PATTERN' or 'follow PATH > LOCAL_PATH [= OVERLAY]' "
                    "(paths cannot contain spaces)"
                )
        elif kind in REGISTERED:
            if len(fields) != 2:
                errors.append(f"line {number}: expected '{kind} PATTERN' (paths cannot contain spaces)")
            else:
                rules.local.append(Rule(number, kind, fields[1]))
        else:
            errors.append(f"line {number}: unknown keyword '{kind}'")
    if len(bases) != 1:
        where = f" (lines {', '.join(map(str, bases))})" if bases else ""
        errors.append(f"expected exactly one base line, found {len(bases)}{where}")
    return rules, errors


def matches(pattern: str, path: str) -> bool:
    """按路径层级匹配，和旧清单的规则一致。

    `*`、`?` 和 `[...]` 只匹配一级路径；单独一级的 `**` 匹配零级或多级目录。
    模式匹配到一个目录时，目录下的所有文件也算匹配。
    """
    return _match(pattern.split("/"), path.split("/"))


def _match(pattern: list[str], parts: list[str]) -> bool:
    if not pattern:
        return True
    if not parts:
        return False
    head = pattern[0]
    if head == "**":
        if len(pattern) == 1:
            return True
        return _match(pattern[1:], parts) or _match(pattern, parts[1:])
    return fnmatch.fnmatchcase(parts[0], head) and _match(pattern[1:], parts[1:])


def classify(rules: Rules, path: str) -> Classification:
    rule = None
    for candidate in rules.handling:
        if matches(candidate.pattern, path):
            rule = candidate
    local = None
    if rule is not None and rule.kind == "follow":
        local = rule.dest + path[len(rule.pattern):] if rule.dest else path
    # 登记的本地路径归本仓库，不管处理方式规则的顺序，上游都不能写进来。watch 和 skip 本来就不写本地文件，
    # 按它们分类，表示用户已经决定不用上游这个文件，不算冲突。
    owner = next((r for r in rules.registered() if matches(r.pattern, local or path)), None)
    if owner is not None and (rule is None or rule.kind in ("follow", "own")):
        return Classification(owner.kind, None, owner)
    if rule is None:
        return Classification(None, None, None)
    return Classification(rule.kind, local, rule)


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    unmatched: list[Rule] = field(default_factory=list)
    shadowed: list[Rule] = field(default_factory=list)
    unclassified: list[str] = field(default_factory=list)
    conflicts: list[tuple[str, Rule]] = field(default_factory=list)  # 上游文件落到登记的本地路径上
    unregistered: list[str] = field(default_factory=list)  # 没有规则让它留在本地，也没有登记的本地文件


def validate(
    text: str,
    upstream_files: Iterable[str],
    base_exists: Callable[[str], bool],
    local_exists: Callable[[str], bool],
    local_files: Iterable[str] = (),
) -> tuple[Rules, Report]:
    """errors 里的问题必须停下来；其余各项只写进报告提醒用户。"""
    rules, errors = parse(text)
    report = Report(errors=errors)
    if rules.base and not base_exists(rules.base):
        report.errors.append(f"base {rules.base} is not on the mirror branch")
    for rule in rules.handling:
        if rule.dest and not local_exists(rule.dest):
            report.errors.append(f"line {rule.line}: local path {rule.dest} does not exist")

    files = list(upstream_files)
    winners: dict[str, Rule] = {}
    landed: set[str] = set()  # 处理方式规则让本地放着的文件：跟随文件的本地路径和自己维护的文件
    for path in files:
        c = classify(rules, path)
        if c.rule is None:
            report.unclassified.append(path)
            continue
        winners[path] = c.rule
        if c.kind in REGISTERED:
            report.conflicts.append((path, c.rule))
        elif c.local:
            landed.add(c.local)
        elif c.kind == "own":
            landed.add(path)
    for rule in rules.handling:
        hits = [p for p in files if matches(rule.pattern, p)]
        if not hits:
            report.unmatched.append(rule)
        elif all(winners[p] is not rule for p in hits):
            report.shadowed.append(rule)

    present = list(local_files)
    for rule in rules.local:
        if not any(matches(rule.pattern, p) for p in present):
            report.unmatched.append(rule)
    registered = rules.registered()
    report.unregistered = [
        p for p in present if p not in landed and not any(matches(r.pattern, p) for r in registered)
    ]
    return rules, report
