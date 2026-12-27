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
- **Several chats** side by side, closed when you are done
- **Statistics**: tokens today, by day, by model and by chat
- **Notifications and calls** of the phone, shown on the computer
- **Home screen widget**

The interface of the apps is currently in Russian.

## Languages

English, Russian and Estonian, in the desktop app, the phone app, the widget and the answers of the service. Both apps follow the system language; change it in **Settings** on the computer or behind the gear on the phone. A translation is one file in `lang/`.

## Desktop app

<img src="docs/desktop.png" alt="statistics view" width="360"> <img src="docs/settings.png" alt="settings view" width="360">

**Statistics** has the quick buttons (add a phone, shut the phone out, service) and what the agent has spent, with a calendar of tokens per day.
**Settings** has the chat agent and model, what the phone may do, and the list of computers.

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

## Install

You need Tailscale on both the computer and the phone. If it is missing or off, both apps say so and help to set it up.

**1. Computer** (Arch, EndeavourOS and relatives)

```sh
git clone https://github.com/peqpeq/longarm.git
cd longarm/packaging/arch
makepkg -si
```

Open **longarm** from the application menu. The service starts by itself on the first launch.

**2. Phone**

Install the app (`longarm.apk`, or build it with `sh app/build.sh` before making the package, which then
includes it and can install it over USB). In the desktop app press **«Добавить телефон»**, and enter the
address and the code on the phone, or press the scan button there and point it at the QR code. That is all: no files to edit, and the app holds no secrets until connected.

For notifications and calls, press the gear in the phone app, switch them on and allow longarm to read
notifications.

**More computers**

Install longarm on each one, then add it on the first computer: enter its Tailscale address and press the button
that asks it for the rest. Either copy the same `~/.config/phone-remote/token` to all of them or enter each token
in the list. Add the phone again so that it gets the new list.

**Other distributions**

`sh desktop/install.sh` from a clone does the same as the package, without installing dependencies.

## Install with an AI agent

Paste this into a coding agent (Claude Code or similar) on the computer you want to control:

```text
Install longarm from https://github.com/peqpeq/longarm on this computer.
Read the README first. Check the requirements (KDE Plasma 6 on Wayland, Tailscale) and tell me what is
missing before installing anything. Build the phone app if the Android SDK is here, then build and install
the package (or run desktop/install.sh on a non-Arch system), open the longarm desktop app and walk me
through adding my phone. Ask me before every command that needs sudo, and do not print or upload the token.
```

## The network

Computers and phones join one network with a one time code. On a computer press **Add a device**; on the phone scan the QR code, on another computer press **Join a network** and type the address and the code. Every device gets a key of its own and the computers keep only hashes of the keys, sharing the list among themselves. Remove a device from the list and it is shut out; a computer that was asleep learns of it when it wakes. A phone controls every computer of the network, and a computer can use another one from its sidebar (player, volume, lock, monitors, sleep, clipboard, files, a screenshot). Phones cannot be controlled from a computer.

## Assistant

What the direct commands do not understand goes to the assistant chosen in **Settings**: Claude Code, ChatGPT (Codex CLI, `codex login`), a local Ollama model, any command of your own, or nobody. Claude and ChatGPT start with no tools of their own; under the chosen one you can allow it to search the internet, read files, run commands that change nothing, or (a separate switch) run any command, each such request confirmed with a fingerprint on the phone.

**Free commands.** Controlling the computer needs no model and no tokens: playback and sound, windows, desktops and
programs, sites, monitors, power mode, scenes, the state of the computer and timers. Ask “help” in the chat for examples.
**Limit left.** The Statistics view and the phone's usage window show what remains of the Claude and ChatGPT subscriptions.
**Cheap chat** (off at first) lets a local Ollama model do plain commands; everything else goes to the chosen assistant.

## More from the phone

- **Share → longarm** with a link opens it on the computer's screen; videos play full screen.
- **Scenes** (Cinema, Game, Sleeping) switch monitors, night light, sound, volume, an app and the lock at once. Adjust them in Settings.
- **Send to phone** (the app's quick actions, or the file manager's menu) offers files in the phone's Share tab.
- **Find a file**: say “find file report” in the chat (no tokens), then “open 2” or “send 2 to the phone”; or search in the phone’s Exchange tab. Names are matched in your home folder, hidden folders excluded; listing and fetching from the phone need a fingerprint.
- **Shut down later**: a timer on the phone’s Remote tab, or “shut down in 40 minutes” in the chat.
- The desktop app stays in the tray when closed.
- **Find device**: the bell next to the phone in the computer’s device list makes it ring, also in silent mode (switch it on in the phone's settings).
- **Touchpad and keyboard**: the phone moves the pointer and types without showing the screen; opened with a fingerprint.

## Security

- The service listens on the Tailscale address only, and every request carries a secret token.
- A phone gets that token only with the 6-digit code shown on the computer: it lasts 5 minutes and 5 tries.
- Notifications go straight from the phone to your computers and are not stored.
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
| `desktop/` | desktop app and installer |
| `packaging/` | Arch package |
| `art/` | icon and banner, plus the scripts that turn them into app resources |

## License

[MIT](LICENSE). The apps use the [Space Grotesk](https://github.com/floriankarsten/space-grotesk) ([license](app/OFL-SpaceGrotesk.txt))
and [Onest](https://github.com/googlefonts/onest) ([license](app/OFL-Onest.txt)) typefaces.
QR codes are read with [ZXing](https://github.com/zxing/zxing) ([Apache 2.0](app/libs/LICENSE-zxing.txt)).
