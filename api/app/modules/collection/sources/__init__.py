"""The job sources: each one reads a site or an API and gives ``JobAd`` objects. Only the robot uses them:
they need the ``collection`` extra of pyproject.toml, and the API does not import this package."""
