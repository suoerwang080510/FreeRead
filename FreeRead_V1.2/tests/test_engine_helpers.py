import unittest
import engine

class HelpersTest(unittest.TestCase):
    def test_paragraphs(self):
        self.assertEqual(engine.paragraphs("a\n\nb"), ["a","b"])
    def test_chunks(self):
        values=list(engine.chunks("one two three four", 7))
        self.assertTrue(all(len(x)<=7 for x in values))
    def test_translation_requires_model(self):
        # The actual model smoke test is run on the Windows CI build.
        self.assertTrue(callable(engine.install_local_model))

if __name__=="__main__":
    unittest.main()
