"""Behavioral integrity checks for the portable annotated resource catalog."""
from __future__ import annotations

import unittest

from catalog_harness import CatalogContract, Library, load_catalog


class CatalogTests(CatalogContract, unittest.TestCase):
    LIBRARY = Library(load_catalog('repository-quality'), 'repository',
                      {'tasks': ['compare', 'recover'], 'contexts': ['operations'],
                       'languages': ['python', 'rust'], 'scale': ['single-package']})


if __name__ == '__main__':
    unittest.main()
