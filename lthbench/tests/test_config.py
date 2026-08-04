import json
import tempfile
import unittest
from pathlib import Path

from lthbench.io import load_config


class ConfigTests(unittest.TestCase):
    def test_nested_credentials_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"provider": {"api_key": "must-not-be-here"}}))
            with self.assertRaises(ValueError):
                load_config(path)

    def test_model_list_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"models": ["model-a", "model-b"]}))
            self.assertEqual(load_config(path)["models"], ["model-a", "model-b"])


if __name__ == "__main__":
    unittest.main()
