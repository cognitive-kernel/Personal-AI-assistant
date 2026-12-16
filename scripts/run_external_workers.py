"""Compatibility entrypoint for the independently installed Task Runtime worker."""
from task_runtime.scripts.external_worker import main


if __name__ == "__main__":
    main()
