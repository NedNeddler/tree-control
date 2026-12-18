# Tree Control

A single-page Web Bluetooth remote for iDeal LED Christmas trees (Bluetooth names starting `IDL-`, `ULK-` or `ISP-`).

Current features: connect, on/off, color picker with presets, brightness, speed, and a log of what the page sends.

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

## Status

Untested on hardware so far. Not yet built: effects, timers, picture mode, sound sync, Alexa bridge.

## Credits

The protocol comes from the open-source reverse-engineering work in [8none1/idealLED](https://github.com/8none1/idealLED), which documents the app's commands and the shared key. This project is unaffiliated with iDeal LED.
