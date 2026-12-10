import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bin"))
sys.path.insert(0, os.path.dirname(__file__))

from test_sync import ISOLATED_ENV, Fixture, commit, setUpModule, tearDownModule, write  # noqa: E402,F401
from upstream_sync import sync  # noqa: E402
from upstream_sync.drift import Drift, drift  # noqa: E402
from upstream_sync.gitcmd import git, rev  # noqa: E402

COPY = ".chezmoitemplates/zsh/upstream.dot_zshrc"


class DriftTest(Fixture):
    def mirror(self):
        sync.update_mirror(self.cfg, "2026-01-01")

    def record(self, upstream_commit, files=None):
        """在 main 上提交 files，并用 trailer 记下这个上游 commit 已经处理。"""
        for path, content in (files or {}).items():
            if content is None:
                os.remove(os.path.join(self.repo, path))
            else:
                write(self.repo, path, content)
        commit(self.repo, f"sync\n\nUpstream-Commit: {upstream_commit}\nUpstream-Decision: accepted")

    def test_matching_files_and_files_not_followed_are_not_reported(self):
        self.mirror()
        # Brewfile 是 skip，本地内容和上游不同。
        self.assertEqual(drift(self.cfg, self.repo), [])

    def test_hand_edit_of_copy_is_reported_against_upstream_path(self):
        self.mirror()
        write(self.repo, COPY, "zshrc v1 edited\n")
        self.assertEqual(drift(self.cfg, self.repo), [Drift(COPY, "dot_zshrc", "content", None)])

    def test_mode_change_alone_is_reported(self):
        self.mirror()
        os.chmod(os.path.join(self.repo, ".chezmoiscripts/run_a.sh"), 0o644)
        self.assertEqual(
            drift(self.cfg, self.repo),
            [Drift(".chezmoiscripts/run_a.sh", ".chezmoiscripts/run_a.sh", "mode", None)],
        )

    def test_pending_commit_keeps_old_version_expected(self):
        change = self.upstream_commit("zshrc v2", {"dot_zshrc": "zshrc v2\n", ".chezmoiscripts/run_b.sh": "echo b\n"})
        self.mirror()
        self.assertEqual(drift(self.cfg, self.repo), [])
        write(self.repo, COPY, "zshrc v2\n")
        self.assertEqual(drift(self.cfg, self.repo), [Drift(COPY, "dot_zshrc", "content", change)])

    def test_recorded_commit_must_be_applied(self):
        change = self.upstream_commit("zshrc v2", {"dot_zshrc": "zshrc v2\n"})
        self.mirror()
        self.record(change)
        self.assertEqual(drift(self.cfg, self.repo), [Drift(COPY, "dot_zshrc", "content", None)])
        self.record(change, {COPY: "zshrc v2\n"})
        self.assertEqual(drift(self.cfg, self.repo), [])

    def test_file_deleted_upstream_must_be_gone_locally(self):
        change = self.upstream_commit("drop run_a", {".chezmoiscripts/run_a.sh": None})
        self.mirror()
        self.record(change)
        self.assertEqual(
            drift(self.cfg, self.repo),
            [Drift(".chezmoiscripts/run_a.sh", ".chezmoiscripts/run_a.sh", "extra", None)],
        )

    def test_missing_local_file_is_reported(self):
        self.mirror()
        os.remove(os.path.join(self.repo, ".chezmoiscripts/run_a.sh"))
        self.assertEqual(
            drift(self.cfg, self.repo),
            [Drift(".chezmoiscripts/run_a.sh", ".chezmoiscripts/run_a.sh", "missing", None)],
        )

    def test_pending_rewrite_expects_the_old_version(self):
        old = self.upstream_commit("zshrc v2", {"dot_zshrc": "zshrc v2\n"})
        self.mirror()
        self.record(old, {COPY: "zshrc v2\n"})
        # 上游 amend 了这个 commit：作者和作者时间不变，内容改了。
        git("reset", "--quiet", "--hard", self.base, cwd=self.up)
        os.environ["GIT_AUTHOR_NAME"] = "Upstream Author"
        try:
            git("cherry-pick", "--quiet", old, cwd=self.up)
            write(self.up, "dot_zshrc", "zshrc v2b\n")
            git("add", "-A", cwd=self.up)
            git("commit", "--quiet", "--amend", "--no-edit", cwd=self.up)
        finally:
            os.environ["GIT_AUTHOR_NAME"] = ISOLATED_ENV["GIT_AUTHOR_NAME"]
        new = rev("HEAD", self.up)
        sync.update_mirror(self.cfg, "2026-01-02", accept_rewrite=True)
        self.assertEqual(drift(self.cfg, self.repo), [])
        write(self.repo, COPY, "zshrc v2b\n")
        self.assertEqual(drift(self.cfg, self.repo), [Drift(COPY, "dot_zshrc", "content", new)])


if __name__ == "__main__":
    unittest.main()
