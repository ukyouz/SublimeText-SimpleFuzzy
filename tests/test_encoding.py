"""Checks that Sublime Text encoding names are mapped to Python codecs.

Run with: python3 tests/test_encoding.py
The sublime/sublime_plugin modules are stubbed so this runs outside Sublime Text.
"""
import codecs
import importlib.util
import os
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_simple_fuzzy():
    sublime = types.ModuleType("sublime")
    sublime_plugin = types.ModuleType("sublime_plugin")
    sublime.TRANSIENT = 1

    class ListInputItem:
        def __init__(self, text, value, annotation=""):
            self.text, self.value, self.annotation = text, value, annotation

    class _Command:
        pass

    sublime.ListInputItem = ListInputItem
    sublime.error_message = lambda msg: None
    sublime.set_timeout_async = lambda fn, ms=0: fn()
    sublime_plugin.WindowCommand = _Command
    sublime_plugin.TextCommand = _Command
    sublime_plugin.ListInputHandler = _Command
    sys.modules["sublime"] = sublime
    sys.modules["sublime_plugin"] = sublime_plugin

    spec = importlib.util.spec_from_file_location(
        "SimpleFuzzy", os.path.join(ROOT, "SimpleFuzzy.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sf = _load_simple_fuzzy()


class _Selection:
    def __getitem__(self, index):
        return 0


class _Settings:
    def get(self, key, default=""):
        return default


class _View:
    def __init__(self, path, encoding):
        self._path, self._encoding = path, encoding

    def encoding(self):
        return self._encoding

    def file_name(self):
        return self._path

    def sel(self):
        return _Selection()

    def settings(self):
        return _Settings()


class _Window:
    def __init__(self, folder, view):
        self._folder, self._view = folder, view

    def folders(self):
        return [self._folder]

    def active_view(self):
        return self._view

    def find_open_file(self, filename):
        return None


class EncodingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        with open(os.path.join(self.tmp.name, "bom.txt"), "wb") as f:
            f.write("alpha\nbeta\n".encode("utf-8-sig"))
        with open(os.path.join(self.tmp.name, "latin.txt"), "wb") as f:
            f.write("caf\xe9\ngamma\n".encode("cp1252"))

    def tearDown(self):
        self.tmp.cleanup()

    def _items(self, encoding):
        view = _View(os.path.join(self.tmp.name, "bom.txt"), encoding)
        handler = sf.FolderLineInputHandler(_Window(self.tmp.name, view))
        return sorted(item.text for item in handler.list_items())

    def test_python_encoding_maps_sublime_names(self):
        self.assertEqual(sf._python_encoding("UTF-8"), "utf-8")
        self.assertEqual(sf._python_encoding("UTF-8 with BOM"), "utf-8-sig")
        self.assertEqual(sf._python_encoding("Western (Windows 1252)"), "cp1252")
        self.assertEqual(sf._python_encoding("Undefined"), "utf-8")
        self.assertEqual(sf._python_encoding("Hexadecimal"), "utf-8")
        self.assertEqual(sf._python_encoding("Not A Codec"), "utf-8")
        self.assertEqual(sf._python_encoding(None), "utf-8")
        for codec in sf.SUBLIME_ENCODINGS.values():
            codecs.lookup(codec)

    def test_utf8_with_bom_does_not_raise(self):
        self.assertEqual(self._items("UTF-8 with BOM"), ["alpha", "beta"])

    def test_windows_1252_does_not_raise(self):
        self.assertIn("caf\xe9", self._items("Western (Windows 1252)"))

    def test_unknown_encoding_falls_back_to_utf8(self):
        self.assertEqual(self._items("Some Future Encoding"), ["beta", "\ufeffalpha"])


if __name__ == "__main__":
    unittest.main()
