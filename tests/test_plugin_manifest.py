"""Keep the repository loadable as an Agent Plugins 1.1.0 plugin, within Capy's GitHub plugin limits."""
from pathlib import Path
import json
import os
import re
import subprocess
import unittest

from test_skill_packages import EXPECTED, frontmatter

ROOT = Path(__file__).resolve().parents[1]
SPEC = 'https://agent-plugins.org/schemas/1.1.0'
MANIFEST_FIELDS = {
    '$schema', 'name', 'version', 'displayName', 'description', 'author', 'homepage', 'repository',
    'license', 'privacyPolicyUrl', 'termsOfServiceUrl', 'keywords', 'extensions',
}
PLUGIN_NAME = re.compile(r'^(?!.*(?:--|\.\.))[a-z0-9](?:[a-z0-9.-]{0,62}[a-z0-9])?$')
SKILL_NAME = re.compile(r'^(?!.*--)[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$')
SEMVER = re.compile(r'^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$')
MAX_DESCRIPTION = 1024
MAX_FILES = 2000
MAX_BYTES = 20 * 1024 * 1024


class PluginManifestTests(unittest.TestCase):
    def test_plugin_json(self):
        manifest = json.loads((ROOT / 'plugin.json').read_text())
        self.assertLessEqual(set(manifest), MANIFEST_FIELDS)
        self.assertEqual(manifest['$schema'], f'{SPEC}/plugin.schema.json')
        self.assertRegex(manifest['name'], PLUGIN_NAME)
        self.assertRegex(manifest['version'], SEMVER)
        self.assertTrue(manifest['description'].strip())
        self.assertTrue(all(isinstance(value, dict) for value in manifest['extensions'].values()))
        self.assertTrue(manifest['extensions']['ai.capy']['displayName'].strip())

    def test_mcp_json_declares_no_servers(self):
        config = json.loads((ROOT / 'mcp.json').read_text())
        self.assertEqual(config, {'$schema': f'{SPEC}/mcp.schema.json', 'mcpServers': {}})

    def test_skills_load_as_plugin_skills(self):
        for name in EXPECTED:
            with self.subTest(skill=name):
                self.assertRegex(name, SKILL_NAME)
                description = frontmatter(name)['description']
                self.assertTrue(description.strip())
                self.assertLessEqual(len(description), MAX_DESCRIPTION)

    def test_repository_fits_plugin_limits(self):
        if (ROOT / '.git').exists():
            listed = subprocess.run(
                ['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True
            ).stdout.decode().split('\0')
        else:
            listed = []
            for folder, folders, names in os.walk(ROOT):
                folders[:] = [name for name in folders if name != '__pycache__']
                listed += [os.path.relpath(os.path.join(folder, name), ROOT) for name in names]
        files = [ROOT / path for path in listed if path and (ROOT / path).is_file()]
        self.assertLess(len(files), MAX_FILES)
        self.assertLess(sum(path.stat().st_size for path in files), MAX_BYTES)


if __name__ == '__main__':
    unittest.main()
