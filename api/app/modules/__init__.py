"""Business modules.

Boundary rule: a module exposes its public interface in its package ``__init__`` and nothing else. Another
module may import ``app.modules.<name>`` but never ``app.modules.<name>.<internal>``, and never touches the
other module's tables. ``tests/test_module_boundaries.py`` enforces the import part.
"""
