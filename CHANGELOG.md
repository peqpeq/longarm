# Changelog

## Unreleased

- Fixed the touchpad without the screen, broken since 24.0

## 24.1

- Settings offer “Claude + local” and the like as choices of their own, instead of the cheap chat switch
- The local model answers in a fixed shape and gets examples: far fewer wrong or broken commands
- A malformed answer of any agent no longer fails the request
- `scripts/eval_model.py` measures how well a local model understands commands
- Icons in Windows for programs whose launcher is named differently from the window (IntelliJ IDEA, Steam games)

## 24.0

First published release.

### Features
- Live screen with sound, mouse and keyboard control, touchpad without the screen
- Player, volume, audio output, windows, power, Wake-on-LAN, shut down later
- Clipboard and files both ways, file search on the computer
- Chat with a choice of agent, several chats, token statistics and remaining limits
- Free commands that need no model
- Several phones and computers in one network, each with a key of its own
- Finding the phone by ringing it, notifications and calls on the computer
- Fingerprint for screen control, file search and dangerous commands
- English, Russian and Estonian

### Changes to the layout since development versions
- The service and the desktop app are one Python package in `src/longarm`, started by `bin/longarm-server` and `bin/longarm`
- The installer of a clone moved to `scripts/install.sh`: run it again after updating
- Discord is set up with `longarm-server discord-setup`
