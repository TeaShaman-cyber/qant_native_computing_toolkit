import unittest
from rust_crap import complexity, observe, line_observation


class Attribution(unittest.TestCase):
    def setUp(self):
        self.filename = "/qant-src/src/demo.rs"
        self.scope = {"name": "demo", "start_line": 1, "end_line": 5,
                      "metrics": {"cyclomatic": {"sum": 4}, "nom": {"total": 2}}}

    def function(self, name, regions):
        return {"name": name, "filenames": [self.filename], "regions": regions}

    def test_decisions_not_closure_base_paths(self):
        self.assertEqual(complexity(self.scope), 3)

    def test_root_and_closure_union(self):
        root = self.function("_RNv4gen24demo", [
            [1, 1, 2, 1, 1, 0, 0, 0], [5, 1, 5, 2, 0, 0, 0, 0]])
        closure = self.function("_RNCNv4gen24demo0", [
            [3, 1, 3, 4, 1, 0, 0, 0], [4, 1, 4, 4, 0, 0, 0, 3]])
        ob = observe(self.scope, [root, root, closure], self.filename)
        self.assertEqual((ob["covered"], ob["regions"]), (2, 3))
        self.assertAlmostEqual(ob["crap_region_proxy"], 3 + 9 / 27)

    def test_no_exact_scope_is_unknown(self):
        f = self.function("_RNv4demo", [[2, 1, 2, 3, 0, 0, 0, 0]])
        self.assertIsNone(observe(self.scope, [f], self.filename))

    def test_line_scope_excludes_neighbor(self):
        ob = line_observation(self.scope, {1: 1, 3: 0, 6: 1})
        self.assertEqual((ob["lines"], ob["covered_lines"]), (2, 1))
        self.assertAlmostEqual(ob["crap_line_proxy"], 4.125)
        self.assertIsNone(line_observation(self.scope, {6: 1}))


if __name__ == "__main__":
    unittest.main()
