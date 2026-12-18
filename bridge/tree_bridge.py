"""Tree bridge: daily on/off schedule plus Alexa voice control.

Run on a computer that stays on, has Bluetooth, and is within range of the
tree, on the same Wi-Fi network as your Echo:

    python tree_bridge.py            (uses config.toml next to this file)
"""
import datetime as dt
import json
import logging
import pathlib
import sys
import threading
import time
import tomllib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import alexa_plugin  # noqa: E402
import tree_core  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
log = logging.getLogger("tree")


def parse_hhmm(s: str) -> dt.time:
    h, m = s.split(":")
    return dt.time(int(h), int(m))


def in_window(now: dt.time, start: dt.time, end: dt.time) -> bool:
    if start <= end:
        return start <= now < end
    return now >= start or now < end          # crosses midnight, e.g. 18:00-01:00


def scheduler(tree, cfg):
    start, end = parse_hhmm(cfg["on"]), parse_hhmm(cfg["off"])
    preset = cfg.get("preset", "")
    want = None
    while True:
        should = in_window(dt.datetime.now().time(), start, end)
        if should != want:
            try:
                if should:
                    log.info("schedule: turning on" + (f" ({preset})" if preset else ""))
                    tree.preset(preset) if preset else tree.on()
                else:
                    log.info("schedule: turning off")
                    tree.off()
                want = should
            except Exception as e:                 # retry next minute
                log.error("schedule action failed: %s", e)
        time.sleep(60)


def main():
    cfg = tomllib.loads((HERE / "config.toml").read_text())
    tree = tree_core.Tree(cfg["tree"]["name"])
    alexa_plugin.TREE = tree

    if cfg.get("schedule", {}).get("enabled"):
        threading.Thread(target=scheduler, args=(tree, cfg["schedule"]), daemon=True).start()
        log.info("schedule on: %s to %s", cfg["schedule"]["on"], cfg["schedule"]["off"])

    devices = cfg.get("alexa", {}).get("devices", [])
    if not devices:
        log.info("no Alexa devices configured; schedule only")
        while True:
            time.sleep(3600)

    fauxmo_cfg = {
        "FAUXMO": {"ip_address": "auto"},
        "PLUGINS": {"TreePlugin": {
            "path": str(HERE / "alexa_plugin.py"),
            "DEVICES": [{"name": d["name"], "port": 49915 + i, "action": d["action"]}
                        for i, d in enumerate(devices)],
        }},
    }
    path = HERE / ".fauxmo.json"
    path.write_text(json.dumps(fauxmo_cfg, indent=2))
    log.info("Alexa devices: %s. Say 'Alexa, discover devices'.", ", ".join(d["name"] for d in devices))

    from fauxmo.fauxmo import main as fauxmo_main
    fauxmo_main(config_path_str=str(path))


if __name__ == "__main__":
    main()
