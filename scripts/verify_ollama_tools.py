"""Host compatibility entrypoint for the module-owned Ollama tool probe."""
from app.modules.autonomous_engineering.scripts.windows.verify_ollama_tools import main

if __name__ == "__main__":
    raise SystemExit(main())
