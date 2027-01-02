"""PyInstaller entry point for the Idea Auto Collector tray application."""

import sys

from idea_collector.tray import main

if __name__ == "__main__":
    # The packaged tray build opens the same native dashboard window immediately.
    # Closing that window hides it, while the tray icon remains available to restore it.
    args = sys.argv[1:]
    raise SystemExit(main(args if "--open" in args else ["--open", *args]))
