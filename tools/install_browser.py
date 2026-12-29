#!/usr/bin/env python3
"""Provision Devon's real Chrome engine on the Sprite (free).

Downloads the Chrome-for-Testing headless shell (linux64, ~110MB) into
~/.devon_browser/chrome on the persistent disk, then verifies it runs.
Run once at deploy:  python3 tools/install_browser.py
The app also self-provisions in the background on first live use and
serves the labelled fetch fallback until Chrome lands.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app

if __name__ == "__main__":
    print(app.provision_browser())
    print(app.browser_status())
