"""Punto di ingresso (anche per PyInstaller)."""
import sys

if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"]:        # senza finestre: Qt non si carica
        from pqedit.cli import main
        sys.exit(main(sys.argv[2:]))
    from pqedit.ui import main
    sys.exit(main())
