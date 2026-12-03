"""Every resource library runs the same catalog body and is listed in the maintenance guide."""
from __future__ import annotations

import ast
import importlib.util
from pathlib import Path
import re
import unittest


REPO = Path(__file__).resolve().parents[1]
CATALOGS = sorted(REPO.glob('skills/*/scripts/catalog.py'))
DECLARATION = ('DESCRIPTION', 'KINDS', 'KIND_SECTIONS', 'FACETS', 'SUMMARY_FACETS',
               'INDEX_TITLE', 'INDEX_CAVEAT', 'INDEX_LIMITS')


def split(path):
    source = path.read_text(encoding='utf-8')
    statements = ast.parse(source).body
    names = [s.targets[0].id if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name) else None
             for s in statements]
    start = names.index(DECLARATION[0]) if DECLARATION[0] in names else len(names)
    block = statements[start:start + len(DECLARATION)]
    if tuple(names[start:start + len(DECLARATION)]) != DECLARATION:
        raise AssertionError(f'{path}: declaration block must assign {", ".join(DECLARATION)} in order')
    for statement in block:
        try:
            ast.literal_eval(statement.value)
        except ValueError as exc:
            raise AssertionError(f'{path}:{statement.lineno}: declarations must be plain literals') from exc
    neighbours = statements[start - 1:start + len(DECLARATION) + 1]
    if any(after.lineno <= before.end_lineno for before, after in zip(neighbours, neighbours[1:])):
        raise AssertionError(f'{path}: each declaration must be a statement on its own lines')
    lines = source.splitlines(keepends=True)
    return ''.join(lines[:block[0].lineno - 1]), ''.join(lines[block[-1].end_lineno:])


def load(path):
    spec = importlib.util.spec_from_file_location(f'catalog_{path.parents[1].name}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CatalogCopyTests(unittest.TestCase):
    def test_every_library_ships_a_catalog(self):
        self.assertEqual(sorted(p.parent for p in REPO.glob('skills/*/library')),
                         [p.parents[1] for p in CATALOGS])

    def test_maintenance_guide_lists_exactly_the_libraries(self):
        guide = (REPO / 'docs/library-maintenance.md').read_text(encoding='utf-8')
        rows = {match.group(1): line for line in guide.splitlines()
                if (match := re.search(r'\]\(\.\./skills/([^/]+)/library/entries/\)', line))}
        self.assertEqual(sorted(p.parent.name for p in REPO.glob('skills/*/library')), sorted(rows))
        for row in rows.values():
            with self.subTest(row=row):
                tests = re.findall(r'`(test_[a-z_]+\.py)`', row)
                self.assertEqual(1, len(tests))
                self.assertTrue((REPO / 'tests' / tests[0]).is_file())

    def test_copies_are_byte_identical_outside_the_declaration_block(self):
        reference, *others = CATALOGS
        expected = split(reference)
        for path in others:
            with self.subTest(catalog=path.relative_to(REPO).as_posix()):
                self.assertEqual(expected, split(path))

    def test_declarations_refer_only_to_declared_kinds_and_facets(self):
        for path in CATALOGS:
            with self.subTest(catalog=path.relative_to(REPO).as_posix()):
                catalog = load(path)
                self.assertLessEqual(set(catalog.KIND_SECTIONS), set(catalog.KINDS))
                self.assertLessEqual(set(catalog.SUMMARY_FACETS), set(catalog.FACETS))
                flags = [flag for flag, _ in catalog.FACETS.values()]
                self.assertEqual(len(flags), len(set(flags)))
                labels = [label for _, labels in catalog.FACETS.values() for label in labels]
                self.assertEqual(len(labels), len(set(labels)), 'each label belongs to exactly one facet')
                for field, (_, labels) in catalog.FACETS.items():
                    self.assertEqual(sorted(set(labels)), list(labels), field)
                    self.assertTrue(all(catalog.ID_RE.fullmatch(label) for label in labels), field)


if __name__ == '__main__':
    unittest.main()
