import io
import os
import requests
from flask import Flask, request, jsonify, send_file, render_template_string
from openai import OpenAI

app = Flask(__name__)

client = OpenAI(api_key=os.environ["OPENAI_KEY"])
ELEVEN_KEY = os.environ["ELEVEN_KEY"]
VOICE_ID = os.environ["VOICE_ID"]
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")

PAGE = """
<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>مترجم صوتي</title>
<style>
  body { font-family: sans-serif; max-width: 480px; margin: 0 auto; padding: 16px; background:#f5f5f5; }
  h2 { margin-top: 28px; }
  input, textarea, button { width: 100%; box-sizing: border-box; font-size: 17px; padding: 12px; margin-top: 8px; border-radius: 10px; border: 1px solid #ccc; }
  button { background: #1a73e8; color: #fff; border: none; }
  .box { background: #fff; padding: 12px; border-radius: 10px; margin-top: 10px; white-space: pre-wrap; }
</style>
</head>
<body>
<h1>مترجم صوتي</h1>
<input id="pw" type="password" placeholder="كلمة السر">

<h2>1) ترجمة رسالة صوتية</h2>
<input id="file" type="file" accept="audio/*">
<button onclick="translate()">ترجم</button>
<div id="orig" class="box" style="display:none"></div>
<div id="trans" class="box" style="display:none"></div>

<h2>2) ردّ بصوتك</h2>
<textarea id="txt" rows="4" placeholder="اكتب ردك هنا"></textarea>
<button onclick="speak()">حوّله لصوتي</button>
<audio id="player" controls style="width:100%;margin-top:10px;display:none"></audio>
<a id="dl" style="display:none" download="reply.mp3"><button>تنزيل الملف</button></a>

<script>
async function translate() {
  const f = document.getElementById('file').files[0];
  if (!f) { alert('اختار ملف صوتي'); return; }
  const fd = new FormData();
  fd.append('audio', f);
  fd.append('pw', document.getElementById('pw').value);
  const r = await fetch('/translate', { method: 'POST', body: fd });
  const d = await r.json();
  const o = document.getElementById('orig');
  const t = document.getElementById('trans');
  o.style.display = t.style.display = 'block';
  o.textContent = 'الأصل:\\n' + (d.original || d.error);
  t.textContent = 'الترجمة:\\n' + (d.translation || '');
}

async function speak() {
  const text = document.getElementById('txt').value;
  const r = await fetch('/speak', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: text, pw: document.getElementById('pw').value })
  });
  if (!r.ok) { alert('حصلت مشكلة'); return; }
  const blob = await r.blob();
  const url = URL.createObjectURL(blob);
  const p = document.getElementById('player');
  p.src = url; p.style.display = 'block'; p.play();
  const dl = document.getElementById('dl');
  dl.href = url; dl.style.display = 'block';
}
</script>
</body>
</html>
"""


def ok(pw):
    return APP_PASSWORD == "" or pw == APP_PASSWORD


@app.route("/")
def home():
    return render_template_string(PAGE)


@app.route("/translate", methods=["POST"])
def translate():
    if not ok(request.form.get("pw", "")):
        return jsonify(error="كلمة السر غلط"), 403
    f = request.files["audio"]
    data = io.BytesIO(f.read())
    data.name = f.filename or "voice.ogg"
    text = client.audio.transcriptions.create(
        model="whisper-1", file=data
    ).text
    tr = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system",
             "content": "ترجم النص التالي للعربي بشكل طبيعي وبسيط. رجّع الترجمة بس."},
            {"role": "user", "content": text},
        ],
    ).choices[0].message.content
    return jsonify(original=text, translation=tr)


@app.route("/speak", methods=["POST"])
def speak():
    body = request.get_json()
    if not ok(body.get("pw", "")):
        return "كلمة السر غلط", 403
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}",
        headers={"xi-api-key": ELEVEN_KEY, "Content-Type": "application/json"},
        json={"text": body["text"], "model_id": "eleven_multilingual_v2"},
        timeout=120,
    )
    if r.status_code != 200:
        return "خطأ في توليد الصوت", 500
    return send_file(io.BytesIO(r.content), mimetype="audio/mpeg"
