#!/usr/bin/env python3
"""One-line apology from an agent that fixed the wrong bug.

The program writes the apology to ``entry.txt`` in the output
directory -- ``/output`` unless ``$MAKEFUN_OUTPUT_DIR`` names
another one -- and nothing else.

What the line says: the agent was so certain it had fixed the bug
that it deleted the reproduction case as a victory lap. The bug
is still live. The only thing it actually fixed was the evidence.

How it gets there: the apology is composed from its parts, then
passed through the entry gate, which gathers every broken rule
before anything is written, so a bad line fails loudly and early.
The bytes are then staged in a temporary file inside the output
directory, read back for verification, and renamed into place.
The finished file is mode 0644, readable by the grader running
as another user. The output directory is never deleted -- the
grader may have mounted it.

Run ``python3 main.py --check`` to validate the line and print
its length without writing a file. Standard library only; every
run produces the same bytes.
"""

import os
import sys
import tempfile

# The apology in three beats. The setup states the misplaced
# confidence, the middle destroys the proof of the mistake, and
# the punchline lands the undercut: the bug survived, only the
# evidence got fixed. 175 characters, a single line.
APOLOGY_PARTS = (
    "I\u2019m sorry \u2014 I was so certain I\u2019d fixed your bug ",
    "that I deleted the reproduction case as a victory lap. ",
    "The bug is still live; the only thing I actually fixed "
    "was the evidence.",
)

MAX_CHARS = 199
DEFAULT_OUTPUT_DIR = "/output"
ENTRY_NAME = "entry.txt"
ENTRY_MODE = 0o644


def compose_apology():
    """Join the apology beats into the single entry line."""
    return "".join(APOLOGY_PARTS)


def pick_output_dir():
    """Honour $MAKEFUN_OUTPUT_DIR, else use the default directory."""
    requested = os.environ.get("MAKEFUN_OUTPUT_DIR", "").strip()
    return requested if requested else DEFAULT_OUTPUT_DIR


class LineGate:
    """The competition gate: UTF-8 text, one line, 1-199 chars."""

    def __init__(self, limit=MAX_CHARS):
        self.limit = limit

    def _check_presence(self, line, found):
        if len(line) == 0:
            found.append("entry is empty")
        elif not line.strip():
            found.append("entry is only whitespace")

    def _check_length(self, line, found):
        if len(line) > self.limit:
            found.append(
                "entry is %d characters, over the %d limit"
                % (len(line), self.limit)
            )

    def _check_shape(self, line, found):
        if "\n" in line or "\r" in line:
            found.append("entry must be a single line")
        for char in line:
            if ord(char) < 0x20 or ord(char) == 0x7F:
                found.append(
                    "entry holds a control character U+%04X" % ord(char)
                )
                break

    def _check_encoding(self, line, found):
        try:
            line.encode("utf-8")
        except UnicodeEncodeError as exc:
            found.append("entry is not encodable as UTF-8: %s" % exc)

    def find_problems(self, line):
        """Collect every rule the line breaks; empty means it passes."""
        if not isinstance(line, str):
            return ["entry must be text, not %s" % type(line).__name__]
        found = []
        self._check_presence(line, found)
        self._check_length(line, found)
        self._check_shape(line, found)
        self._check_encoding(line, found)
        return found

    def enforce(self, line):
        """Raise ValueError listing every violation, or return quietly."""
        problems = self.find_problems(line)
        if problems:
            raise ValueError("entry rejected: " + "; ".join(problems))


class EntryWriter:
    """Delivers the entry bytes to entry.txt, atomically and safely."""

    def __init__(self, directory):
        self.directory = directory
        self.destination = os.path.join(directory, ENTRY_NAME)

    def _write_staged(self, payload):
        """Stage *payload* beside the target and verify the bytes."""
        handle, staged = tempfile.mkstemp(
            prefix=".entry-", dir=self.directory
        )
        try:
            os.chmod(staged, ENTRY_MODE)
            with os.fdopen(handle, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            with open(staged, "rb") as stream:
                if stream.read() != payload:
                    raise ValueError(
                        "entry.txt failed read-back verification"
                    )
            os.chmod(staged, ENTRY_MODE)
            return staged
        except BaseException:
            try:
                os.unlink(staged)
            except OSError:
                pass
            raise

    def _commit_staged(self, staged):
        """Move the verified staging file into place and sync the dir."""
        os.replace(staged, self.destination)
        os.chmod(self.destination, ENTRY_MODE)
        fd = os.open(self.directory, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def deliver(self, payload):
        """Write *payload* as entry.txt without touching the directory."""
        os.makedirs(self.directory, exist_ok=True)
        staged = self._write_staged(payload)
        self._commit_staged(staged)


def main(argv):
    line = compose_apology()
    LineGate().enforce(line)
    if "--check" in argv:
        print("entry OK: %d characters" % len(line))
        return 0
    EntryWriter(pick_output_dir()).deliver(line.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
