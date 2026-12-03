"""One behavioral harness for the portable annotated resource catalogs.

Each library's test module declares its fixture as a Library and mixes CatalogContract into its TestCase.
The harness builds every card from the catalog's own declaration plus the library's kind and facet labels.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from types import ModuleType
from unittest import mock

from exit_codes import CODES, FAILED, INCOMPLETE, PASSED


REPO = Path(__file__).resolve().parents[1]
ANNOTATION = 'Compare repeated operations and preserve a usable correction route.'
BACKTICKED_LIST = re.compile(r'`[^`\n]+`(?:(?:,\s*(?:(?:or|and)\s+)?|\s+(?:or|and)\s+)`[^`\n]+`)*')


def backticked_lists(text):
    return [tuple(re.findall(r'`([^`]+)`', match)) for match in BACKTICKED_LIST.findall(text)]


def load_catalog(skill):
    script = REPO / 'skills' / skill / 'scripts/catalog.py'
    spec = importlib.util.spec_from_file_location(skill.replace('-', '_') + '_catalog', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclass(frozen=True)
class Library:
    catalog: ModuleType
    kind: str
    facets: dict[str, list[str]]

    @property
    def script(self):
        return Path(self.catalog.__file__)

    @property
    def first(self):
        return f'{self.kind}-one'

    @property
    def second(self):
        return f'{self.kind}-two'


class CatalogContract:
    LIBRARY: Library

    def setUp(self):
        self.catalog = self.LIBRARY.catalog
        self.temporary = tempfile.TemporaryDirectory(prefix=self.LIBRARY.script.parents[1].name + '-catalog-tests-')
        self.root = Path(self.temporary.name) / 'package'
        (self.root / 'library/entries').mkdir(parents=True)
        (self.root / 'scripts').mkdir()
        shutil.copyfile(self.LIBRARY.script, self.root / 'scripts/catalog.py')

    def tearDown(self):
        self.temporary.cleanup()

    def metadata(self, identity=None, **updates):
        identity = identity or self.LIBRARY.first
        record = {
            'id': identity, 'kind': self.LIBRARY.kind, 'title': identity.replace('-', ' ').title(),
            'summary': 'Compare information together and recover from an empty result.',
            'status': 'curated', 'availability': 'public',
            'facets': copy.deepcopy(self.LIBRARY.facets),
            'sources': [{'url': 'https://example.org/source', 'title': 'Test source',
                         'locator': 'Correction section', 'revision': 'fixture-v1', 'pinned': True}],
            'evidence': {'mode': ['source-inspected'], 'inspected_at': '2026-11-07',
                         'freshness': 'historical', 'scope': 'Synthetic integrity-test source, not a real recommendation.'},
            'reuse': 'Original synthetic test annotation.', 'related': [],
        }
        record.update(updates)
        return record

    def body(self, kind=None, *, without=(), empty=()):
        sections = self.catalog.SECTIONS + self.catalog.KIND_SECTIONS.get(kind or self.LIBRARY.kind, ())
        return '# Synthetic resource\n' + ''.join(
            f'\n## {section}\n' + ('' if section in empty else ANNOTATION + '\n')
            for section in sections if section not in without)

    def card(self, meta=None, body=None, *, filename=None):
        meta = self.metadata() if meta is None else meta
        path = self.root / 'library/entries' / (filename or (meta['id'] + '.md'))
        path.write_text('---\n' + json.dumps(meta, indent=2) + '\n---\n' + (self.body(meta['kind']) if body is None else body))
        return path

    def query(self, text='', **filters):
        flags = [argument for flag, values in filters.items() for value in values for argument in ('--' + flag, value)]
        return self.catalog.Query.from_args(self.catalog.parser().parse_args(['find', text, *flags]))

    def run_catalog(self, *arguments, script=None, **options):
        return subprocess.run([sys.executable, '-B', str(script or self.root / 'scripts/catalog.py'), *arguments],
                              capture_output=True, text=True, **options)

    def other_label(self, field):
        return next(label for label in self.catalog.FACETS[field][1] if label not in self.LIBRARY.facets[field])

    def test_committed_views_match_the_cards(self):
        self.catalog.verify(self.LIBRARY.script.parents[1])

    def find_options(self):
        return set(re.findall(r'--[a-z-]+', self.run_catalog('find', '--help').stdout)) - {'--help', '--json'}

    def test_index_names_every_find_filter(self):
        self.card()
        self.catalog.build(self.root)
        sentence = next(line for line in (self.root / 'library/index.md').read_text().splitlines() if 'Local search' in line)
        self.assertEqual(self.find_options(), set(re.findall(r'--[a-z-]+', sentence)))

    def test_format_lists_the_declared_closed_values(self):
        catalog = self.catalog
        lists = backticked_lists((self.LIBRARY.script.parents[1] / 'library/FORMAT.md').read_text())
        declared = {**catalog.CLOSED_FIELDS, 'facets': tuple(catalog.FACETS),
                    'evidence.mode': catalog.MODES, 'evidence.freshness': catalog.FRESHNESS}
        for field, values in declared.items():
            with self.subTest(field=field):
                self.assertIn(tuple(values), lists)

    def test_format_names_the_kinds_that_require_each_section(self):
        catalog = self.catalog
        text = (self.LIBRARY.script.parents[1] / 'library/FORMAT.md').read_text()
        sentences = re.split(r'(?<=\.)\s+|\n', text)
        for section in catalog.SECTIONS:
            self.assertIn(f'`## {section}`', text)
        for section in {s for sections in catalog.KIND_SECTIONS.values() for s in sections}:
            with self.subTest(section=section):
                sentence = next(s for s in sentences if f'`## {section}`' in s)
                named = {kind for kind in catalog.KINDS if re.search(rf'\b{kind}', sentence, re.IGNORECASE)}
                self.assertEqual({kind for kind, sections in catalog.KIND_SECTIONS.items() if section in sections}, named)

    def test_vocabulary_flag_lists_match_find_help(self):
        catalog = self.catalog
        lists = [flags for flags in backticked_lists((self.LIBRARY.script.parents[1] / 'library/VOCABULARY.md').read_text())
                 if len(flags) > 1 and all(flag.startswith('--') for flag in flags)]
        declared = {tuple('--' + flag for flag, _ in catalog.FACETS.values()), tuple('--' + field for field in catalog.CLOSED_FIELDS)}
        for flags in lists:
            with self.subTest(flags=flags):
                self.assertIn(flags, declared)
        if lists:
            self.assertEqual(self.find_options(), {flag for flags in lists for flag in flags})

    def test_documents_name_only_declared_labels(self):
        catalog = self.catalog
        names = ({label for _, labels in catalog.FACETS.values() for label in labels} | set(catalog.FACETS)
                 | set(catalog.CLOSED_FIELDS) | {value for values in catalog.CLOSED_FIELDS.values() for value in values})
        library = self.LIBRARY.script.parents[1] / 'library'
        vocabulary = re.sub(r'```.*?```', '', (library / 'VOCABULARY.md').read_text(), flags=re.DOTALL)
        named = {token for token in re.findall(r'`([^`]+)`', vocabulary) if catalog.ID_RE.fullmatch(token)}
        self.assertEqual(set(), named - names)
        self.assertIn('`FACETS`', (library / 'VOCABULARY.md').read_text())
        layout = (library / 'FORMAT.md').read_text()
        self.assertNotIn('`FACETS`', layout)
        self.assertIn('(VOCABULARY.md)', layout)

    def test_facet_labels_outside_the_declaration_are_rejected(self):
        catalog = self.catalog
        for field in catalog.FACETS:
            with self.subTest(field=field):
                m = self.metadata()
                m['facets'][field] = [*self.LIBRARY.facets[field], 'undeclared-label']
                self.card(m)
                with self.assertRaisesRegex(catalog.CatalogError, rf'facets\.{field} .*undeclared-label'):
                    catalog.load_cards(self.root).checked()
                self.card()
                with self.assertRaisesRegex(catalog.CatalogError, 'undeclared-label'):
                    catalog.Query.parse('', {}, {field: ['undeclared-label']})

    def test_find_help_lists_the_closed_values(self):
        usage = self.run_catalog('find', '--help').stdout
        for field, values in self.catalog.CLOSED_FIELDS.items():
            with self.subTest(field=field):
                self.assertIn(f'--{field} {{{",".join(values)}}}', usage)

    def test_undeclared_filter_values_fail_alike_and_name_their_flag(self):
        self.card()
        for flag in self.find_options():
            with self.subTest(flag=flag):
                result = self.run_catalog('list', flag, 'undeclared-value')
                self.assertEqual(FAILED, result.returncode)
                self.assertIn(f'{flag} values are not declared: undeclared-value', result.stderr)

    def test_deterministic_views_and_detected_annotation_or_metadata_drift(self):
        catalog = self.catalog
        path = self.card()
        catalog.build(self.root)
        original = (self.root / 'library/index.json').read_bytes()
        catalog.build(self.root)
        self.assertEqual(original, (self.root / 'library/index.json').read_bytes())
        catalog.verify(self.root)
        self.card(self.metadata(summary='A changed selection meaning must reach the index.'))
        with self.assertRaisesRegex(catalog.CatalogError, 'stale'):
            catalog.verify(self.root)
        catalog.build(self.root)
        self.assertNotEqual(original, (self.root / 'library/index.json').read_bytes())
        path.write_text(path.read_text().replace('preserve a usable correction route', 'retain the original user input'))
        with self.assertRaisesRegex(catalog.CatalogError, 'stale'):
            catalog.verify(self.root)
        catalog.build(self.root)
        catalog.verify(self.root)
        self.assertIn('retain the original user input', catalog.load_cards(self.root).checked()[0].body)

    def test_declared_sections_are_required_for_their_kind_only(self):
        catalog = self.catalog
        for kind in catalog.KINDS:
            for section in catalog.SECTIONS + catalog.KIND_SECTIONS.get(kind, ()):
                with self.subTest(kind=kind, section=section):
                    self.card(self.metadata(kind=kind), body=self.body(kind, without={section}))
                    with self.assertRaisesRegex(catalog.CatalogError, f'body requires ## {re.escape(section)}'):
                        catalog.load_cards(self.root).checked()
                    self.card(self.metadata(kind=kind), body=self.body(kind, empty={section}))
                    with self.assertRaisesRegex(catalog.CatalogError, f'## {re.escape(section)} requires annotation'):
                        catalog.load_cards(self.root).checked()
            with self.subTest(kind=kind):
                self.card(self.metadata(kind=kind), body=self.body(kind))
                self.assertEqual(kind, catalog.load_cards(self.root).checked()[0].meta['kind'])

    def test_source_inspection_does_not_claim_or_require_flow_receipts(self):
        self.card()
        card = self.catalog.load_cards(self.root).checked()[0]
        self.assertEqual(['source-inspected'], card.meta['evidence']['mode'])
        self.assertNotIn('flow_evidence', card.meta)
        self.assertNotIn('interaction_evidence', card.meta)

    def test_discovery_only_cannot_be_promoted_but_historical_evidence_can(self):
        catalog = self.catalog
        m = self.metadata()
        m['evidence']['mode'] = ['discovery-only']
        m['evidence']['inspected_at'] = None
        self.card(m)
        with self.assertRaisesRegex(catalog.CatalogError, 'curated'):
            catalog.load_cards(self.root).checked()
        m['status'] = 'candidate'
        self.card(m)
        self.assertEqual('candidate', catalog.load_cards(self.root).checked()[0].meta['status'])
        self.card(self.metadata())
        self.assertEqual('historical', catalog.load_cards(self.root).checked()[0].meta['evidence']['freshness'])

    def test_partial_only_is_not_a_curated_inspection(self):
        m = self.metadata()
        m['evidence']['mode'] = ['partial']
        self.card(m)
        with self.assertRaisesRegex(self.catalog.CatalogError, 'substantive evidence'):
            self.catalog.load_cards(self.root).checked()

    def test_visual_and_interaction_claims_require_specific_receipts(self):
        catalog = self.catalog
        m = self.metadata()
        m['evidence']['mode'] = ['visual-inspected', 'interaction-tested']
        self.card(m)
        with self.assertRaisesRegex(catalog.CatalogError, 'visual_evidence'):
            catalog.load_cards(self.root).checked()
        m['visual_evidence'] = [{'url': 'https://example.org/screen', 'locator': 'Empty view',
                                 'observed': 'A separate recovery button.', 'method': 'Synthetic test receipt.'}]
        m['flow_evidence'] = [{'url': 'https://example.org/flow', 'locator': 'Correction',
                               'sequence': ['Invalid', 'Corrected', 'Complete'], 'method': 'Synthetic test receipt.'}]
        self.card(m)
        with self.assertRaisesRegex(catalog.CatalogError, 'interaction_evidence'):
            catalog.load_cards(self.root).checked()
        m['interaction_evidence'] = [{'url': 'https://example.org/flow', 'actions': ['Correct input'],
                                      'observed': 'Completion shown.', 'method': 'Synthetic test receipt.'}]
        self.card(m)
        self.assertEqual(1, len(catalog.load_cards(self.root).checked()))

    def test_related_ids_must_resolve_and_not_self_reference(self):
        catalog, first, second = self.catalog, self.LIBRARY.first, self.LIBRARY.second
        self.card(self.metadata(related=['zz-missing-resource']))
        with self.assertRaisesRegex(catalog.CatalogError, 'unknown related ID'):
            catalog.load_cards(self.root).checked()
        self.card(self.metadata(related=[first]))
        with self.assertRaisesRegex(catalog.CatalogError, 'itself'):
            catalog.load_cards(self.root).checked()
        self.card(self.metadata(related=[second]))
        self.card(self.metadata(second))
        self.assertEqual(2, len(catalog.load_cards(self.root).checked()))

    def test_a_relation_is_stored_once_on_the_card_whose_id_sorts_first(self):
        catalog, first, second = self.catalog, self.LIBRARY.first, self.LIBRARY.second
        self.card(self.metadata(first))
        self.card(self.metadata(second, related=[first]))
        with self.assertRaisesRegex(catalog.CatalogError, f'{second}.md:\n  - related .*{first}'):
            catalog.load_cards(self.root).checked()
        self.card(self.metadata(first, related=[second]))
        with self.assertRaisesRegex(catalog.CatalogError, f'{second}.md:\n  - related .*{first}'):
            catalog.load_cards(self.root).checked()
        self.card(self.metadata(second))
        self.assertEqual(2, len(catalog.load_cards(self.root).checked()))

    def test_views_list_every_relation_on_both_cards(self):
        catalog = self.catalog
        ids = [f'{self.LIBRARY.kind}-{n}' for n in ('a', 'b', 'c', 'd')]
        stored = {ids[0]: [ids[2], ids[1]], ids[1]: [ids[2]], ids[2]: [], ids[3]: []}
        for identity, related in stored.items():
            self.card(self.metadata(identity, related=related))
        catalog.build(self.root)
        records = {r['id']: r['related'] for r in json.loads((self.root / 'library/index.json').read_text())['resources']}
        edges = {frozenset((a, b)) for a, related in stored.items() for b in related}
        self.assertEqual({a: sorted(b for edge in edges if a in edge for b in edge - {a}) for a in ids}, records)
        listed = self.run_catalog('list', '--json')
        self.assertEqual(records, {r['id']: r['related'] for r in json.loads(listed.stdout)})
        rows = {identity: next(line for line in (self.root / 'library/index.md').read_text().splitlines()
                               if f'(entries/{identity}.md)' in line.split(' | ')[0])
                for identity in ids}
        for identity, related in records.items():
            with self.subTest(identity=identity):
                self.assertEqual([f'entries/{r}.md' for r in related], re.findall(r'\]\((entries/[^)]+)\)', rows[identity].split(' | ')[-1]))

    def test_loaded_cards_keep_stored_relations_apart_from_derived_ones(self):
        catalog = self.catalog
        first, second = self.LIBRARY.first, self.LIBRARY.second
        self.card(self.metadata(first, related=[second]))
        self.card(self.metadata(second))
        cards = {card.meta['id']: card for card in catalog.load_cards(self.root).checked()}
        self.assertEqual(([second], (), (second,)), (cards[first].meta['related'], cards[first].linked_from, cards[first].related))
        self.assertEqual(([], (first,), (first,)), (cards[second].meta['related'], cards[second].linked_from, cards[second].related))
        self.assertEqual([[second], [first]], [catalog.compact(cards[i])['related'] for i in (first, second)])

    def test_duplicate_json_keys_are_rejected_not_silently_overwritten(self):
        first = self.LIBRARY.first
        path = self.card()
        path.write_text(path.read_text().replace(f'"id": "{first}",', f'"id": "{first}", "id": "replacement",'))
        with self.assertRaisesRegex(self.catalog.CatalogError, 'duplicate JSON key'):
            self.catalog.load_cards(self.root).checked()

    def test_non_json_constants_and_file_urls_are_rejected(self):
        catalog = self.catalog
        path = self.card()
        path.write_text(path.read_text().replace('"related": []', '"related": [], "extra": NaN'))
        with self.assertRaisesRegex(catalog.CatalogError, 'non-JSON numeric constant'):
            catalog.load_cards(self.root).checked()
        self.card(body=self.body() + '\n[private](file:///private/tmp/private.md)\n')
        with self.assertRaisesRegex(catalog.CatalogError, 'unsupported Markdown link scheme'):
            catalog.load_cards(self.root).checked()

    def test_card_identity_and_filename_agree(self):
        self.card(filename='different-name.md')
        with self.assertRaisesRegex(self.catalog.CatalogError, 'filename'):
            self.catalog.load_cards(self.root).checked()

    def test_internal_links_and_symlinks_cannot_escape_portable_package(self):
        catalog = self.catalog
        outside = self.root.parent / 'private.md'
        outside.write_text('outside package')
        self.card(body=self.body() + '\n[private](../../../private.md)\n')
        with self.assertRaisesRegex(catalog.CatalogError, 'escapes package'):
            catalog.load_cards(self.root).checked()
        path = self.card()
        path.unlink()
        path.symlink_to(outside)
        with self.assertRaises(catalog.CatalogError):
            catalog.load_cards(self.root).checked()

    def test_generated_destination_symlink_cannot_overwrite_another_file(self):
        catalog = self.catalog
        self.card()
        victim = self.root.parent / 'victim.json'
        victim.write_text('unchanged')
        (self.root / 'library/index.json').symlink_to(victim)
        with self.assertRaises(catalog.CatalogError):
            catalog.build(self.root)
        with self.assertRaisesRegex(catalog.CatalogError, 'escapes package'):
            catalog.verify(self.root)
        self.assertEqual('unchanged', victim.read_text())

    def library_files(self):
        return {path.name: path.read_bytes() for path in (self.root / 'library').iterdir() if path.is_file()}

    def test_failed_build_leaves_the_previous_views_whole(self):
        self.card()
        self.catalog.build(self.root)
        views = self.library_files()
        self.card(self.metadata(self.LIBRARY.second, title='\ud800 cannot be encoded'))
        result = self.run_catalog('build')
        self.assertEqual(FAILED, result.returncode)
        self.assertIn('utf-8', result.stderr)
        self.assertEqual(views, self.library_files())

    def test_interrupted_build_leaves_the_previous_views_and_no_partial_file(self):
        self.card()
        self.catalog.build(self.root)
        views = self.library_files()
        self.card(self.metadata(summary='A rebuilt view that never lands.'))
        with mock.patch('os.replace', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.catalog.build(self.root)
        self.assertEqual(views, self.library_files())

    def test_crash_between_the_two_renames_leaves_one_view_reported_stale(self):
        self.card()
        self.catalog.build(self.root)
        self.card(self.metadata(summary='Only the first view lands.'))
        replace, calls = os.replace, []
        def interrupt_second(source, destination):
            calls.append(destination)
            if len(calls) == 2:
                raise KeyboardInterrupt
            replace(source, destination)
        with mock.patch('os.replace', side_effect=interrupt_second), self.assertRaises(KeyboardInterrupt):
            self.catalog.build(self.root)
        self.assertEqual({'index.json', 'index.md'}, set(self.library_files()))
        with self.assertRaisesRegex(self.catalog.CatalogError, rf'missing or stale: {re.escape(Path(calls[1]).name)};'):
            self.catalog.verify(self.root)

    def test_rebuilt_views_keep_their_mode_and_new_views_are_world_readable(self):
        self.card()
        self.catalog.build(self.root)
        library = self.root / 'library'
        (library / 'index.json').chmod(0o640)
        (library / 'index.md').unlink()
        self.card(self.metadata(summary='A rebuilt view keeps its mode.'))
        self.catalog.build(self.root)
        self.assertEqual(0o640, stat.S_IMODE((library / 'index.json').stat().st_mode))
        self.assertEqual(0o644, stat.S_IMODE((library / 'index.md').stat().st_mode))

    def test_views_that_differ_only_in_bytes_are_stale(self):
        self.card()
        self.catalog.build(self.root)
        for name in ('index.md', 'index.json'):
            with self.subTest(view=name):
                view = self.root / 'library' / name
                built = view.read_bytes()
                view.write_bytes(built.replace(b'\n', b'\r\n'))
                result = self.run_catalog('validate')
                self.assertEqual(FAILED, result.returncode)
                self.assertIn(f'missing or stale: {name};', result.stderr)
                view.write_bytes(built)
                self.assertEqual(PASSED, self.run_catalog('validate').returncode)

    def test_leftover_temporary_view_fails_validation(self):
        self.card()
        self.catalog.build(self.root)
        leftover = self.root / 'library/.index.json.0123456789abcdef.tmp'
        leftover.write_text('{}')
        result = self.run_catalog('validate')
        self.assertEqual(FAILED, result.returncode)
        self.assertIn(leftover.name, result.stderr)

    def test_show_prints_the_card_and_the_relations_stored_on_other_cards(self):
        first, second = self.LIBRARY.first, self.LIBRARY.second
        cards = {first: self.card(self.metadata(first, related=[second])), second: self.card(self.metadata(second))}
        for identity, linked_from in ((first, 'none'), (second, first)):
            with self.subTest(identity=identity):
                shown = self.run_catalog('show', identity)
                self.assertEqual(PASSED, shown.returncode, shown.stderr)
                self.assertEqual(cards[identity].read_text()
                                 + f'\nGenerated (not in this card): related cards that list this one: {linked_from}\n',
                                 shown.stdout)

    def test_show_prints_a_valid_card_while_another_card_is_invalid(self):
        shown_card = self.card()
        self.card(self.metadata(self.LIBRARY.second, status='unreviewed'))
        shown = self.run_catalog('show', self.LIBRARY.first)
        self.assertEqual(INCOMPLETE, shown.returncode, shown.stderr)
        self.assertEqual(shown_card.read_text()
                         + '\nGenerated (not in this card): related cards that list this one: none\n', shown.stdout)
        self.assertIn(f'{self.LIBRARY.second}.md:\n  - status must be one of', shown.stderr)
        for command in (['show', self.LIBRARY.second], ['validate'], ['list']):
            with self.subTest(command=command):
                result = self.run_catalog(*command)
                self.assertEqual(FAILED, result.returncode)
                self.assertIn(f'{self.LIBRARY.second}.md:\n  - status must be one of', result.stderr)

    def test_show_is_incomplete_whenever_a_card_did_not_load(self):
        first, second = self.LIBRARY.first, self.LIBRARY.second
        broken = {
            'earlier card': (second, self.metadata(first, status='unreviewed'), None),
            'later card': (first, self.metadata(second, status='unreviewed'), None),
            'stem that differs from its id': (second, self.metadata('aa-renamed', related=[second]), 'zz-renamed.md'),
        }
        for case, (shown_id, meta, filename) in broken.items():
            with self.subTest(case=case):
                for path in (self.root / 'library/entries').glob('*.md'):
                    path.unlink()
                shown_card = self.card(self.metadata(shown_id))
                broken_card = self.card(meta, filename=filename)
                shown = self.run_catalog('show', shown_id)
                self.assertEqual(INCOMPLETE, shown.returncode, shown.stderr)
                self.assertTrue(shown.stdout.startswith(shown_card.read_text()), shown.stdout)
                self.assertIn(f'{broken_card.name}:', shown.stderr)
                self.assertIn(f'may be incomplete because {broken_card.stem} did not load', shown.stderr)

    def test_show_checks_the_card_alone_and_validate_checks_its_related_ids(self):
        shown_card = self.card(self.metadata(related=['zz-missing-resource']))
        shown = self.run_catalog('show', self.LIBRARY.first)
        self.assertEqual(PASSED, shown.returncode, shown.stderr)
        self.assertTrue(shown.stdout.startswith(shown_card.read_text()), shown.stdout)
        result = self.run_catalog('validate')
        self.assertEqual(FAILED, result.returncode)
        self.assertIn('unknown related ID zz-missing-resource', result.stderr)

    def test_loaded_catalog_keeps_the_cards_that_parsed_beside_the_errors(self):
        catalog = self.catalog
        self.card()
        self.card(self.metadata(self.LIBRARY.second, status='unreviewed'))
        loaded = catalog.load_cards(self.root)
        self.assertEqual([self.LIBRARY.first], [card.meta['id'] for card in loaded.cards])
        self.assertEqual([self.LIBRARY.second], list(loaded.unloaded))
        with self.assertRaisesRegex(catalog.CatalogError, f'{self.LIBRARY.second}.md:'):
            loaded.checked()

    def test_outcomes_are_the_exit_code_table(self):
        self.assertEqual(CODES, {outcome.name.lower(): outcome.value for outcome in self.catalog.Outcome})

    def test_failed_view_write_is_failed(self):
        if os.geteuid() == 0:
            self.skipTest('root ignores directory permissions')
        self.card()
        library = self.root / 'library'
        library.chmod(0o555)
        try:
            result = self.run_catalog('build')
        finally:
            library.chmod(0o755)
        self.assertEqual(FAILED, result.returncode, result.stderr)
        self.assertIn('cannot write', result.stderr)

    def test_unreadable_library_is_incomplete(self):
        if os.geteuid() == 0:
            self.skipTest('root ignores directory permissions')
        self.card()
        for directory, command in (('library/entries', 'validate'), ('library', 'list')):
            with self.subTest(directory=directory):
                path = self.root / directory
                path.chmod(0)
                try:
                    result = self.run_catalog(command)
                finally:
                    path.chmod(0o755)
                self.assertEqual(INCOMPLETE, result.returncode, result.stderr)
                self.assertNotIn('Traceback', result.stderr)

    def test_unreadable_card_is_incomplete(self):
        self.card()
        (self.root / 'library/entries' / f'{self.LIBRARY.second}.md').mkdir()
        result = self.run_catalog('show', self.LIBRARY.second)
        self.assertEqual(INCOMPLETE, result.returncode, result.stderr)

    def test_search_runs_without_external_executables(self):
        self.card()
        result = self.run_catalog('find', 'example.org', '--kind', self.LIBRARY.kind, '--json', env={'PATH': ''})
        self.assertEqual(PASSED, result.returncode, result.stderr)
        records = json.loads(result.stdout)
        self.assertEqual([self.LIBRARY.first], [r['id'] for r in records])
        self.assertIn('sources', records[0]['matches']['example.org'])

    def test_local_source_is_explicitly_local_only(self):
        catalog = self.catalog
        m = self.metadata()
        m['sources'][0]['url'] = 'local:optional-user-reference'
        self.card(m)
        with self.assertRaisesRegex(catalog.CatalogError, 'local-only'):
            catalog.load_cards(self.root).checked()
        m['availability'] = 'local-only'
        self.card(m)
        catalog.build(self.root)
        self.assertIn('local source', (self.root / 'library/index.md').read_text())

    def test_sources_and_evidence_are_searchable_with_explicit_match_fields(self):
        catalog = self.catalog
        self.card()
        cards = catalog.load_cards(self.root).checked()
        found = catalog.select(cards, self.query('example.org historical'))
        self.assertEqual(['sources'], found[0][1]['example.org'])
        self.assertEqual(['evidence'], found[0][1]['historical'])
        found = catalog.select(cards, self.query('example.org source-inspected'))
        self.assertEqual(['sources'], found[0][1]['example.org'])
        self.assertEqual(['evidence'], found[0][1]['source-inspected'])

    def test_query_accepts_only_declared_filters_and_casefolds_terms(self):
        catalog = self.catalog
        field = next(iter(catalog.FACETS))
        label = self.other_label(field)
        query = catalog.Query.parse('Compare  CORRECTION', {'kind': [self.LIBRARY.kind]}, {field: [label]})
        self.assertEqual(('compare', 'correction'), query.terms)
        self.assertEqual(query, catalog.Query.parse('compare correction', {'kind': (self.LIBRARY.kind,)}, {field: {label}}))
        self.assertEqual(1, len({query, catalog.Query.parse('compare correction', {'kind': [self.LIBRARY.kind]}, {field: [label]})}))
        for closed, facets in (({'kinds': []}, {}), ({}, {'undeclared-facet': []}), ({'kind': ['unknown-kind']}, {})):
            with self.subTest(closed=closed, facets=facets), self.assertRaises(catalog.CatalogError):
                catalog.Query.parse('', closed, facets)

    def test_clean_build_can_bootstrap_internal_links_to_generated_views(self):
        self.card(body=self.body() + '\n[Browse related resources](../index.md)\n')
        self.catalog.build(self.root)
        self.catalog.verify(self.root)
        self.assertTrue((self.root / 'library/index.md').is_file())

    def test_source_url_cannot_embed_credentials_or_control_characters(self):
        for url in ['https://user:secret@example.org/source', 'https://example.org/\nsource', 'https://[invalid']:
            with self.subTest(url=url):
                m = self.metadata()
                m['sources'][0]['url'] = url
                self.card(m)
                with self.assertRaises(self.catalog.CatalogError):
                    self.catalog.load_cards(self.root).checked()

    def test_filters_use_all_query_terms_and_all_repeated_facet_values(self):
        catalog = self.catalog
        field, (flag, _) = next(iter(catalog.FACETS.items()))
        self.card()
        other = self.metadata(self.LIBRARY.second, summary='Explore quiet illustration.')
        other['facets'][field] = [self.other_label(field)]
        self.card(other, body=self.body().replace('Compare repeated operations', 'Explore unfamiliar material'))
        cards = catalog.load_cards(self.root).checked()
        found = catalog.select(cards, self.query('compare correction', **{flag: self.LIBRARY.facets[f] for f, (flag, _) in catalog.FACETS.items()}))
        self.assertEqual([self.LIBRARY.first], [c.meta['id'] for c, _ in found])
        self.assertIn('annotation', found[0][1]['correction'])
        self.assertFalse(catalog.select(cards, self.query('compare illustration')))
        self.assertFalse(catalog.select(cards, self.query(**{flag: [self.LIBRARY.facets[field][0], self.other_label(field)]})))
        other_kind = next(kind for kind in catalog.KINDS if kind != self.LIBRARY.kind)
        self.assertEqual(2, len(catalog.select(cards, self.query(kind=[self.LIBRARY.kind, other_kind]))))

    def test_repeated_facet_flags_require_every_value_through_the_cli(self):
        self.card()
        for field, (flag, _) in self.catalog.FACETS.items():
            values = self.LIBRARY.facets[field]
            if not values:
                continue
            with self.subTest(flag=flag):
                other = self.metadata(self.LIBRARY.second)
                label = self.other_label(field)
                other['facets'][field] = [label, *values[:-1]]
                self.card(other)
                def listed(*labels):
                    result = self.run_catalog('list', *[a for label in labels for a in ('--' + flag, label)], '--json')
                    self.assertEqual(PASSED, result.returncode, result.stderr)
                    return [r['id'] for r in json.loads(result.stdout)]
                self.assertEqual([self.LIBRARY.first], listed(*values))
                self.assertEqual([self.LIBRARY.second], listed(label))
                self.assertEqual([], listed(values[-1], label))

    def test_relocated_copy_runs_without_original_repository_or_dependencies(self):
        self.card()
        self.catalog.build(self.root)
        relocated = self.root.parent / 'relocated'
        shutil.copytree(self.root, relocated)
        shutil.rmtree(self.root)
        result = self.run_catalog('find', 'correction', '--json', script=relocated / 'scripts/catalog.py', cwd=self.root.parent)
        self.assertEqual(PASSED, result.returncode, result.stderr)
        self.assertEqual(self.LIBRARY.first, json.loads(result.stdout)[0]['id'])
        shown = self.run_catalog('show', '../private', script=relocated / 'scripts/catalog.py')
        self.assertEqual(FAILED, shown.returncode)
        self.assertIn('not a path', shown.stderr)

    def test_facet_summary_discovers_exact_filter_vocabulary(self):
        self.card()
        self.card(self.metadata(self.LIBRARY.second, status='candidate'))
        result = self.run_catalog('facets', '--status', 'curated', '--json')
        self.assertEqual(PASSED, result.returncode, result.stderr)
        summary = json.loads(result.stdout)
        self.assertEqual(1, summary['resource_count'])
        self.assertEqual({field: {value: 1 for value in values} for field, values in self.LIBRARY.facets.items()},
                         summary['facets'])

    def test_unicode_annotations_survive_generation_and_search(self):
        field, (flag, _) = next(iter(self.catalog.FACETS.items()))
        self.card(self.metadata(title='근거와 핵심 주장'), body=self.body() + '\n핵심 주장을 근거와 연결합니다.\n')
        self.catalog.build(self.root)
        self.assertIn('근거와 핵심 주장', (self.root / 'library/index.json').read_text())
        self.assertIn('근거와 핵심 주장', (self.root / 'library/index.md').read_text())
        result = self.run_catalog('find', '핵심 주장', '--' + flag, self.LIBRARY.facets[field][0], '--json')
        self.assertEqual(PASSED, result.returncode, result.stderr)
        records = json.loads(result.stdout)
        self.assertEqual([self.LIBRARY.first], [r['id'] for r in records])
        self.assertIn('annotation', records[0]['matches']['핵심'])

    def test_an_unpinned_source_requires_live_at_inspection(self):
        catalog = self.catalog
        for freshness in catalog.FRESHNESS:
            with self.subTest(freshness=freshness):
                m = self.metadata()
                m['sources'].append({**m['sources'][0], 'url': 'https://example.org/live', 'pinned': False})
                m['evidence']['freshness'] = freshness
                self.card(m)
                if freshness == 'live-at-inspection':
                    self.assertEqual(1, len(catalog.load_cards(self.root).checked()))
                else:
                    with self.assertRaisesRegex(catalog.CatalogError, 'freshness must be live-at-inspection'):
                        catalog.load_cards(self.root).checked()

    def test_every_source_states_whether_it_is_pinned(self):
        catalog = self.catalog
        for pinned in (None, 'false', 0):
            with self.subTest(pinned=pinned):
                m = self.metadata()
                if pinned is None:
                    del m['sources'][0]['pinned']
                else:
                    m['sources'][0]['pinned'] = pinned
                self.card(m)
                with self.assertRaisesRegex(catalog.CatalogError, r'sources\[1\]\.pinned must be true or false'):
                    catalog.load_cards(self.root).checked()

    def test_malformed_metadata_reports_error_instead_of_type_traceback(self):
        m = self.metadata()
        m['evidence']['freshness'] = ['historical']
        self.card(m)
        result = self.run_catalog('validate')
        self.assertEqual(FAILED, result.returncode)
        self.assertIn('freshness', result.stderr)
        self.assertNotIn('Traceback', result.stderr)
