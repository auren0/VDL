try:
    from .cli import main
except ImportError:
    from vdl.cli import main

if __name__ == "__main__":
    raise SystemExit(main())

