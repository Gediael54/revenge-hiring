"""The robot: what GitHub Actions runs every day (.github/workflows/robo.yml), on top of the modules.

- ``python -m app.robot``: the day's search for every active profile (``daily_run``).
- ``python -m app.robot.drafts``: the day's LinkedIn post drafts.

It composes the modules, as ``app.main`` does for the API, so it may use their internals. No module
imports it, and neither does the API: it needs the ``collection`` extra. ``store`` is
its access to the database, with the service_role key."""
