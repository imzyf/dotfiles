import argparse
import contextlib
import io
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bin"))

from upstream_sync import cli, rules  # noqa: E402

TEXT = """\
# comment
base       abc123

follow     .chezmoiscripts/**
watch      .chezmoiscripts/run_setup.sh
inherit    dot_zshrc                         > .chezmoitemplates/zsh/upstream.dot_zshrc
inherit    templates/claude                  > local/claude
skip       **/encrypted_*
skip       **/*.test.*
local      templates/claude/mine.json
local      .chezmoiscripts/lib/**
"""


class ParseTest(unittest.TestCase):
    def test_valid_file(self):
        parsed, errors = rules.parse(TEXT)
        self.assertEqual(errors, [])
        self.assertEqual(parsed.base, "abc123")
        self.assertEqual([r.kind for r in parsed.handling], ["follow", "watch", "inherit", "inherit", "skip", "skip"])
        self.assertEqual(parsed.handling[2].dest, ".chezmoitemplates/zsh/upstream.dot_zshrc")
        self.assertEqual([(r.kind, r.pattern) for r in parsed.local], [("local", "templates/claude/mine.json"), ("local", ".chezmoiscripts/lib/**")])

    def errors(self, text):
        return rules.parse("base abc\n" + text)[1]

    def test_unknown_keyword(self):
        self.assertIn("unknown keyword 'folow'", self.errors("folow a\n")[0])

    def test_wrong_field_count_mentions_spaces(self):
        self.assertIn("cannot contain spaces", self.errors("follow my file\n")[0])

    def test_each_kind_has_its_own_form(self):
        self.assertIn("expected 'follow PATTERN'", self.errors("follow a > b\n")[0])
        self.assertIn("expected 'watch PATTERN'", self.errors("watch a > b\n")[0])
        self.assertIn("'inherit PATH > LOCAL_PATH [= OVERLAY]'", self.errors("inherit a\n")[0])
        self.assertIn("'reference PATH > LOCAL_PATH = LOCAL_FILE'", self.errors("reference a > b\n")[0])
        self.assertEqual(self.errors("reference a/**\nreference a > b = c\ninherit a > b\n"), [])

    def test_own_is_no_longer_a_keyword(self):
        self.assertIn("unknown keyword 'own'", self.errors("own a\n")[0])

    def test_local_takes_one_pattern(self):
        self.assertIn("expected 'local PATTERN'", self.errors("local a > b\n")[0])
        self.assertIn("expected 'local PATTERN'", self.errors("local a b\n")[0])
        self.assertIn("unknown keyword 'overlay'", self.errors("overlay a\n")[0])

    def test_arrow_needs_literal_path(self):
        self.assertIn("literal path", self.errors("inherit a/** > b\n")[0])
        self.assertIn("literal path", self.errors("inherit a > b = c/*\n")[0])

    def test_overlay_needs_arrow(self):
        self.assertIn("LOCAL_PATH [= OVERLAY]", self.errors("inherit a = c\n")[0])
        self.assertIn("LOCAL_PATH [= OVERLAY]", self.errors("inherit a > b c d\n")[0])

    def test_base_must_appear_once(self):
        self.assertIn("found 0", rules.parse("follow a\n")[1][0])
        self.assertIn("found 2", rules.parse("base a\nbase b\n")[1][0])


class MatchTest(unittest.TestCase):
    def test_single_star_stays_in_one_level(self):
        self.assertTrue(rules.matches("a/*.sh", "a/x.sh"))
        self.assertFalse(rules.matches("a/*.sh", "a/b/x.sh"))

    def test_double_star_matches_zero_or_more_levels(self):
        self.assertTrue(rules.matches("**/x.test.ts", "x.test.ts"))
        self.assertTrue(rules.matches("**/*.test.*", "a/b/x.test.zsh"))
        self.assertTrue(rules.matches("a/**", "a/.hidden/x"))
        self.assertFalse(rules.matches("a/**", "a"))

    def test_directory_pattern_covers_contents(self):
        self.assertTrue(rules.matches("dot_config/git", "dot_config/git/config.tmpl"))
        self.assertFalse(rules.matches("dot_config/git", "dot_config/gitx"))


