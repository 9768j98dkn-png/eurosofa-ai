
from __future__ import annotations
import base64
import os
import sqlite3
import time
import uuid
from pathlib import Path

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
from openai import OpenAI

load_dotenv()

APP_NAME = "EUROSOFA AI Studio"
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
UPLOADS = DATA / "uploads"
OUTPUTS = DATA / "outputs"
DB = DATA / "studio.db"
UPLOADS.mkdir(parents=True, exist_ok=True)
OUTPUTS.mkdir(parents=True, exist_ok=True)

app = FastAPI(title=APP_NAME)

HTML = r"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EUROSOFA AI Studio</title>
<style>
:root{--bg:#f4f0ea;--card:#fff;--ink:#161616;--muted:#6b6b6b;--line:#ddd5ca;--dark:#151515}
*{box-sizing:border-box}body{margin:0;font-family:Inter,system-ui,-apple-system,Segoe UI,Arial;background:var(--bg);color:var(--ink)}
header{background:var(--dark);color:white}.top{max-width:1180px;margin:auto;padding:18px 22px;display:flex;justify-content:space-between;align-items:center}
.logo{font-weight:900;letter-spacing:.05em}.logo span{font-weight:400}.badge{font-size:11px;border:1px solid #555;padding:7px 10px;border-radius:99px}
main{max-width:1180px;margin:auto;padding:24px}.hero{padding:15px 0 25px}.hero h1{font-size:38px;margin:0 0 8px}.hero p{color:var(--muted);font-size:17px}
.grid{display:grid;grid-template-columns:390px 1fr;gap:18px}.card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:20px;box-shadow:0 8px 25px rgba(0,0,0,.04)}
label{display:block;font-size:12px;font-weight:800;margin:13px 0 6px}input,textarea,select{width:100%;border:1px solid var(--line);border-radius:10px;padding:11px;font:inherit}
textarea{resize:vertical}.row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
button,.btn{display:inline-block;border:0;border-radius:10px;padding:11px 14px;background:#171717;color:#fff;font-weight:800;cursor:pointer;text-decoration:none}
.primary{width:100%;margin-top:18px}.secondary{background:#eee8df;color:#171717}.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.preview{background:#eee;border-radius:14px;overflow:hidden;min-height:340px;display:flex;align-items:center;justify-content:center}.preview img{width:100%;max-height:560px;object-fit:contain}
.notice{margin-top:12px;padding:12px;background:#f1ede6;border-radius:10px;color:#555}.ok{color:#176b39}.error{color:#a32323}
.history{margin-top:18px}.projects{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.project{border:1px solid var(--line);border-radius:12px;padding:10px;display:flex;gap:10px;align-items:center}
.project img{width:64px;height:64px;object-fit:cover;border-radius:8px}.project div{flex:1}.project small{display:block;color:var(--muted);margin-top:3px}
.hidden{display:none!important}
@media(max-width:850px){.grid{grid-template-columns:1fr}.projects{grid-template-columns:1fr}.hero h1{font-size:29px}}
</style>
</head>
<body>
<header><div class="top"><div class="logo">EUROSOFA <span>AI STUDIO</span></div><div class="badge">WEB APP</div></div></header>
<main>
<section class="hero"><h1>Reklamy mebli z AI</h1><p>Dodaj zdjęcie produktu, przygotuj grecki scenariusz, obraz reklamowy i film z aktorem AI.</p></section>
<div class="grid">
<section class="card">
<h2>Nowy projekt</h2>
<form action="/create" method="post" enctype="multipart/form-data">
<label>Zdjęcie produktu</label><input type="file" name="image" accept="image/*" required>
<label>Nazwa produktu</label><input name="product_name" placeholder="np. Vivra" required>
<div class="row"><div><label>Cena €</label><input name="price"></div><div><label>Stara cena €</label><input name="old_price"></div></div>
<label>Cechy produktu</label><textarea name="features" rows="4" placeholder="modułowy, wiele tkanin, wysoka jakość..."></textarea>
<div class="row"><div><label>Długość filmu</label><select name="duration"><option value="15">15 s</option><option value="20" selected>20 s</option><option value="30">30 s</option></select></div>
<div><label>Styl wnętrza</label><select name="room_style"><option value="elegant minimalist">Elegancki</option><option value="warm mediterranean">Śródziemnomorski</option><option value="luxury contemporary">Luksusowy</option><option value="bright family">Rodzinny</option></select></div></div>
<button class="primary">Utwórz projekt</button>
</form>
<div class="notice">Bez kluczy API aplikacja tworzy projekt i grecki scenariusz. Po dodaniu kluczy uruchamia prawdziwe obrazy i filmy.</div>
</section>

<section class="card">
{%PROJECT%}
</section>
</div>

<section class="card history">
<h2>Ostatnie projekty</h2>
<div class="projects">{%HISTORY%}</div>
</section>
</main>
<script>
async function generateImage(id){
 const status=document.getElementById("status");status.textContent="Generowanie obrazu…";
 const r=await fetch("/image/"+id,{method:"POST"});const d=await r.json();
 if(!r.ok){status.textContent="Błąd: "+(d.detail||"");status.className="notice error";return}
 location.reload();
}
async function generateVideo(id){
 const status=document.getElementById("status");status.textContent="Wysyłanie filmu do generatora aktora AI…";
 const r=await fetch("/video/"+id,{method:"POST"});const d=await r.json();
 if(!r.ok){status.textContent="Błąd: "+(d.detail||"");status.className="notice error";return}
 status.textContent=d.message||"Film jest generowany.";status.className="notice ok";
 if(d.job_id){setTimeout(()=>location.reload(),8000)}
}
</script>
</body></html>"""

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS projects(
        id TEXT PRIMARY KEY, created_at INTEGER, product_name TEXT, price TEXT,
        old_price TEXT, features TEXT, duration INTEGER, room_style TEXT,
        script TEXT, source_image TEXT, generated_image TEXT,
        video_url TEXT, video_job_id TEXT, status TEXT, error TEXT
    )""")
    c.commit()
    return c

def save_upload(file: UploadFile) -> str:
    ext = Path(file.filename or "image.jpg").suffix.lower()
    if ext not in {".jpg",".jpeg",".png",".webp"}:
        raise HTTPException(400, "Dozwolone: JPG, PNG, WEBP.")
    name = uuid.uuid4().hex + ext
    target = UPLOADS / name
    target.write_bytes(file.file.read())
    return name

def greek_script(name, price, old_price, features, duration):
    pts = [x.strip() for x in features.replace("\n",",").split(",") if x.strip()]
    feature_text = ", ".join(pts[:3]) if pts else "άνεση, ποιότητα και σύγχρονο design"
    price_text = ""
    if price and old_price:
        price_text = f" Από {old_price} ευρώ, τώρα μόνο {price} ευρώ."
    elif price:
        price_text = f" Τιμή: {price} ευρώ."
    if int(duration) <= 15:
        return f"Ανακαλύψτε τον {name} της EUROSOFA. Συνδυάζει {feature_text}.{price_text} Επισκεφθείτε μας σήμερα."
    return f"""Ανακαλύψτε τον {name} της EUROSOFA, μια ξεχωριστή πρόταση που συνδυάζει {feature_text}.
Σχεδιάστηκε για να προσφέρει καθημερινή άνεση και να αναβαθμίσει την αισθητική του σαλονιού σας.{price_text}
Ελάτε σε ένα από τα καταστήματα EUROSOFA για να τον δείτε από κοντά και να επιλέξετε το ύφασμα και τη διάσταση που ταιριάζουν στον χώρο σας."""

def render_project(p):
    if not p:
        return '<h2>Studio</h2><p>Utwórz projekt po lewej stronie.</p>'
    img = p["generated_image"] or p["source_image"]
    img_url = f"/media/{'outputs' if p['generated_image'] else 'uploads'}/{img}"
    video = f'<a class="btn" href="{p["video_url"]}" target="_blank">Otwórz film MP4</a>' if p["video_url"] else ""
    return f"""
    <h2>{p["product_name"]}</h2>
    <div class="preview"><img src="{img_url}"></div>
    <label>Scenariusz po grecku</label>
    <textarea rows="8" readonly>{p["script"]}</textarea>
    <div class="actions">
      <button onclick="generateImage('{p["id"]}')">Generuj obraz AI</button>
      <button onclick="generateVideo('{p["id"]}')">Generuj film z aktorem</button>
      <a class="btn secondary" href="/download/script/{p["id"]}">Pobierz tekst</a>
      <a class="btn secondary" href="/download/image/{p["id"]}">Pobierz obraz</a>
      {video}
    </div>
    <div id="status" class="notice">Status: {p["status"] or "gotowy"}{(" — "+p["error"]) if p["error"] else ""}</div>
    """

def render_history(rows):
    if not rows:
        return "<p>Brak projektów.</p>"
    out = []
    for p in rows:
        img = p["generated_image"] or p["source_image"]
        folder = "outputs" if p["generated_image"] else "uploads"
        out.append(f"""<div class="project">
        <img src="/media/{folder}/{img}">
        <div><strong>{p["product_name"]}</strong><small>{p["status"] or "gotowy"}</small></div>
        <a class="btn secondary" href="/?project={p["id"]}">Otwórz</a>
        </div>""")
    return "".join(out)

@app.get("/", response_class=HTMLResponse)
def home(project: str | None = None):
    c = conn()
    p = c.execute("SELECT * FROM projects WHERE id=?", (project,)).fetchone() if project else c.execute("SELECT * FROM projects ORDER BY created_at DESC LIMIT 1").fetchone()
    rows = c.execute("SELECT * FROM projects ORDER BY created_at DESC LIMIT 12").fetchall()
    c.close()
    page = HTML.replace("{%PROJECT%}", render_project(p)).replace("{%HISTORY%}", render_history(rows))
    return HTMLResponse(page)

@app.post("/create")
def create(
    product_name: str = Form(...),
    price: str = Form(""),
    old_price: str = Form(""),
    features: str = Form(""),
    duration: int = Form(20),
    room_style: str = Form("elegant minimalist"),
    image: UploadFile = File(...)
):
    pid = uuid.uuid4().hex
    source = save_upload(image)
    script = greek_script(product_name, price, old_price, features, duration)
    c = conn()
    c.execute("""INSERT INTO projects(id,created_at,product_name,price,old_price,features,duration,room_style,script,source_image,status)
                 VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
              (pid,int(time.time()),product_name,price,old_price,features,duration,room_style,script,source,"project_ready"))
    c.commit(); c.close()
    return RedirectResponse(f"/?project={pid}", status_code=303)

@app.get("/media/{folder}/{name}")
def media(folder: str, name: str):
    if folder not in {"uploads","outputs"}:
        raise HTTPException(404)
    path = (UPLOADS if folder=="uploads" else OUTPUTS) / name
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path)

@app.post("/image/{pid}")
def make_image(pid: str):
    key = os.getenv("OPENAI_API_KEY","").strip()
    if not key:
        raise HTTPException(400, "Najpierw dodaj OPENAI_API_KEY w Render → Environment.")
    c = conn()
    p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p:
        c.close(); raise HTTPException(404)
    try:
        client = OpenAI(api_key=key)
        prompt = (
            f"Create a vertical 9:16 photorealistic premium furniture advertisement for EUROSOFA. "
            f"Use the uploaded photo of {p['product_name']} as the exact product reference. "
            f"Preserve exact geometry, fabric, color, seams, cushions, proportions and legs. "
            f"Place it naturally in a {p['room_style']} contemporary living room. "
            f"No text, no logo, no people. Professional interior photography."
        )
        with (UPLOADS/p["source_image"]).open("rb") as fh:
            result = client.images.edit(
                model=os.getenv("OPENAI_IMAGE_MODEL","gpt-image-1"),
                image=fh,
                prompt=prompt,
                size="1024x1536"
            )
        item = result.data[0]
        out_name = uuid.uuid4().hex + ".png"
        out = OUTPUTS / out_name
        if getattr(item, "b64_json", None):
            out.write_bytes(base64.b64decode(item.b64_json))
        elif getattr(item, "url", None):
            r = requests.get(item.url, timeout=120); r.raise_for_status(); out.write_bytes(r.content)
        else:
            raise RuntimeError("Brak obrazu w odpowiedzi.")
        c.execute("UPDATE projects SET generated_image=?,status=?,error=NULL WHERE id=?", (out_name,"image_ready",pid))
        c.commit()
        return {"ok":True}
    except Exception as e:
        c.execute("UPDATE projects SET status=?,error=? WHERE id=?", ("error",str(e),pid)); c.commit()
        raise HTTPException(500, str(e))
    finally:
        c.close()

@app.post("/video/{pid}")
def make_video(pid: str):
    key = os.getenv("HEYGEN_API_KEY","").strip()
    avatar = os.getenv("HEYGEN_AVATAR_ID","").strip()
    voice = os.getenv("HEYGEN_VOICE_ID","").strip()
    app_url = os.getenv("APP_URL","").rstrip("/")
    if not key or not avatar or not voice:
        raise HTTPException(400, "Dodaj HEYGEN_API_KEY, HEYGEN_AVATAR_ID i HEYGEN_VOICE_ID w Render → Environment.")
    if not app_url.startswith("https://"):
        raise HTTPException(400, "Dodaj APP_URL, np. https://eurosofa-ai.onrender.com")
    c = conn()
    p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p:
        c.close(); raise HTTPException(404)
    folder = "outputs" if p["generated_image"] else "uploads"
    name = p["generated_image"] or p["source_image"]
    background = f"{app_url}/media/{folder}/{name}"
    payload = {
        "video_inputs":[{
            "character":{"type":"avatar","avatar_id":avatar,"avatar_style":"normal"},
            "voice":{"type":"text","input_text":p["script"],"voice_id":voice},
            "background":{"type":"image","url":background}
        }],
        "dimension":{"width":1080,"height":1920},
        "aspect_ratio":"9:16",
        "test": os.getenv("HEYGEN_TEST_MODE","true").lower()=="true"
    }
    try:
        r = requests.post("https://api.heygen.com/v2/video/generate",
                          headers={"X-Api-Key":key,"Content-Type":"application/json"},
                          json=payload, timeout=60)
        r.raise_for_status()
        job = (r.json().get("data") or {}).get("video_id")
        if not job:
            raise RuntimeError("HeyGen nie zwrócił video_id.")
        c.execute("UPDATE projects SET video_job_id=?,status=?,error=NULL WHERE id=?", (job,"video_processing",pid))
        c.commit()
        return {"job_id":job,"message":"Film został wysłany do HeyGen. Generowanie może potrwać kilka minut."}
    except Exception as e:
        c.execute("UPDATE projects SET status=?,error=? WHERE id=?", ("error",str(e),pid)); c.commit()
        raise HTTPException(500, str(e))
    finally:
        c.close()

@app.get("/download/script/{pid}")
def download_script(pid: str):
    c=conn(); p=c.execute("SELECT * FROM projects WHERE id=?",(pid,)).fetchone(); c.close()
    if not p: raise HTTPException(404)
    path=OUTPUTS/f"{pid}.txt"; path.write_text(p["script"],encoding="utf-8")
    return FileResponse(path,filename=f"{p['product_name']}_scenariusz.txt")

@app.get("/download/image/{pid}")
def download_image(pid: str):
    c=conn(); p=c.execute("SELECT * FROM projects WHERE id=?",(pid,)).fetchone(); c.close()
    if not p: raise HTTPException(404)
    folder = OUTPUTS if p["generated_image"] else UPLOADS
    name = p["generated_image"] or p["source_image"]
    return FileResponse(folder/name,filename=f"{p['product_name']}_EUROSOFA{Path(name).suffix}")
