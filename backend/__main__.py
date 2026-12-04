"""Run the Velocity Flask application (`python -m backend`)."""

from __future__ import annotations

from backend.app import create_app


def main() -> None:
    app = create_app()
    settings = app.config["VELOCITY_SETTINGS"]
    app.run(
        host=settings.host,
        port=settings.port,
        debug=(settings.app_env == "development"),
        use_reloader=False,
    )


if __name__ == "__main__":
    main()
