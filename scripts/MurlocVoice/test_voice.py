import unittest, sys, json
from engines import SpokenChunks, claude_stream, build
from audio_route import choose_output
from router import route, strip_wake, strip_end, WAKE, norm, has_end, wake_candidate, wake_match

class VoiceTests(unittest.TestCase):
    def test_tts_language(self):
        from speech_lang import detect_language
        for text,lang in [('Voici la réponse à ta question sur le projet.', 'fr'),('I have checked the files and everything is working correctly.','en'),('Já verifiquei os ficheiros e está tudo a funcionar corretamente.','pt'),('Obrigado','pt'),('Thank you','en')]:
            self.assertEqual(detect_language(text),lang)
        self.assertEqual(detect_language('OK','pt'),'pt')
    def test_speech_segments(self):
        from speech_lang import speech_segments
        from speech import Whisper,FULL,BASE
        self.assertEqual(Whisper(FULL,8).language,'fr')
        self.assertEqual(Whisper(BASE,2).language,'fr')
        text="Voici la réponse à ta question. I have checked the files and everything is working. Já verifiquei os ficheiros e está tudo a funcionar corretamente."
        self.assertEqual([lang for lang,_ in speech_segments(text)],['fr','en','pt'])
    def test_mixed_technical_language(self):
        from speech_lang import detect_language,speech_segments
        examples=[
            ("Le backend utilise un thread pool.",'fr'),
            ("Je vais faire un commit et push sur GitHub.",'fr'),
            ("Belote, on est nul.",'fr'),
            ("O servidor funciona com um thread pool.",'pt'),
            ("The server uses a French language model.",'en'),
            ("You can check the server with PowerShell.",'en'),
            ("Explica como funciona o Python no meu computador.",'pt'),
        ]
        for text,lang in examples:
            self.assertEqual(detect_language(text),lang,text)
        self.assertEqual(speech_segments("Le backend utilise un thread pool. Everything is ready."),[('fr',"Le backend utilise un thread pool."),('en',"Everything is ready.")])
    def test_whisper_language_metadata(self):
        from speech import transcription_language,Whisper,FULL
        self.assertEqual(Whisper(FULL,8).language,'fr')
        for value,expected in [('french','fr'),('english','en'),('Portuguese','pt'),('pt','pt'),('unknown','fr'),(None,'fr')]:
            self.assertEqual(transcription_language(value),expected)
    def test_nemotron_incremental_stream(self):
        from nemotron_stt import Nemotron
        class Stream:
            def __init__(self):self.samples=0;self.ended=False
            def set_option(self,*args):pass
            def accept_waveform(self,rate,pcm):self.samples+=len(pcm)
            def input_finished(self):self.ended=True
        class Recognizer:
            def __init__(self):self.streams=[]
            def create_stream(self):
                stream=Stream();self.streams.append(stream);return stream
            def is_ready(self,stream):return False
            def get_result(self,stream):
                assert stream.ended
                return 'Bonjour'
        engine=Nemotron('models');rec=Recognizer();engine.rec=rec
        raw=bytes(64000)
        self.assertIsNone(engine.decode(1,raw[:32000],False))
        self.assertIsNone(engine.decode(1,raw[:48000],False))
        self.assertEqual(engine.decode(1,raw,True),'Bonjour')
        self.assertEqual(len(rec.streams),1)
        self.assertEqual(rec.streams[0].samples,48000)
        self.assertIsNone(engine.stream)
        engine.decode(2,raw[:32000],False)
        engine.decode(3,raw[:32000],False)
        self.assertEqual(len(rec.streams),3)
    def test_voice_process_tree(self):
        from gateway_common import process_tree
        rows={1:(0,'parent'),2:(1,'voice'),3:(2,'whisper'),4:(3,'child'),5:(1,'ai')}
        self.assertEqual(set(process_tree(2,rows)),{2,3,4})
    def test_recognized_request_states(self):
        from speech import recognized_request
        self.assertEqual(recognized_request('Bonjour ordinateur, quelle heure est-il ?', 'fallback'),('quelle heure est-il ?','request'))
        self.assertEqual(recognized_request('Bonjour ordinateur','fallback'),('','wake_only'))
        self.assertEqual(recognized_request('Ouvre le dossier','fallback'),('','unconfirmed'))
        self.assertEqual(recognized_request('',False),('','empty'))
        self.assertEqual(recognized_request('Bonjour ordinateur',True),('','wake_only'))
        self.assertEqual(recognized_request('Ouvre le dossier',False),('Ouvre le dossier','request'))
    def test_end(self):
        self.assertEqual(strip_end("Explique Python, fin Murloc."), "Explique Python")
        self.assertEqual(strip_end("Fin Murloc"), "")
        self.assertTrue(has_end("Fin Murloc"))
        self.assertTrue(WAKE.search(norm("Mureloc explique Python")))
        self.assertTrue(WAKE.search(norm("Murelac explique Python")))
        self.assertEqual(strip_end("Explique Python fin Mureloc."), "Explique Python")
        self.assertFalse(WAKE.search(norm("Fin Murloc")))
        self.assertFalse(WAKE.search(norm("Je parle de Murloc")))
        self.assertEqual(strip_end("Je parle de Murloc."), "Je parle de Murloc.")
        self.assertEqual(strip_wake("Hey Murloc, explique ceci, fin Murloc."), "explique ceci, fin Murloc.")
    def test_wake_natural(self):
        for phrase in ("Hey Murloc fais-moi une blague", "Et Mureloc, fais-moi une blague", "Hé Murlok fais-moi une blague", "Hey Murluc fais-moi une blague", "Hey Mur loc fais-moi une blague"):
            self.assertEqual(norm(strip_wake(phrase)), "fais moi une blague")
        for phrase in ("fais-moi une blague", "Fin Murloc", "J'ai entendu Murloc", "Hey raconte une blague"):
            self.assertIsNone(wake_match(phrase))
        self.assertTrue(wake_candidate("Hey Murlak fais-moi une blague"))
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
    def test_stream(self):
        chunks=[]
        parser=SpokenChunks(chunks.append)
        parser.add("Bonjour, voici une réponse. ")
        self.assertEqual(chunks,["Bonjour, voici une réponse."])
        parser.add("Voici la suite.")
        parser.flush()
        self.assertEqual(chunks,["Bonjour, voici une réponse.","Voici la suite."])
    def test_stream_first_clause(self):
        chunks=[]
        parser=SpokenChunks(chunks.append)
        parser.add("Voici une explication assez détaillée pour que tu comprennes le fonctionnement, puis nous pouvons examiner les différentes conséquences pratiques sans attendre la fin de cette phrase")
        self.assertTrue(chunks)
        self.assertTrue(chunks[0].endswith(","))
    def test_listening_mics(self):
        from speech import listening_mics
        names={1:"Realtek",2:"Jabra",3:"USB"}
        self.assertEqual(listening_mics(names,{1:9.9,2:9.1,3:7.0},10),("Realtek","Jabra"))
        self.assertEqual(listening_mics(names,{1:9.9},10,False),())
        self.assertEqual(listening_mics(names,{},10),())
    def test_echo_reference(self):
        import numpy as np
        from echo_cancel import PlaybackReference,MicEcho
        ref=PlaybackReference()
        signal=np.ones(1600,dtype=np.float32)*.1
        ref.put(signal,16000,1.0)
        self.assertIsNone(ref.get(0,1600))
        self.assertEqual(len(ref.get(1,1600)),1600)
        mic=MicEcho(ref,delay=0)
        raw=np.full(1600,1000,dtype=np.int16).tobytes()
        self.assertEqual(len(mic.process(raw,1)),len(raw))
        self.assertEqual(mic.process(raw,10),raw)
        ref.end(1.0)
        self.assertIsNone(ref.get(2,1600))
    def test_persistent_claude_protocol(self):
        from engines import ClaudeProcess,claude_stream
        script=(
            "import json,sys\\n"
            "for line in sys.stdin:\\n"
            " o=json.loads(line); assert o['type']=='user'\\n"
            " print(json.dumps({'type':'result','subtype':'success','session_id':'same','result':o['message']['content']}),flush=True)\\n"
        ).replace("\\n","\n")
        args=[sys.executable,"-u","-c",script]
        live=ClaudeProcess(args)
        try:
            a,sid,_=claude_stream(args,b"one",5,None,live=live)
            self.assertEqual((a,sid),("one","same"));live.sid=sid
            b,sid,_=claude_stream(args,b"two",5,None,live=live)
            self.assertEqual((b,sid),("two","same"))
        finally:live.close()
    def test_recover_followup(self):
        from speech import recover_followup
        self.assertEqual(recover_followup([(b'a',False)]*10),([],0))
        blocks=[(bytes([i]),i in (5,6)) for i in range(10)]
        self.assertEqual(recover_followup(blocks),([bytes([i]) for i in range(2,10)],3))
        kept,quiet=recover_followup([(b'v',True)]+[(b's',False)]*90)
        self.assertEqual((len(kept),quiet),(8,7))
    def test_adaptive_progressive(self):
        from speech import progressive_ready,merge_progressive
        self.assertFalse(progressive_ready(64000,0.2,0,2,0))
        self.assertTrue(progressive_ready(64000,1.2,0,2,0))
        self.assertFalse(progressive_ready(128000,4,64000,3,0))
        self.assertTrue(progressive_ready(224000,6,64000,3,0))
        raw=b'a'*96000
        full=raw+b'b'*32000
        calls=[]
        def decode(data):
            calls.append(data)
            return "fonctionnement de Python et donne un exemple"
        result=merge_progressive(raw,"Explique le fonctionnement de Python",full,decode)
        self.assertEqual(result,"Explique le fonctionnement de Python et donne un exemple")
        self.assertEqual(calls,[full[32000:]])
        calls.clear()
        self.assertEqual(merge_progressive(raw,"Texte",raw,decode),"Texte")
        self.assertEqual(calls,[])
    def test_progressive_overlap(self):
        from speech import join_overlapping_text
        self.assertEqual(join_overlapping_text("Bonjour ordinateur explique le fonctionnement de Python.", "fonctionnement de Python et donne un exemple."), "Bonjour ordinateur explique le fonctionnement de Python et donne un exemple.")
        self.assertEqual(join_overlapping_text("Explique le fonctionnement de Python et", "fonctionnement de Python et donne un exemple."), "Explique le fonctionnement de Python et donne un exemple.")
        self.assertIsNone(join_overlapping_text("Explique le fonctionnement de Python", "Raconte une blague"))
        self.assertIsNone(join_overlapping_text("Un seul mot", "mot différent"))
    def test_voice_activity(self):
        import webrtcvad
        from speech import speech_block
        self.assertFalse(speech_block(webrtcvad.Vad(3),bytes(3200)))
    def test_fallback_wake(self):
        from router import find_computer_wake
        self.assertEqual(find_computer_wake("bruit de fond. Bonjour ordinateur, raconte une blague"),(True,"raconte une blague"))
        self.assertEqual(find_computer_wake("Bonjour les amis"),(False,""))
    def test_stop_signal(self):
        import queue,threading
        from app import App
        from router import stop_match
        app=App.__new__(App);app.stop_audio=threading.Event();app.stop_serial=0;app.turn=None;app.events=queue.Queue()
        app.stop_everything()
        self.assertTrue(app.stop_audio.is_set())
        self.assertEqual(app.events.get_nowait(),("stop_all",1))
        self.assertTrue(stop_match("Stop ordinateur"))
        self.assertFalse(stop_match("Bonjour ordinateur"))
    def test_router_unknown_quota(self):
        from quotas import pick
        c={'provider':'claude','model':'sonnet','id':'recent'}
        values={'claude':{},'codex':{'short':98,'week':20},'agy':{'week':0}}
        self.assertEqual(pick(c,values.get)['provider'],'codex')
        self.assertIsNone(pick(c,lambda p:{}))
        values['claude']={'short':65,'week':2}
        choice=pick(c,values.get)
        self.assertEqual((choice['provider'],choice['id']),('codex',None))
        self.assertEqual(pick(dict(c,explicit=True),values.get)['provider'],'claude')
    def test_quota_parsing(self):
        from quotas import parse_claude,parse_codex,parse_agy,pick,low
        from router import quota_request
        raw=json.dumps({"type":"result","result":"Current session: 63% used\\nCurrent week (all models): 88% used"}).replace("\\\\n","\\n")
        self.assertEqual(parse_claude(raw),{"short":37.0,"week":12.0})
        self.assertTrue(parse_codex({"error":{"message":"401 token_revoked"}})["unavailable"])
        self.assertEqual(parse_codex({"result":{"rateLimitsByLimitId":{"codex":{"primary":{"usedPercent":90,"windowDurationMins":300},"secondary":{"usedPercent":95,"windowDurationMins":10080}}}}}),{"short":10.0,"week":5.0})
        self.assertEqual(parse_agy("Gemini Models\\tWeekly Limit Remaining\\t0%\\nGemini Models\\tFive Hour Limit Remaining\\tdisabled\\nClaude and GPT models\\tWeekly Limit Remaining\\t50%".replace("\\t","\t").replace("\\n","\n")),{"week":0,"short_disabled":True})
        self.assertFalse(low({"short":10,"week":5}))
        c={"provider":"claude","model":"sonnet","id":"previous"}
        self.assertEqual(pick(c,lambda p:{"claude":{"short":9},"codex":{"unavailable":True},"agy":{"week":50}}[p])["provider"],"agy")
        self.assertIsNone(pick(c,lambda p:{"week":0}))
        self.assertEqual(pick(dict(c,explicit=True),lambda p:{"week":0})["provider"],"claude")
        self.assertEqual(quota_request("Quels sont mes quotas ?"),(True,None))
        self.assertEqual(quota_request("Combien de quota il reste à Claude ?"),(True,"claude"))
    def test_computer_wake(self):
        from router import split_computer_wake
        self.assertEqual(split_computer_wake("Bonjour ordinateur, fais-moi une blague."),(True,"fais-moi une blague."))
        self.assertEqual(split_computer_wake("Bonjour ordinateur."),(True,""))
        self.assertEqual(split_computer_wake("Je parle de mon ordinateur."),(False,"Je parle de mon ordinateur."))
    def test_voice_context(self):
        for provider in ("claude","codex","agy"):
            args,data,_=build({"provider":provider},"une blague")
            text=data.decode() if data else args[-1]
            self.assertIn("transcription automatique",text)
            self.assertIn("la plus plausible",text)
            self.assertIn("pas totalement sûr",text)
            self.assertIn("action risquée",text)
            self.assertIn("une blague",text)
            args,data,_=build({"provider":provider},"une blague",voice_input=False)
            text=data.decode() if data else args[-1]
            self.assertNotIn("transcription automatique",text)
    def test_claude_protocol(self):
        events=[
            {"type":"stream_event","event":{"type":"message_start"}},
            {"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"thinking_delta","thinking":"secret"}}},
            {"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"text_delta","text":"Voici la réponse. "}}},
            {"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"text_delta","text":"C'est terminé."}}},
            {"type":"stream_event","event":{"type":"message_stop"}},
            {"type":"result","subtype":"success","result":"Voici la réponse. C'est terminé.","session_id":"local-test"}]
        # Write JSONL explicitly rather than using a real account.
        script="import sys; sys.stdin.buffer.read(); print("+repr("\n".join(json.dumps(e) for e in events))+")"
        chunks=[]
        text,sid,spoken=claude_stream([sys.executable,"-u","-c",script],b"test",10,chunks.append)
        self.assertEqual(sid,"local-test")
        self.assertTrue(spoken)
        self.assertEqual(chunks,["Voici la réponse.","C'est terminé."])
        self.assertEqual(text,"Voici la réponse. C'est terminé.")
        args,_,_=build({"provider":"claude","model":"sonnet"},"test")
        self.assertIn("--include-partial-messages",args)
if __name__ == "__main__":
    unittest.main()