class ClassifyTest(unittest.TestCase):
    def setUp(self):
        self.rules, _ = rules.parse(TEXT)

    def test_last_matching_rule_wins(self):
        self.assertEqual(rules.classify(self.rules, ".chezmoiscripts/run_other.sh").kind, "follow")
        self.assertEqual(rules.classify(self.rules, ".chezmoiscripts/run_setup.sh").kind, "watch")

    def test_follow_maps_local_path(self):
        c = rules.classify(self.rules, "dot_zshrc")
        self.assertEqual(c.local, ".chezmoitemplates/zsh/upstream.dot_zshrc")
        self.assertEqual(rules.classify(self.rules, "templates/claude/a.json").local, "local/claude/a.json")
        self.assertEqual(rules.classify(self.rules, ".chezmoiscripts/x").local, ".chezmoiscripts/x")

    def test_only_followed_kinds_have_local_path(self):
        self.assertIsNone(rules.classify(self.rules, ".chezmoiscripts/run_setup.sh").local)

    def test_reference_keeps_or_maps_the_upstream_file(self):
        parsed, _ = rules.parse("base a\nreference d/**\nreference doc.md > copy.md = doc.md\n")
        c = rules.classify(parsed, "d/x.md")
        self.assertEqual((c.kind, c.local), ("reference", "d/x.md"))
        c = rules.classify(parsed, "doc.md")
        self.assertEqual((c.kind, c.local), ("reference", "copy.md"))
        self.assertEqual([r.pattern for r in parsed.registered()], ["doc.md"])

    def test_unclassified(self):
        c = rules.classify(self.rules, "Brewfile")
        self.assertIsNone(c.kind)
        self.assertIsNone(c.rule)

    def test_local_path_beats_follow_in_any_order(self):
        c = rules.classify(self.rules, ".chezmoiscripts/lib/x.sh")
        self.assertEqual(c.kind, "local")
        self.assertIsNone(c.local)
        self.assertEqual(c.rule.pattern, ".chezmoiscripts/lib/**")

    def test_watch_and_skip_keep_their_kind_on_local_path(self):
        parsed, _ = rules.parse("base a\nfollow d/**\nskip d/mine\nwatch d/seen\nlocal d/**\n")
        self.assertEqual(rules.classify(parsed, "d/mine").kind, "skip")
        self.assertEqual(rules.classify(parsed, "d/seen").kind, "watch")
        self.assertEqual(rules.classify(parsed, "d/x").kind, "local")

    def test_local_matches_mapped_path(self):
        self.assertEqual(rules.classify(self.rules, "templates/claude/mine.json").kind, "inherit")
        parsed, _ = rules.parse("base a\ninherit templates/claude > local/claude\nlocal local/claude/mine.json\n")
        self.assertEqual(rules.classify(parsed, "templates/claude/mine.json").kind, "local")

    def test_mapped_follow_implies_local_template(self):
        parsed, _ = rules.parse("base a\nfollow **\ninherit dot_zshrc > copy\n")
        c = rules.classify(parsed, "dot_zshrc.tmpl")
        self.assertEqual((c.kind, c.rule.line, c.rule.pattern), ("local", 3, "dot_zshrc.tmpl"))

    def test_named_overlay_replaces_implied_template(self):
        parsed, _ = rules.parse("base a\ninherit Brewfile > copy = Brewfile\n")
        self.assertEqual([r.pattern for r in parsed.registered()], ["Brewfile"])

    def test_mapped_template_implies_same_path(self):
        parsed, _ = rules.parse("base a\ninherit x.tmpl > c1\ninherit .chezmoitemplates/s.json > c2\n")
        self.assertEqual([r.pattern for r in parsed.registered()], ["x.tmpl", ".chezmoitemplates/s.json"])


