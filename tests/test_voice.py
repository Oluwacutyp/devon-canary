import os,sys,base64
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DEVON_HOME","/tmp/devon-test-home-voice.json")
import app
def test_multipart_whisper_shape():
    body,ctype=app._multipart({"model":"whisper-large-v3-turbo","response_format":"json"},
        "voice.webm","audio/webm",b"FAKEAUDIO")
    assert b"whisper-large-v3-turbo" in body and b"FAKEAUDIO" in body
    assert b'filename="voice.webm"' in body and "multipart/form-data" in ctype
def test_spoken_text_clean():
    s=app.spoken_text("**Plan** ready https://x.y/z\n- step one\nReceipt #abc123")
    assert "**" not in s and "http" not in s and "Receipt" not in s and "Plan ready" in s
def test_voice_chat_transcribes_then_chats(monkeypatch):
    monkeypatch.setattr(app,"transcribe",lambda a,m="audio/webm":"what do you know about me?")
    out=app.voice_chat(base64.b64encode(b"x"*2000).decode(),"audio/webm","voice-test","","v1")
    assert out["transcript"]=="what do you know about me?"
    assert out["reply"] and out["voice"]["stt"].startswith("groq-whisper")
    assert out["spoken"]
def test_voice_rejects_tiny_and_non_audio():
    for b64,mime in [(base64.b64encode(b"x").decode(),"audio/webm"),
                     (base64.b64encode(b"x"*2000).decode(),"text/plain")]:
        try:
            app.voice_chat(b64,mime,"s","",""); assert False
        except ValueError: pass
def test_ui_voice_and_call():
    for needle in ["MediaRecorder","speechSynthesis","/api/voice","startCall",
                   "SpeechRecognition","🎙","📞"]:
        assert needle in app.HTML, needle
