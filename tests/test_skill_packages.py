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
MAX_LISTED_DESCRIPTION = 400
SECTION_CITATION = re.compile(r'`([a-z0-9-]+)` \([^)]*\bits "([^"]+)" section\)')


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

    def test_descriptions_lead_with_when_to_use_and_fit_the_skill_list(self):
        for name in EXPECTED:
            with self.subTest(skill=name):
                description = frontmatter(name)['description']
                self.assertTrue(description.startswith('Use '), description)
                self.assertLessEqual(len(description), MAX_LISTED_DESCRIPTION)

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

    def test_every_reference_is_reachable_from_its_skill(self):
        for name in EXPECTED:
            directory = SKILLS / name
            reached, pending = set(), [directory / 'SKILL.md']
            while pending:
                document = pending.pop()
                for target in re.findall(r'\]\(([^)]+)\)', document.read_text()):
                    resource = (document.parent / target.split('#', 1)[0]).resolve()
                    if '://' not in target and resource.suffix == '.md' and resource.is_file() and resource not in reached:
                        reached.add(resource)
                        pending.append(resource)
            for reference in (directory / 'references').glob('**/*.md'):
                with self.subTest(reference=str(reference.relative_to(SKILLS))):
                    self.assertIn(reference.resolve(), reached)

    def test_section_citations_name_a_declared_dependency_and_an_existing_heading(self):
        for name in sorted(EXPECTED):
            for document in sorted((SKILLS / name).rglob('*.md')):
                for cited, heading in SECTION_CITATION.findall(document.read_text()):
                    with self.subTest(document=str(document.relative_to(SKILLS)), cited=cited, heading=heading):
                        self.assertIn(cited, CATALOG[name])
                        self.assertRegex((SKILLS / cited / 'SKILL.md').read_text(), rf'(?m)^## {re.escape(heading)}$')

    def test_retired_tools_are_not_discoverable_skills(self):
        self.assertFalse(list((ROOT / 'tools').rglob('SKILL.md')))

if __name__ == '__main__':
    unittest.main()
