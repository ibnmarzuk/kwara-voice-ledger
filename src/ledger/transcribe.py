"""Speech-to-text for Telegram voice notes. Provider chosen by environment.
Currently: OpenAI Whisper (OPENAI_API_KEY). Set STT_LANGUAGE to a code like 'yo' or 'en' to hint the language."""
import json, os, urllib.request, uuid

def whisper(api_key: str, language: str | None = None):
    def run(audio: bytes) -> str:
        boundary = uuid.uuid4().hex
        fields = {"model": "whisper-1", **({"language": language} if language else {})}
        body = b"".join(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
            for k, v in fields.items())
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="voice.ogg"\r\n'
                 "Content-Type: audio/ogg\r\n\r\n").encode() + audio + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request("https://api.openai.com/v1/audio/transcriptions", data=body, headers={
            "Authorization": f"Bearer {api_key}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r).get("text", "").strip()
    return run

def from_env():
    key = os.environ.get("OPENAI_API_KEY")
    return whisper(key, os.environ.get("STT_LANGUAGE") or None) if key else None
