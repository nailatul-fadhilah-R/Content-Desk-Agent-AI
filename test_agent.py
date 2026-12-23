"""Offline tests with a fake model and fake Wikipedia: python -m unittest -v"""
import tempfile, unittest
import agent

SOURCES = [{"title": "Kit", "url": "x", "text": "The cold brew tea kit includes a 1 liter bottle and 10 sachets."}]


def fake_llm(prompt, schema=None):
    if schema:
        p = schema["properties"]
        if "queries" in p:
            return {"angle": "calm", "blog_title": "Slow tea", "queries": ["a", "b", "c"]}
        return {"posts": ["Take a calm break."] * 3} if "posts" in p else {"unsupported": []}
    return "Enjoy a quiet moment. The cold brew tea kit includes 10 sachets [S1]."


class Tests(unittest.TestCase):
    def test_checker(self):
        check = lambda t: agent.check_citations(t, SOURCES)
        self.assertEqual(check("The cold brew tea kit includes 10 sachets. [S1]"), [])
        self.assertTrue(check("Tea boosts focus."))
        self.assertTrue(check("The tea kit includes 99 sachets [S1]."))
        self.assertTrue(check("The tea kit includes sachets [S9]."))

    def test_pipeline_catches_planted_claim(self):
        agent.llm_generate = fake_llm
        agent.wikipedia_search = lambda query: [{"title": "Tea", "url": "u", "text": "Tea is a drink."}]
        with tempfile.TemporaryDirectory() as d:
            run = agent.Run("t", d)
            s = agent.run_pipeline(run, "cold brew tea", audit=True)
            self.assertEqual(s["status"], "done", s["error"])
            self.assertTrue(any("87%" in c["sentence"] for c in s["catches"]))
            self.assertNotIn("87%", s["pack"]["blog"])
            self.assertEqual(len(s["pack"]), 5)
            self.assertEqual(len((run.dir / "tool_calls.jsonl").read_text().splitlines()), len(s["logs"]))


if __name__ == "__main__":
    unittest.main()
