"""Standalone command-line interface for inmet-fetcher."""

from __future__ import annotations

from quantilica.core.standalone import load_host_app, standalone_main

app, _PLUGIN_ERROR = load_host_app(f"{__package__}.plugin")


def main(argv: list[str] | None = None) -> None:
    """Run the standalone CLI for inmet-fetcher.

    Args:
        argv: Optional list of command-line arguments to parse. Defaults to sys.argv.

    Raises:
        SystemExit: Always — 0 on success (via Typer), 1 when the host
            (typer/rich/quantilica-cli) is not installed.
    """
    standalone_main(app, _PLUGIN_ERROR, install_name="inmet", argv=argv)


if __name__ == "__main__":
    main()
