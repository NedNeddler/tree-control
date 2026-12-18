"""Fauxmo plugin: each Alexa device runs one tree action."""
import logging

from fauxmo.plugins import FauxmoPlugin

import tree_core

log = logging.getLogger("tree")
TREE = None  # set by tree_bridge.py before Fauxmo starts


class TreePlugin(FauxmoPlugin):
    def __init__(self, *, name: str, port: int, action: str = "power", **_):
        self.action = action
        super().__init__(name=name, port=port)

    def on(self) -> bool:
        try:
            if self.action == "power":
                TREE.on()
            else:
                TREE.preset(self.action)
            return True
        except Exception as e:
            log.error("Alexa '%s' on failed: %s", self.name, e)
            return False

    def off(self) -> bool:
        try:
            TREE.off()
            return True
        except Exception as e:
            log.error("Alexa '%s' off failed: %s", self.name, e)
            return False

    def get_state(self) -> str:
        if TREE.is_on is None:
            return "unknown"
        return "on" if TREE.is_on else "off"
