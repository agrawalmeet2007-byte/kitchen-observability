"""Run this file directly in VS Code, even with another working directory."""
import os
import sys
from pathlib import Path

from kitchen.server import main

if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    os.environ["KITCHEN_HOST"] = "127.0.0.1"
    os.environ["KITCHEN_DB"] = "demo.sqlite3"
    sys.argv = [sys.argv[0], "--demo", "--open"]
    main()
