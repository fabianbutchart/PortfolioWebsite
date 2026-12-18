from html.parser import HTMLParser
from pathlib import Path
import unittest
from urllib.parse import urlsplit
from xml.etree import ElementTree

from app import app


class Page(HTMLParser):
    def __init__(self, body):
        super().__init__()
        self.canonicals = []
        self.descriptions = []
        self.title = ''
        self.in_title = False
        self.project_links = []
        self.link = None
        self.ids = set()
        self.feed(body)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.add(a['id'])
        if tag == 'link' and a.get('rel') == 'canonical':
            self.canonicals.append(a.get('href'))
        if tag == 'meta' and a.get('name') == 'description':
            self.descriptions.append(a.get('content'))
        if tag == 'title':
            self.in_title = True
        if tag == 'a' and 'card-link' in a.get('class', '').split():
            self.link = [a.get('href'), '']
            self.project_links.append(self.link)

    def handle_endtag(self, tag):
        if tag == 'title':
            self.in_title = False
        if tag == 'a':
            self.link = None

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.link is not None:
            self.link[1] += data


class SearchMetadataTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def page(self, path):
        response = self.client.get(path, base_url='https://www.fabianbutchart.com')
        self.assertEqual(response.status_code, 200)
        return Page(response.get_data(as_text=True))

    def test_unique_page_metadata_matches_sitemap_and_ignores_tracking_params(self):
        root = Path(__file__).resolve().parents[1]
        sitemap = ElementTree.parse(root / 'static/sitemap.xml')
        canonicals = {node.text for node in sitemap.findall('.//{*}loc')}
        seen_titles, seen_descriptions = set(), set()
        for path in ('/', '/projects', '/about'):
            with self.subTest(path=path):
                page = self.page(path + '?utm_source=example')
                expected = 'https://fabianbutchart.com' + path
                self.assertEqual(page.canonicals, [expected])
                self.assertIn(expected, canonicals)
                self.assertTrue(page.title.strip())
                self.assertEqual(len(page.descriptions), 1)
                self.assertTrue(page.descriptions[0].strip())
                seen_titles.add(page.title)
                seen_descriptions.add(page.descriptions[0])
        self.assertEqual(len(seen_titles), 3)
        self.assertEqual(len(seen_descriptions), 3)

    def test_featured_project_links_name_and_reach_specific_projects(self):
        homepage, projects = self.page('/'), self.page('/projects')
        expected = {
            'first-tech-challenge': 'First Tech Challenge',
            'turing-machine-simulator': 'Turing Machine Simulator',
            'formula-student-ai': 'Formula Student AI',
        }
        self.assertEqual(len(homepage.project_links), len(expected))
        for url, title in homepage.project_links:
            target = urlsplit(url)
            self.assertEqual(target.path, '/projects')
            self.assertIn(target.fragment, expected)
            self.assertIn(target.fragment, projects.ids)
            self.assertIn(expected.pop(target.fragment), title)
        self.assertFalse(expected)
