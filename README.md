![longarm](art/banner.png)

**longarm** turns an Android phone into a remote for your Linux PC, from anywhere.
It is three small pieces: a phone app, a background service and a desktop settings app.
The phone and the computer talk only over your own [Tailscale](https://tailscale.com) network: no cloud, no accounts.

## Features

- **Live screen** with sound: H.264 encoded on the GPU, monitor and quality switching, pinch to zoom
- **Remote control**: mouse gestures (direct touch or touchpad) and live keyboard typing
- **Player and sound**: media keys, volume, microphone, audio output
- **Power**: lock, unlock, monitors off, "I'm away" mode, sleep, reboot, shut down, Wake-on-LAN
- **Windows**: see what is open, focus or close it
- **Exchange**: clipboard both ways (text and images), send files to the computer
- **Commands in plain words**: common phrases run instantly, the rest go to the agent you choose
- **Several computers**: one or many, switched from the top of the app and from the widget
- **Token counter**: how much the agent spent today, this month and in total
- **Home screen widget**

The interface of the apps is currently in Russian.

## Desktop app

<img src="docs/desktop.png" alt="longarm desktop app" width="360">

Start or stop the service, shut the phone out with one button, unpair it, choose what it may do
(screen, input, clipboard, files, power, chat), manage the list of computers and pick the chat agent:

| Agent | What it uses | Tokens counted |
|---|---|---|
| Claude | the [Claude Code](https://claude.com/claude-code) CLI you are signed in to | yes |
| Ollama | a local model | yes |
| Your own command | any program that reads the prompt on stdin and prints the answer | no, only requests |
| None | the built-in phrases only | |

## Requirements

| Part | Needs |
|---|---|
| Computer | Linux with KDE Plasma 6 on Wayland, Tailscale, Python 3 with PyGObject and PyQt6, GStreamer with `pipewiresrc` and `nvh264enc` (NVIDIA GPU), ffmpeg, openssl |
| Phone | Android 11 or newer, Tailscale |
| Building the app | Android SDK 34, a JDK (no Gradle) |

## Install with an AI agent

Paste this into a coding agent (Claude Code or similar) on the computer you want to control:

```text
Install longarm from https://github.com/peqpeq/longarm on this computer.
Read the README first. Check the requirements (KDE Plasma 6 on Wayland, Tailscale, the Python,
GStreamer and ffmpeg parts) and tell me what is missing before installing anything.
Then clone the repository, run desktop/install.sh, open the longarm desktop app and help me fill in
my computers. Build app/build/remote.apk and install it on my phone over USB with adb.
Ask me before every command that needs sudo, and do not print or upload the token.
Finally, open TCP port 8765 for my phone's Tailscale address only, and check that the service answers.
```

## Install by hand

**1. Computer**

```sh
git clone https://github.com/peqpeq/longarm.git
cd longarm
sh desktop/install.sh
```

This creates the secret token, installs the `phone-remote` user service and adds **longarm** to the application menu.
Allow TCP port 8765 in your firewall, for your phone's Tailscale address only.

**2. Phone**

In the desktop app press the button that writes the phone settings (it fills `app/assets/computers.json`,
see `computers.example.json`), then:

```sh
sh app/build.sh
adb install -r app/build/remote.apk
```

The APK contains your token. Do not share it.

**More computers**

Run `desktop/install.sh` on each one, then add it on the first computer: enter its Tailscale address and press
the button that asks it for the rest. Either copy the same `~/.config/phone-remote/token` to all of them or
enter each token in the list. Write the phone settings again and rebuild the app. The first computer in the
list runs the chat.

## Security

- The service listens on the Tailscale address only, and every request carries a secret token.
- Watching the screen, controlling it and unlocking the computer also need a signature made by a key inside
  the phone's Android Keystore, released by your fingerprint. The token alone is not enough.
- The first phone key sent to a computer is remembered. Unpair it in the desktop app to pair another phone.
- The chat can only run actions from a fixed list; nothing is executed as a shell command.

## Layout

| Path | What |
|---|---|
| `app/` | Android app in plain Java: `Main` is the shell, `*Page` are the tabs, `VideoStream`, `Gestures`, `PcInput` handle the screen |
| `server/agent.py`, `server/remote/` | the service: HTTP, security, chat, actions, sound, players, windows, screen |
| `server/video.py`, `server/portal.py` | screen streaming and input through the KDE portal |
| `desktop/` | settings app and installer |
| `art/` | icon and banner, plus the scripts that turn them into app resources |

## License

[MIT](LICENSE). The app uses the [Inter](https://rsms.me/inter/) typeface ([license](app/OFL-Inter.txt)).
