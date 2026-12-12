"""Compatibility import and CLI entrypoint for Ollama context selection."""
if __package__:
    from importlib import import_module as _import_module
    import sys as _sys

    _target = _import_module(f"{__package__}.domain.ollama_context")
    _sys.modules[__name__] = _target
elif __name__ == "__main__":
    from domain.ollama_context import _main

    raise SystemExit(_main())
