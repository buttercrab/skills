"""Behavioral integrity checks for the portable annotated resource catalog."""
from __future__ import annotations

import unittest

from catalog_harness import CatalogContract, Library, load_catalog


class CatalogTests(CatalogContract, unittest.TestCase):
    LIBRARY = Library(load_catalog('design-with-intent'), 'example',
                      {'tasks': ['compare', 'recover'], 'contexts': ['operations'], 'platforms': ['web'], 'character': []})


if __name__ == '__main__':
    unittest.main()