class ValidateTest(unittest.TestCase):
    def validate(self, text, files, base_ok=True, local=(), texts=None, local_files=()):
        """local 是存在的本地路径，texts 是另外存在、内容已知的本地文件。"""
        texts = texts or {}
        return rules.validate(
            text, files, lambda _b: base_ok, lambda p: p in local or p in texts, texts.get, local_files
        )[1]

    def test_base_not_on_mirror(self):
        report = self.validate("base abc\n", [], base_ok=False)
        self.assertIn("base abc is not on the mirror branch", report.errors)

    def test_missing_local_path(self):
        overlay = {"x.tmpl": 'includeTemplate "y"'}
        report = self.validate("base a\ninherit x > y\n", ["x"], texts=overlay)
        self.assertIn("local path y does not exist", report.errors[0])
        self.assertEqual(self.validate("base a\ninherit x > y\n", ["x"], local={"y"}, texts=overlay).errors, [])

    def test_inherit_overlay_must_name_the_copy(self):
        missing = self.validate("base a\ninherit x > d/upstream.x\n", ["x"], local={"d/upstream.x"})
        self.assertEqual(missing.errors, ["line 2: overlay x.tmpl does not exist"])
        rewritten = self.validate(
            "base a\ninherit x > d/upstream.x\n", ["x"], local={"d/upstream.x"}, texts={"x.tmpl": "written here\n"}
        )
        self.assertIn("does not name the copy upstream.x", rewritten.errors[0])
        named = self.validate(
            "base a\ninherit x > d/upstream.x = x\n", ["x"], local={"d/upstream.x"}, texts={"x": 'load "d/upstream.x"'}
        )
        self.assertEqual(named.errors, [])

    def test_reference_local_file_must_exist(self):
        report = self.validate("base a\nreference doc > copy = doc\n", ["doc"], local={"copy"})
        self.assertEqual(report.errors, ["line 2: local file doc does not exist"])
        self.assertEqual(self.validate("base a\nreference doc > copy = doc\n", ["doc"], local={"copy", "doc"}).errors, [])

    def test_unmatched_shadowed_and_unclassified(self):
        text = "base a\nfollow d/**\nskip d/x\nskip d/**\nskip gone/**\n"
        report = self.validate(text, ["d/x", "d/y", "other"])
        self.assertEqual([r.pattern for r in report.unmatched], ["gone/**"])
        self.assertEqual([r.pattern for r in report.shadowed], ["d/**", "d/x"])
        self.assertEqual(report.unclassified, ["other"])

    def test_local_registration(self):
        text = "base a\nfollow d/**\ninherit up > copy\ninherit up2 > copy2\nlocal d/mine/**\nlocal gone\n"
        report = self.validate(
            text,
            ["d/x", "d/mine/clash", "up", "up.tmpl", "up2"],
            local={"copy", "copy2"},
            texts={"up.tmpl": "copy", "up2.tmpl": "copy2"},
            local_files=["d/x", "copy", "copy2", "d/mine/a", "d/mine/clash", "up.tmpl", "up2.tmpl", "extra"],
        )
        self.assertEqual(
            [(p, r.kind, r.line) for p, r in report.conflicts], [("d/mine/clash", "local", 5), ("up.tmpl", "local", 3)]
        )
        self.assertEqual([r.pattern for r in report.unmatched], ["gone"])
        self.assertEqual(report.unregistered, ["extra"])

    def test_skipped_upstream_file_on_overlay_is_no_conflict(self):
        text = "base a\nreference cn > copy = en\nskip en\n"
        report = self.validate(text, ["cn", "en"], local={"copy", "en"}, local_files=["copy", "en"])
        self.assertEqual(report.conflicts, [])
        self.assertEqual(report.shadowed, [])
        self.assertEqual(report.unregistered, [])
        unruled = self.validate("base a\nreference cn > copy = en\n", ["cn", "en"], local={"copy", "en"})
        self.assertEqual([p for p, _ in unruled.conflicts], ["en"])

    def test_local_file_on_upstream_path_needs_a_rule_that_keeps_it(self):
        text = "base a\nreference mine > mcopy = mine\nwatch seen\nskip dropped\ninherit up > copy\n"
        report = self.validate(
            text,
            ["mine", "seen", "dropped", "other", "up"],
            local={"copy", "mcopy", "mine"},
            texts={"up.tmpl": "copy"},
            local_files=["mine", "mcopy", "seen", "dropped", "other", "up", "up.tmpl", "copy"],
        )
        self.assertEqual(report.unregistered, ["seen", "dropped", "other", "up"])


class CheckCommandTest(unittest.TestCase):
    def run_check(self, report):
        with mock.patch.object(cli, "git", return_value="/repo\n"), \
                mock.patch.object(cli.sync, "load_rules", return_value=(rules.Rules(), report)), \
                contextlib.redirect_stdout(io.StringIO()):
            return cli.cmd_check(mock.Mock(), argparse.Namespace())

    def test_fails_when_a_file_has_no_handling(self):
        self.assertEqual(self.run_check(rules.Report()), 0)
        self.assertEqual(self.run_check(rules.Report(unclassified=["new"])), 1)
        self.assertEqual(self.run_check(rules.Report(unregistered=["stray"])), 1)
        self.assertEqual(self.run_check(rules.Report(unmatched=[rules.Rule(1, "skip", "gone")])), 0)


if __name__ == "__main__":
    unittest.main()
