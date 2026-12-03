"""Check discovery and resource integrity; behavior is evaluated with real agent trials."""
from pathlib import Path
import re
import unittest
import yaml

from installer_package import skills_installer

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / 'skills'
CATALOG = skills_installer.discover_catalog(ROOT)
EXPECTED = set(CATALOG)
README_ROW = re.compile(
    r'^\| `([a-z0-9-]+)` \| .+ \| (Normal discovery|Explicit opt-in only) \| (.+) \|$', re.MULTILINE
)
IMPORTANCE_TEST_OPENING = 'A fact is important when'
IMPORTANCE_TEST = re.compile(rf'^{IMPORTANCE_TEST_OPENING} .*\n\n(?:- .*\n)+', re.MULTILINE)
IMPORTANCE_TEST_OWNER = SKILLS / 'prioritize-important-information' / 'SKILL.md'


def frontmatter(name):
    match = re.match(r'^---\n(.*?)\n---\n', (SKILLS / name / 'SKILL.md').read_text(), re.DOTALL)
    return None if match is None else yaml.safe_load(match.group(1))


class SkillPackageTests(unittest.TestCase):
    def test_every_skill_directory_is_installable(self):
        self.assertEqual({p.name for p in SKILLS.iterdir() if p.is_dir()}, EXPECTED)

    def test_readme_table_lists_each_installable_skill_its_invocation_and_dependencies(self):
        found = README_ROW.findall((ROOT / 'README.md').read_text())
        rows = {name: (invocation, depends) for name, invocation, depends in found}
        self.assertEqual(len(found), len(rows))
        self.assertEqual(set(rows), EXPECTED)
        for name, (invocation, depends) in rows.items():
            with self.subTest(skill=name):
                self.assertEqual(depends, ', '.join(f'`{dependency}`' for dependency in CATALOG[name]) or '—')
                agent = yaml.safe_load((SKILLS / name / 'agents/openai.yaml').read_text())
                implicit = agent.get('policy', {}).get('allow_implicit_invocation', True)
                self.assertEqual(invocation == 'Normal discovery', implicit)

    def test_metadata(self):
        for name in EXPECTED:
            with self.subTest(skill=name):
                directory = SKILLS / name
                metadata = frontmatter(name)
                self.assertIsNotNone(metadata)
                self.assertEqual(metadata['name'], name)
                self.assertTrue(metadata['description'].strip())
                decoded = skills_installer.declared_dependencies((directory / 'SKILL.md').read_text())
                self.assertEqual(CATALOG[name], decoded)
                raw = metadata.get('metadata', {}).get('dependencies')
                self.assertEqual(raw, skills_installer.DEPENDENCY_SEPARATOR.join(decoded) if decoded else None)
                agent = yaml.safe_load((directory / 'agents/openai.yaml').read_text())
                interface = agent['interface']
                self.assertTrue(interface['display_name'])
                self.assertTrue(25 <= len(interface['short_description']) <= 64)
                self.assertIn(f'${name}', interface['default_prompt'])

    def test_linked_local_resources_resolve(self):
        for name in EXPECTED:
            directory = SKILLS / name
            for path in directory.rglob('*.md'):
                for target in re.findall(r'\]\(([^)]+)\)', path.read_text()):
                    if '://' in target or target.startswith('#'):
                        continue
                    with self.subTest(file=str(path), target=target):
                        resource = (path.parent / target.split('#', 1)[0]).resolve()
                        self.assertTrue(resource.is_file())
                        self.assertTrue(resource.is_relative_to(directory.resolve()))

    def test_importance_test_copies_match_their_owner(self):
        """The importance test is the owner's opening paragraph and the list that follows it.

        Every skill file that opens a paragraph the same way must carry that excerpt verbatim.
        """
        owner_text = IMPORTANCE_TEST_OWNER.read_text()
        owner = IMPORTANCE_TEST.findall(owner_text)
        self.assertEqual(1, len(owner))
        self.assertEqual(1, len(re.findall(rf'^{IMPORTANCE_TEST_OPENING} ', owner_text, re.MULTILINE)))
        copies = 0
        for path in sorted(SKILLS.rglob('*.md')):
            text = path.read_text()
            openings = len(re.findall(rf'^{IMPORTANCE_TEST_OPENING} ', text, re.MULTILINE))
            if not openings or path == IMPORTANCE_TEST_OWNER:
                continue
            copies += openings
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertEqual(owner * openings, IMPORTANCE_TEST.findall(text))
        self.assertTrue(copies)

    def test_retired_tools_are_not_discoverable_skills(self):
        for directory in ('integrations', 'legacy', 'tools'):
            self.assertFalse(list((ROOT / directory).rglob('SKILL.md')))

if __name__ == '__main__':
    unittest.main()
