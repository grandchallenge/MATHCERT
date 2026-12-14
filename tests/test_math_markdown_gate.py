"""Hostile and positive tests for pre-admission mathematical Markdown syntax."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
from math_markdown_gate import issues, newly_introduced


class MathematicalMarkdownGateTests(unittest.TestCase):
    def kinds(self, text):
        return {row[0] for row in issues(text)}

    def test_valid_display_and_inline(self):
        text = "Prose with $x+y$.\n\n$$\n\\frac{a}{b}=c\n$$\n\nNext paragraph.\n"
        self.assertEqual([], issues(text))

    def test_blank_line_before_display_required(self):
        self.assertIn("display-opening-needs-blank-line",
                      self.kinds("Prose.\n$$\nx=y\n$$\n\nEnd.\n"))

    def test_blank_line_after_display_required(self):
        self.assertIn("display-closing-needs-blank-line",
                      self.kinds("Prose.\n\n$$\nx=y\n$$\nNext.\n"))

    def test_inline_double_dollar_rejected(self):
        self.assertIn("display-delimiter-not-on-own-line",
                      self.kinds("Formula $$x+y$$ embedded in prose."))

    def test_unpaired_dollar_rejected(self):
        self.assertIn("unpaired-inline-dollar",
                      self.kinds("A broken $x+y expression"))

    def test_prose_adjacency_rejected(self):
        self.assertIn("inline-math-touching-prose",
                      self.kinds("The fixed-$u$ regime.\n"))

    def test_disallowed_operator_in_display(self):
        self.assertIn("unsupported-operatorname",
                      self.kinds("\n$$\n\\operatorname{Var}(X)\n$$\n"))

    def test_legacy_delimiter(self):
        self.assertIn("legacy-inline-delimiter",
                      self.kinds(r"Legacy \(x+y\)."))

    def test_unclosed_display(self):
        self.assertIn("unclosed-display", self.kinds("Before\n\n$$\na=b\n"))

    def test_fenced_and_inline_code_are_ignored(self):
        source = (
            "Example:\n\n"
            "~~~markdown\n"
            "$$\n"
            "\\operatorname{Var}\n"
            "~~~\n\n"
            "Literal code: " + chr(96) + r"\operatorname{Var}" + chr(96) + ".\n"
        )
        self.assertEqual([], issues(source))

    def test_unchanged_historical_error_not_promoted_to_new_error(self):
        old = "Old issue:\n$$\nx=y\n$$\n\n"
        new = "Introduction.\n\n" + old
        self.assertEqual([], newly_introduced(old, new))

    def test_new_error_fails_even_with_historical_debt(self):
        old = "Old issue:\n$$\nx=y\n$$\n\n"
        new = old + "A fresh bad-$x$ line.\n"
        self.assertIn("inline-math-touching-prose",
                      {x[0] for x in newly_introduced(old, new)})

    def test_fixed_historical_error_is_accepted(self):
        old = "Old issue:\n$$\nx=y\n$$\n"
        new = "Old issue:\n\n$$\nx=y\n$$\n"
        self.assertEqual([], newly_introduced(old, new))

    def test_control_character_corruption_in_math(self):
        for char in ("\x08", "\x0c", "\x0b", "\x07"):
            with self.subTest(char=repr(char)):
                bad = "$$\n" + char + "egin{cases}x\\end{cases}\n$$\n"
                self.assertIn("unexpected-control-character", self.kinds(bad))
        good = "\n$$\n" + r"\begin{cases}x,&a=1,\\0,&a=0.\end{cases}" + "\n$$\n"
        self.assertEqual([], issues(good))

    def test_grandfathered_control_character_and_repair(self):
        old = "Bad $\x08eta$.\n"
        self.assertEqual([], newly_introduced(old, old))
        self.assertEqual([], newly_introduced(old, r"Good $\beta$."))

    def test_blank_document_no_math_passes(self):
        self.assertEqual([], issues("# Ordinary prose\n\nNothing special.\n"))



    def test_tex_body_rejects_balanced_markdown_with_invalid_tex(self):
        cases = {
            r"$\frac{1}{$": "tex-unclosed-brace",
            r"$x}$": "tex-unmatched-closing-brace",
            r"$\frac{1}$": "tex-missing-macro-argument",
            r"$\binom{n}$": "tex-missing-macro-argument",
            r"$\begin{matrix}x\end{cases}$": "tex-mismatched-environment",
            r"$\begin{matrix}x$": "tex-unclosed-environment",
            r"$\end{matrix}$": "tex-mismatched-environment",
            r"$\begin matrix$": "tex-malformed-environment-name",
            r"$\left(x$": "tex-unclosed-left",
            r"$x\right)$": "tex-unmatched-right",
            r"$\verb|abc$": "tex-unclosed-verbatim",
        }
        for text, kind in cases.items():
            with self.subTest(text=text):
                self.assertIn(kind, self.kinds(text))

    def test_tex_body_positive_controls(self):
        expressions = (
            r"\frac{a+b}{c}",
            r"\frac12",
            r"\frac{\alpha}{\beta}",
            r"\{x\mid x\in A\}",
            r"\left.\frac{a}{b}\right|_0^1",
            r"\left(\left[x\right]\right)",
            r"\begin{aligned} a&=b\\ c&=d\end{aligned}",
            r"\begin{matrix}a&\begin{matrix}b\end{matrix}\end{matrix}",
            r"\verb|{literal}|",
            r"\frac{\verb|{|}{2}",
            r"\text{100\%}",
            r"\newcommand{\myop}{x}\myop",
        )
        for expression in expressions:
            with self.subTest(expression=expression):
                self.assertEqual([], issues("$" + expression + "$"))

    def test_multiline_tex_environment_and_comment(self):
        good = "\n$$\n" + r"\begin{aligned}" + "\n" + r"x&=\frac{1}{2} % } ignored" + "\n" + r"\end{aligned}" + "\n$$\n"
        self.assertEqual([], issues(good))
        bad = good.replace(r"\end{aligned}", r"\end{matrix}")
        self.assertIn("tex-mismatched-environment", self.kinds(bad))

    def test_tex_error_identity_not_truncated(self):
        old = "$" + "x" * 240 + r"\frac{1}{$"
        new = "$" + "x" * 240 + r"\frac{2}{$"
        self.assertEqual([], newly_introduced(old, old))
        self.assertIn("tex-unclosed-brace", {x[0] for x in newly_introduced(old, new)})
        self.assertEqual([], newly_introduced(old, "$x$"))

    def test_tex_body_literal_code_remains_excluded(self):
        self.assertEqual([], issues("Example: " + chr(96) + r"$\frac{1}{$" + chr(96)))
        self.assertEqual([], issues("~~~tex\n" + r"\begin{matrix}" + "\n~~~\n"))





class TransitionGateTests(unittest.TestCase):
    def test_real_git_transition_and_event_binding(self):
        import subprocess
        from tempfile import TemporaryDirectory
        from math_markdown_transition import endpoints, transition_issues
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            def git(*args):
                return subprocess.check_output(["git", "-C", tmp, *args],
                                               stderr=subprocess.STDOUT).decode().strip()
            git("init", "-b", "main")
            git("config", "user.name", "Fixture")
            git("config", "user.email", "fixture@example.invalid")
            (repo / "old.md").write_text(r"Old $\frac{1}{$")
            git("add", ".")
            git("commit", "-m", "base")
            base = git("rev-parse", "HEAD")
            git("checkout", "-b", "candidate")
            (repo / "old.md").write_text(r"Old $\frac{1}{$" + "\nAdded prose.\n")
            (repo / "new ü.md").write_text(r"Bad $\frac{2}{$")
            (repo / "example.py").write_text(r"Not Markdown $\frac{3}{$")
            git("add", ".")
            git("commit", "-m", "candidate")
            candidate = git("rev-parse", "HEAD")
            git("checkout", "main")
            git("merge", "--no-ff", "candidate", "-m", "synthetic merge")
            head = git("rev-parse", "HEAD")
            event = {"pull_request": {"head": {"sha": candidate}}}
            self.assertEqual((base, head), endpoints(repo, "pull_request", event, head))
            self.assertEqual((base, head), endpoints(repo, "push",
                             {"before": base, "after": head}, head))
            defects = transition_issues(repo, base, head)
            self.assertTrue(defects)
            self.assertTrue(all(x.startswith("new ü.md:") for x in defects), defects)
            with self.assertRaises(ValueError):
                endpoints(repo, "pull_request", {"pull_request": {"head": {"sha": base}}}, head)
            with self.assertRaises(ValueError):
                endpoints(repo, "push", {"before": "0" * 40, "after": head}, head)
            self.assertIsNone(endpoints(repo, "workflow_dispatch", {}, head))
            (repo / "new ü.md").write_text(r"Good $\frac{2}{3}$.")
            git("add", ".")
            git("commit", "-m", "repair")
            self.assertEqual([], transition_issues(repo, base, git("rev-parse", "HEAD")))


if __name__ == "__main__":
    unittest.main()
