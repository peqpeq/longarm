"""Entry point of the service."""
import sys

from longarm.server.app import serve
from longarm.system import discord


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command.startswith("discord-"):
        discord.command([command.removeprefix("discord-"), *sys.argv[2:]])
    else:
        serve(command)


if __name__ == "__main__":
    main()
