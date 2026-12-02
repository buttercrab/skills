"""Behavioral integrity checks for the portable annotated resource catalog."""
from __future__ import annotations

import unittest

from catalog_harness import CatalogContract, Library, load_catalog


class CatalogTests(CatalogContract, unittest.TestCase):
    LIBRARY = Library(load_catalog('system-architecture'), 'system',
                      {'tasks': ['compare', 'recover'], 'contexts': ['operations'],
                       'qualities': ['consistency', 'availability'], 'scale': ['single-process']})


if __name__ == '__main__':
    unittest.main()
