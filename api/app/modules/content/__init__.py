"""LinkedIn posts: the drafts the robot writes, and what the person does with them (docs/posts.md).

- rules: LinkedIn best practices (table ``post_rules``) checked on a text, by the robot and on each edit.
- review: the text's limits, the status changes and the numbers typed in after publishing.
- routes: the "Publicações do LinkedIn" screens; drawing: the rows behind the images the site draws."""

from . import rules
from .routes import router
from .rules import PostRule, RuleResult

__all__ = ["PostRule", "RuleResult", "router", "rules"]
