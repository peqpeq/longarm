#!/usr/bin/env python3
"""Mouse and keyboard of the computer without a picture: the phone is a touchpad.

stdin takes "rel DX DY", "click", "right", "down", "up", "scroll STEPS", "key NAME", "type HEX.HEX".
"""
import signal, sys

from gi.repository import GLib

from portal import DesktopSession


def carry_out(session, word, args):
    if word == "rel":
        session.glide(float(args[0]), float(args[1]))
    elif word in ("click", "right"):
        button = "left" if word == "click" else "right"
        session.button(button, True)
        session.button(button, False)
    elif word in ("down", "up"):
        session.button("left", word == "down")
    elif word == "scroll":
        session.scroll(int(args[0]))
    elif word == "key":
        session.press(args[0])
    elif word == "type":
        session.type_text("".join(chr(int(code, 16)) for code in args[0].split(".")))


def main():
    session = DesktopSession()
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    for line in sys.stdin:
        if words := line.split():
            try:
                carry_out(session, words[0], words[1:])
            except (KeyError, IndexError, ValueError) as error:
                print("input:", words, error, file=sys.stderr)
            except GLib.Error as error:      # the session was closed on the computer: the next command opens a new one
                sys.exit(f"input: {error}")


if __name__ == "__main__":
    main()
