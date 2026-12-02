"""Check discovery and resource integrity; behavior is evaluated with real agent trials."""
from pathlib import Path
import importlib.util
import re
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / 'skills'
_spec = importlib.util.spec_from_file_location('install_skills', ROOT / 'scripts/install_skills.py')
install_skills = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(install_skills)
EXPECTED = set(install_skills.discover_catalog(ROOT))
README_ROW = re.compile(r'^\| `([a-z0-9-]+)` \| .+ \| (Normal discovery|Explicit opt-in only) \|$', re.MULTILINE)

class SkillPackageTests(unittest.TestCase):
    def test_every_skill_directory_is_installable(self):
        self.assertEqual({p.name for p in SKILLS.iterdir() if p.is_dir()}, EXPECTED)

    def test_readme_table_lists_each_installable_skill_and_its_invocation(self):
        found = README_ROW.findall((ROOT / 'README.md').read_text())
        rows = dict(found)
        self.assertEqual(len(found), len(rows))
        self.assertEqual(set(rows), EXPECTED)
        for name, invocation in rows.items():
            with self.subTest(skill=name):
                agent = yaml.safe_load((SKILLS / name / 'agents/openai.yaml').read_text())
                implicit = agent.get('policy', {}).get('allow_implicit_invocation', True)
                self.assertEqual(invocation == 'Normal discovery', implicit)

    def test_metadata(self):
        for name in EXPECTED:
            with self.subTest(skill=name):
                directory = SKILLS / name
                text = (directory / 'SKILL.md').read_text()
                match = re.match(r'^---\n(.*?)\n---\n', text, re.DOTALL)
                self.assertIsNotNone(match)
                metadata = yaml.safe_load(match.group(1))
                self.assertEqual(metadata['name'], name)
                self.assertTrue(metadata['description'].strip())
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

    def test_retired_tools_are_not_discoverable_skills(self):
        for directory in ('integrations', 'legacy', 'tools'):
            self.assertFalse(list((ROOT / directory).rglob('SKILL.md')))

if __name__ == '__main__':
    unittest.main()
