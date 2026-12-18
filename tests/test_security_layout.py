import ast
from html.parser import HTMLParser
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inline = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'script' and 'src' not in attrs and attrs.get('type') != 'application/ld+json':
            self.inline.append(tag)
        self.inline.extend(name for name in attrs if name.startswith('on'))


class SecurityLayout(unittest.TestCase):
    def test_scripts_policy_only_allows_same_origin(self):
        tree = ast.parse((ROOT / 'app.py').read_text())
        csp = next(
            ast.literal_eval(node.value)
            for node in tree.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == 'csp' for target in node.targets)
        )
        self.assertEqual(csp['script-src'], ["'self'"])

    def test_templates_contain_no_inline_executable_javascript(self):
        for template in (ROOT / 'templates').glob('*.html'):
            with self.subTest(template=template.name):
                parser = Scripts()
                parser.feed(template.read_text())
                self.assertEqual(parser.inline, [])

    def test_container_declares_non_root_runtime_user(self):
        directives = [
            line.split()[1].split(':')[0]
            for line in (ROOT / 'Dockerfile').read_text().splitlines()
            if line.startswith('USER ')
        ]
        self.assertTrue(directives, 'Dockerfile must declare a runtime user')
        self.assertNotIn(directives[-1], ('0', 'root'))
