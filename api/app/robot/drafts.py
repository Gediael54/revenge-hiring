"""The day's LinkedIn post drafts (app.modules.content.drafting):  python -m app.robot.drafts"""

import logging
import sys

from app.modules.content.drafting import job
from app.modules.enrichment.engines import use_catalog
from app.robot import store as database

log = logging.getLogger("robot.drafts")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    store = database.RobotStore()
    use_catalog(store)  # the topics and tips match technologies with the catalog's vocabulary
    log.info("posts: %d drafts created", job.run(store))
    return 0


if __name__ == "__main__":
    sys.exit(main())
