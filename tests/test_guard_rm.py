"""The PreToolUse hook that refuses to delete the shared Claude temp root."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "skills/pr-protocol/hooks/aos-guard-rm.py"
TMPDIR = "/var/folders/ab/cd1234/T/"
SESSION = "/private/tmp/claude-501/-Users-me-code-app/0b9f6c3e-1a2b-4c5d-8e7f-001122334455"
SESSION_ID = "-Users-me-code-app/0b9f6c3e-1a2b-4c5d-8e7f-001122334455"


def run(
    command: str,
    *,
    cwd: str = "/Users/me/code/app",
    tool: str = "Bash",
    raw: str | None = None,
    tmpdir: str | None = TMPDIR,
):
    env = {**os.environ, "HOME": "/Users/me"}
    env.pop("TMPDIR", None)
    if tmpdir is not None:
        env["TMPDIR"] = tmpdir
    payload = raw if raw is not None else json.dumps(
        {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": command}, "cwd": cwd}
    )
    out = subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True, env=env)
    if out.returncode:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)["hookSpecificOutput"] if out.stdout.strip() else None


DENIED = [
    "rm -rf /tmp/claude-501",  # the incident
    "rm -rf /private/tmp/claude-501/",
    "rm -r -f //tmp//claude-501",
    "rm -fr /tmp/claude-501/-Users-me-code-app",
    f"rm --recursive --force {SESSION}",
    f"rm -rf {SESSION}/",
    "rm /tmp/claude-501",
    "sudo rm -rf /tmp",
    "sudo -u root rm -rf /private/tmp",
    "command rm -rf /tmp/claude-501",
    "/bin/rm -rf /tmp/claude-501",
    "env FOO=1 rm -rf /tmp/claude-501",
    "rm -rf \"$TMPDIR\"",
    "rm -rf ${TMPDIR}",
    f"rm -rf {TMPDIR}",
    f"rm -rf {TMPDIR}claude-501/x",
    "rm -rf /",
    "rm -rf /private",
    "rm -rf /tmp/claude-501/x/..",
    # globs
    "rm -rf /tmp/claude-*",
    "rm -rf /tmp/claude-*/*",
    "rm -rf /tmp/*",
    "rm -rf /private/tmp/claude-501/*/*",
    "rm -rf /tmp/claude-[0-9]*",
    "rm -rf $TMPDIR/*",
    # rmdir, unlink, find
    "rmdir /tmp/claude-501/-Users-me-code-app",
    "find /tmp/claude-501 -type f -delete",
    "find /private/tmp -name 'claude-*' -exec rm -rf {} +",
    "find -L /tmp/claude-501/-Users-me-code-app -mindepth 1 -execdir /bin/rm -f {} \\;",
    "find / -name foo -delete",
    # lists, pipes, shells
    "echo hi && rm -rf /tmp/claude-501",
    "false || rm -rf /tmp/claude-501",
    "ls; rm -rf /tmp/claude-501",
    "ls | rm -rf /tmp/claude-501",
    "echo start\nrm -rf /tmp/claude-501\necho done",
    "rm -rf /tmp/claude-501 2>/dev/null",
    "bash -c 'rm -rf /tmp/claude-501'",
    "sh -lc \"cd /tmp && rm -rf claude-501\"",
    "eval 'rm -rf /tmp/claude-501'",
    "(rm -rf /tmp/claude-501)",
    "cd /tmp && rm -rf claude-501",
    "cd /private/tmp/claude-501 && rm -rf ./*",
    "xargs rm -rf /tmp/claude-501",
    # the uid as a variable or a command substitution
    "rm -rf /tmp/claude-$(id -u)",
    "rm -rf /tmp/claude-$( id -u )",
    "rm -rf \"/private/tmp/claude-$(/usr/bin/id -u)\"",
    "rm -rf /tmp/claude-$UID",
    "rm -rf /tmp/claude-${UID}",
    "rm -rf \"/tmp/claude-${EUID}\"",
    "rm -rf /tmp/claude-$EUID/-Users-me-code-app",
    "rm -rf /tmp/claude-`id -u`",
    "rm -rf \"/tmp/claude-`id -u`/\"",
    f"rm -rf /tmp/claude-$UID/{SESSION_ID}",
    "rm -rf /tmp/claude-$(id -u)/*",
    "bash -c 'rm -rf /tmp/claude-$UID'",
    "rm -rf \"${TMPDIR:-/tmp}/claude-501\"",
    "rm -rf ${TMPDIR-/tmp}/claude-$(id -u)",
    "rm -rf ${TMPDIR:=/tmp}/claude-501/-Users-me-code-app",
    "rm -rf \"${TMPDIR:-/tmp}\"",
    # rm after a shell keyword
    "if [ -d /tmp/claude-501 ]; then rm -rf /tmp/claude-501; fi",
    "if [ -d /tmp/claude-501 ]\nthen\n  rm -rf /tmp/claude-501\nfi",
    "if rm -rf /tmp/claude-501; then :; fi",
    "if false; then :; elif rm -rf /tmp/claude-501; then :; fi",
    "if false; then :; else rm -rf /tmp/claude-501; fi",
    "{ rm -rf /tmp/claude-501; }",
    "! rm -rf /tmp/claude-501",
    "while :; do rm -rf /tmp/claude-501; done",
    "until false; do rm -rf /tmp/claude-501; done",
    "for d in a b; do rm -rf /tmp/claude-501; done",
    "if ! sudo rm -rf /tmp; then :; fi",
    "if [ -d \"/tmp/claude-$(id -u)\" ]; then rm -rf \"/tmp/claude-$(id -u)\"; fi",
    # a `# comment` ends at its newline; the next line is a command
    "cd /tmp  # go to tmp\nrm -rf claude-501",
    "echo cleaning # step 1\nrm -rf /tmp/claude-501",
    # a `\` line continuation joins two lines into one command
    "rm -rf \\\n  /tmp/claude-501",
    "rm -rf /tmp/foo \\\n  /tmp/claude-501",
    "find /tmp/claude-501 \\\n  -name '*.output' -delete",
    "rm -rf /tmp/claude-\\\n501",
    "echo foo\\\\\nrm -rf /tmp/claude-501",  # `\\` is a literal backslash: the newline still ends the line
    # a wrapper's value
    "timeout 10 rm -rf /tmp/claude-501",
    # quotes shlex cannot read (`$'...'`) before a newline
    "echo $'it\\'s' ;\nrm -rf /tmp/claude-501",
    "echo $'it\\'s' &&\nrm -rf /tmp/claude-501",
    # a comment ends at its newline: a `\` at its end continues nothing, a quote or `<<` in it opens nothing
    "# note: C:\\\nrm -rf /tmp/claude-501",
    "# don't panic\nrm -rf /tmp/claude-501",
    "# see <<EOF\nrm -rf /tmp/claude-501",
    "rm -rf /tmp/claude-501  # clean up",
    # a `#` inside a word, quoted or escaped starts no comment
    "echo a#b; rm -rf /tmp/claude-501",
    "curl http://x/#frag && rm -rf /tmp/claude-501",
    "echo $#; rm -rf /tmp/claude-501",
    "echo ${#arr[@]}; rm -rf /tmp/claude-501",
    "echo issue#123 && rm -rf /tmp/claude-501",
    "echo `date`#x; rm -rf /tmp/claude-501",
    "echo $(date)#x; rm -rf /tmp/claude-501",
    "echo '#'; rm -rf /tmp/claude-501",
    "echo \"a # b\" && rm -rf /tmp/claude-501",
    "echo \\# x; rm -rf /tmp/claude-501",
    # a `\` line continuation inside double quotes
    "rm -rf \"/tmp/claude-\\\n501\"",
    # not a heredoc: a here-string, a shift, a delimiter with no end line
    "cat <<< \"x\"\nrm -rf /tmp/claude-501",
    "echo $((1<<x))\nrm -rf /tmp/claude-501",
]

ALLOWED = [
    f"rm -rf {SESSION}/scratchpad/foo",
    f"rm -rf {SESSION}/scratchpad",
    f"rm -rf {SESSION}/scratchpad/*",
    f"rm -f {SESSION}/tasks/b1x2.output",
    f"find {SESSION}/scratchpad -name '*.log' -delete",
    f"rmdir {SESSION}/scratchpad/empty",
    "rm -rf /tmp/claude-notes.md",
    "rm -rf /tmp/foo.txt /tmp/build-cache",
    f"rm -rf {TMPDIR}pytest-of-me",
    "rm -rf ./target node_modules",
    "find /tmp/claude-501 -name '*.output'",
    "ls -la /tmp/claude-501",
    "du -sh /tmp/claude-*",
    "git commit -m 'never rm -rf /tmp/claude-501'",
    "echo 'rm -rf /tmp' > notes.txt",
    "grep -rn 'rm -rf /tmp/claude-501' .",
    "cat > notes.md <<'EOF'\nrm -rf /tmp/claude-501\nEOF\necho ok",
    "",
    # the uid as a variable, below a session directory or not a claude-<uid> dir
    f"rm -rf /tmp/claude-$UID/{SESSION_ID}/scratchpad/foo",
    f"rm -rf \"/tmp/claude-$(id -u)/{SESSION_ID}/scratchpad\"",
    "rm -f /tmp/claude-$UID.log",
    "rm -rf /tmp/$name",
    "rm -rf \"${TMPDIR:-/tmp}/pytest-of-me\"",
    "echo /tmp/claude-$(id -u)",
    "ls /tmp/claude-`id -u`",
    # shell keywords before a safe command
    f"if [ -d {SESSION}/scratchpad/foo ]; then rm -rf {SESSION}/scratchpad/foo; fi",
    "while read -r f; do rm -f \"$f\"; done < list.txt",
    "{ echo /tmp/claude-501; }",
    "if [ -d /tmp/claude-501 ]; then echo yes; fi",
    # comments and line continuations
    "ls /tmp/claude-501  # then rm -rf /tmp/claude-501\necho ok",
    f"rm -rf \\\n  {SESSION}/scratchpad/foo",
    # a redirection's fd number is not an operand (`2` from this cwd would be a session directory)
    f"cd /tmp/claude-501 && rm -rf {SESSION_ID}/scratchpad/foo 2>/dev/null",
    # a `#` inside quotes is no comment: the newline after it is quoted too
    "echo \"a # b\nrm -rf /tmp/claude-501\"",
    "echo 'a # b\nrm -rf /tmp/claude-501'",
    # a `#` inside a word, with no rm after it
    "echo a#b",
    "curl -s http://example.com/#frag",
    # a scratchpad delete split across lines, and after a comment that ends in `\`
    f"rm -rf {SESSION}/scratch\\\npad/foo",
    f"rm -rf \"{SESSION}/scratch\\\npad/foo\"",
    f"# note: C:\\\nrm -rf {SESSION}/scratchpad/foo",
    # heredoc bodies are data, whatever the delimiter and wherever the heredoc is
    "git commit -F- <<'END-MSG'\nrm -rf /tmp/claude-501\nEND-MSG",
    "cat <<-\"EOF\" > notes.md\n\trm -rf /tmp/claude-501\n\tEOF",
    "git commit -m \"$(cat <<'EOF'\nfix: it's \"done\"\n\nrm -rf /tmp/claude-501\nEOF\n)\"",
]


class Guard(unittest.TestCase):
    def denied(self, command, **options):
        out = run(command, **options)
        self.assertIsNotNone(out, command)
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn("aos-guard-rm: refused", out["permissionDecisionReason"])

    def allowed(self, command, **options):
        self.assertIsNone(run(command, **options), command)

    def test_denies_deleting_the_temp_root(self):
        for command in DENIED:
            with self.subTest(command=command):
                self.denied(command)

    def test_allows_other_commands(self):
        for command in ALLOWED:
            with self.subTest(command=command):
                self.allowed(command)

    def test_relative_paths_start_at_the_payload_cwd(self):
        self.denied("rm -rf ../..", cwd=SESSION + "/scratchpad")
        self.allowed("rm -rf foo bar/*", cwd=SESSION + "/scratchpad")

    def test_tmpdir_defaults(self):
        for command in ('rm -rf "${TMPDIR:-/tmp}/claude-501"', "rm -rf ${TMPDIR-/tmp}"):
            with self.subTest(command=command):
                self.denied(command, tmpdir=None)
        elsewhere = 'rm -rf "${TMPDIR:-/Users/me/elsewhere}"'
        self.denied(elsewhere)
        self.allowed(elsewhere, tmpdir=None)
        self.denied('rm -rf "${TMPDIR:-/tmp}"', tmpdir="")

    def test_other_tools_are_not_read(self):
        self.allowed("rm -rf /tmp/claude-501", tool="Write")

    def test_fails_open_on_bad_input(self):
        for raw in ("", "not json", "[]"):
            with self.subTest(raw=raw):
                self.assertIsNone(run("", raw=raw))
