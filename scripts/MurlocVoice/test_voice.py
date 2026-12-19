import unittest
from audio_route import choose_output
from router import route, strip_wake, strip_end, WAKE, norm, has_end

class VoiceTests(unittest.TestCase):
    def test_end(self):
        self.assertEqual(strip_end("Explique Python, fin Murloc."), "Explique Python")
        self.assertEqual(strip_end("Fin Murloc"), "")
        self.assertTrue(has_end("Fin Murloc"))
        self.assertTrue(WAKE.search(norm("Mureloc explique Python")))
        self.assertEqual(strip_end("Explique Python fin Mureloc."), "Explique Python")
        self.assertFalse(WAKE.search(norm("Fin Murloc")))
        self.assertFalse(WAKE.search(norm("Je parle de Murloc")))
        self.assertEqual(strip_end("Je parle de Murloc."), "Je parle de Murloc.")
        self.assertEqual(strip_wake("Hey Murloc, explique ceci, fin Murloc."), "explique ceci, fin Murloc.")
    def test_audio(self):
        outputs = {8:"Speakers/Headphones (Realtek(R) Audio)", 12:"Headset (Jabra Evolve 75 SE)", 13:"Headphones (Jabra Evolve 75 SE)", 14:"Headset (iPhone de test)"}
        self.assertEqual(choose_output("Microphone Array (Realtek(R) Audio)", outputs), 8)
        self.assertEqual(choose_output("Headset (Jabra Evolve 75 SE)", outputs), 12)
        self.assertEqual(choose_output("Microphone (iPhone de test)", outputs), 14)
        self.assertIsNone(choose_output("Microphone USB inconnu", outputs))
        self.assertEqual(choose_output("USB inconnu", outputs, {"USB":"Realtek"}), 8)
    def test_routes(self):
        self.assertEqual(route("Demande à Claude Opus en effort max 2 de créer un jeu")["effort"], "max")
        self.assertEqual(route("Demande à ChatGPT en effort max de tester")["provider"], "codex")
        self.assertEqual(route("Demande à Google")["text"], "")
if __name__ == "__main__":
    unittest.main()
