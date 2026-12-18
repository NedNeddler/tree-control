# Tree Control

A single-page Web Bluetooth remote for iDeal LED Christmas trees (Bluetooth names starting `IDL-`, `ULK-` or `ISP-`).

Two parts:

- **`index.html`**, a web remote for your phone: on/off, colors, brightness, speed, animated presets (Ice sparkle, Warm sparkle, Color fade, Pink fire) and a log.
- **`bridge/`**, a small Python program for an always-on computer near the tree: a daily on/off schedule and Alexa voice control.

## Use it

1. Open `index.html` in a browser with Web Bluetooth: **Bluefy** on iPhone, Chrome on Android or desktop. Safari on iPhone does not support it.
2. Force-quit the official iDeal LED app first. The tree accepts one Bluetooth connection at a time.
3. Tap **Connect to tree** and pick your `IDL-xxxxxx` device.

Web Bluetooth needs a secure page (HTTPS), so serve the file from GitHub Pages or any HTTPS host, not from a plain `file://` path.

## How it works

The tree speaks the "TYPE1" command set: each command is a 16-byte block, zero padded and encrypted with AES-128-ECB, written to characteristic `d44bc439-abfd-45a2-b575-925416129600` on service `0000fff0-0000-1000-8000-00805f9b34fb`.

| Command | Bytes before encryption |
| --- | --- |
| On | `06 "LEDON"` |
| Off | `06 "LEDOFF"` |
| Color | `07 "COLO" G R B` |
| Brightness | `06 "LIGHT" 1-100` |
| Speed | `06 "SPEED" 0-100` |

The AES implementation is included in the page, so it has no dependencies. It was checked against Node's built-in AES and against encrypted bytes captured from a real tree.

## Bridge: schedule and Alexa

Needs a computer that stays on, has Bluetooth, sits within Bluetooth range of the tree, and is on the same Wi-Fi as your Echo. Python 3.11 or newer.

```
cd bridge
pip install -r requirements.txt
python tree_bridge.py
```

On Debian or Ubuntu, `bash install.sh` inside `bridge/` installs everything and runs the bridge as a service that starts at boot and restarts if it crashes. `bash mode.sh server` turns the machine into a quiet always-on box (no sleep, screen off after 2 minutes, power saving, bridge running); `bash mode.sh desktop` puts it back to normal and stops the bridge; `bash mode.sh status` shows which mode it's in.

Edit `bridge/config.toml` for the on/off times, the preset to start with, and the Alexa device names. Then say **"Alexa, discover devices"**. Each entry shows up as a smart plug: "Alexa, turn on Christmas tree", "Alexa, turn on ice sparkle". Turning any of them off turns the tree off.

The tree accepts one Bluetooth connection at a time. The bridge connects only when it has something to send and lets go after 20 seconds, so the web page still works in between.

Alexa support uses [Fauxmo](https://github.com/n8henrie/fauxmo), which emulates Belkin WeMo plugs on your local network. No Amazon skill or account linking is needed. On/off only: Alexa can't set brightness or colors through it.

## Status

Connect, on/off, color and brightness confirmed by the owner on an `IDL-` tree. Presets, picture upload and the bridge are not yet tested on hardware. The app's animation styles have no names, so each preset's style is a guess: use "Try next style" on the page to find the right one, then copy that mode number into `PRESETS` in `bridge/tree_core.py`.

## Credits

The protocol comes from the open-source reverse-engineering work in [8none1/idealLED](https://github.com/8none1/idealLED), which documents the app's commands and the shared key. This project is unaffiliated with iDeal LED.
