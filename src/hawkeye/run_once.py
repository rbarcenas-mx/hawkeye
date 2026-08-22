"""Entry point for `python -m hawkeye.run_once` (or `wsl.exe python -m hawkeye.run_once`)."""
from hawkeye.adapters.scheduler.run_once import main

if __name__ == "__main__":
    main()
