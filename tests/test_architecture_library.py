"""Behavioral integrity checks for the portable annotated resource catalog."""
from __future__ import annotations

import unittest

from catalog_harness import CatalogContract, Library, load_catalog


class CatalogTests(CatalogContract, unittest.TestCase):
    LIBRARY = Library(load_catalog('system-architecture'), 'system',
                      {'tasks': ['compare', 'trace'], 'contexts': ['recovery'],
                       'qualities': ['consistency', 'availability'], 'languages': [],
                       'scale': ['single-process']})


class RepositoryCardTests(CatalogContract, unittest.TestCase):
    LIBRARY = Library(load_catalog('system-architecture'), 'repository',
                      {'tasks': ['review', 'verify'], 'contexts': ['cli'], 'qualities': [],
                       'languages': ['python', 'rust'], 'scale': ['single-package']})


if __name__ == '__main__':
    unittest.main()
