"""Behavioral integrity checks for the portable annotated resource catalog."""
from __future__ import annotations

import json
import unittest

from catalog_harness import CatalogContract, Library, load_catalog
from exit_codes import PASSED


class CatalogTests(CatalogContract, unittest.TestCase):
    LIBRARY = Library(load_catalog('writing-with-intent'), 'example',
                      {'tasks': ['revise', 'verify'], 'genres': ['article', 'explanation'],
                       'languages': ['english'], 'contexts': ['general-readers']})

    def test_korean_card_is_found_by_its_language_and_a_korean_query(self):
        m = self.metadata(title='근거와 핵심 주장')
        m['facets']['languages'] = ['korean']
        self.card(m, body=self.body() + '\n핵심 주장을 근거와 연결합니다.\n')
        self.card(self.metadata(self.LIBRARY.second, title='근거와 핵심 주장'))
        result = self.run_catalog('find', '핵심 주장', '--language', 'korean', '--json')
        self.assertEqual(PASSED, result.returncode, result.stderr)
        records = json.loads(result.stdout)
        self.assertEqual([self.LIBRARY.first], [r['id'] for r in records])
        self.assertIn('annotation', records[0]['matches']['핵심'])


if __name__ == '__main__':
    unittest.main()
