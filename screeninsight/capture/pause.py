"""Shared pause/resume + sensitive-app exclusion check for both capture loops."""

from screeninsight import config


def pause():
    config.PAUSE_FLAG_PATH.touch()


def resume():
    config.PAUSE_FLAG_PATH.unlink(missing_ok=True)


def is_paused() -> bool:
    return config.PAUSE_FLAG_PATH.exists()


def is_excluded(app_name: str | None) -> bool:
    if not app_name:
        return False
    return app_name in config.EXCLUDED_APPS


def should_capture(app_name: str | None) -> bool:
    return not is_paused() and not is_excluded(app_name)
