"""Run the standalone Sandbox HTTP service."""
from .api.app import main

if __name__ == "__main__":
    raise SystemExit(main())
