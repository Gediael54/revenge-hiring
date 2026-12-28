"""The day's LinkedIn post drafts (app.modules.content.drafting):  python -m vagas.content"""
import logging
import sys

from app.modules.content.drafting import job
from app.modules.enrichment.engines import use_catalog

from .. import banco as database

log = logging.getLogger("vagas.content")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    store = database.Banco()
    use_catalog(store)  # the topics and tips match technologies with the catalog's vocabulary
    log.info("posts: %d drafts created", job.run(store))
    return 0


if __name__ == "__main__":
    sys.exit(main())
