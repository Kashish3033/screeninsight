import click

from screeninsight import config
from screeninsight.capture import pause as pause_module
from screeninsight.storage import db


@click.group()
def cli():
    """ScreenInsight — personal screen-activity recorder and workflow analyzer."""


@cli.command()
def init():
    """Initialize the local database and data directories."""
    db.init_db()
    click.echo(f"Initialized at {config.DATA_DIR}")


@cli.command()
def sampler():
    """Run the screenshot + metadata sampler loop (foreground)."""
    from screeninsight.capture.sampler import run_forever
    run_forever()


@cli.command()
def recorder():
    """Run the continuous video recorder loop (foreground)."""
    from screeninsight.capture.recorder import run_forever
    run_forever()


@cli.command()
def pause():
    """Pause capture (both sampler and recorder skip until resumed)."""
    pause_module.pause()
    click.echo("Paused.")


@cli.command()
def resume():
    """Resume capture."""
    pause_module.resume()
    click.echo("Resumed.")


@cli.command()
def status():
    """Show whether capture is currently paused."""
    state = "paused" if pause_module.is_paused() else "active"
    click.echo(f"Capture is {state}. Data dir: {config.DATA_DIR}")


@cli.command()
@click.option("--batch-size", default=50, help="Max screenshots to classify in this run.")
def classify(batch_size):
    """Classify unanalyzed screenshots via Claude (run periodically, e.g. hourly)."""
    from screeninsight.analysis.classify import run as classify_run
    classify_run(batch_size=batch_size)


@cli.command()
@click.option("--days", default=None, type=int, help="Override retention window in days.")
def retain(days):
    """Delete raw video/screenshots past the retention window."""
    from screeninsight.storage.retention import run as retention_run
    retention_run(retention_days=days)


@cli.command()
@click.option("--period", type=click.Choice(["daily", "weekly"]), default="daily")
def report(period):
    """Generate a Markdown workflow report for the given period."""
    from screeninsight.report.generate import run as report_run
    report_run(period=period)


if __name__ == "__main__":
    cli()
