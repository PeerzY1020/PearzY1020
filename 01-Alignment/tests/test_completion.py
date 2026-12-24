import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from optical_alignment import native
from optical_alignment.algorithms import run_search, ALGORITHMS
from optical_alignment.model import AlignmentConfig,create_scenario


class CompletionTests(unittest.TestCase):
    def test_controller_failure_log(self):
        for model,directory in (("pop","pop"),("ficl","joint")):
            with TemporaryDirectory() as folder,patch.object(native,"ROOT",Path(folder)),patch.object(native,"worker",side_effect=TimeoutError("meter")):
                with self.assertRaises(TimeoutError):
                    native.run(model=model)
                failed,=(Path(folder)/"outputs"/directory).glob("*/failure.json")
                self.assertEqual(json.loads(failed.read_text(encoding="utf8"))["error_type"],"TimeoutError")
                self.assertFalse((failed.parent/"result.json").exists())

    def test_outage(self):
        cfg=AlignmentConfig(dropout_probability=1)
        for name in ALGORITHMS:
            r=run_search(cfg,name,create_scenario(cfg,1,42))
            self.assertEqual(r.failure_reason,"signal_dropout")
            self.assertEqual(r.samples,9)

    def test_input_validation(self):
        for values in (dict(noise=-.1),dict(noise=float("nan")),dict(model="bogus")):
            with self.assertRaises(ValueError):
                native.run(**values)

