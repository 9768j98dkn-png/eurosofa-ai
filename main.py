from __future__ import annotations

import base64
import io
import os
import sqlite3
import time
import uuid
import zipfile
from pathlib import Path
from html import escape

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
from openai import OpenAI

load_dotenv()

APP_NAME = "EUROSOFA AI Studio v0.2"
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
UPLOADS = DATA / "uploads"
OUTPUTS = DATA / "outputs"
DB = DATA / "studio.db"
UPLOADS.mkdir(parents=True, exist_ok=True)
OUTPUTS.mkdir(parents=True, exist_ok=True)

app = FastAPI(title=APP_NAME)

STYLES = {
    "elegant_minimalist": ("Elegancki", "an elegant minimalist contemporary living room with soft daylight, neutral walls, premium flooring and restrained decor"),
    "luxury_contemporary": ("Luksusowy", "a luxury contemporary living room with architectural lighting, premium stone and wood, refined decor and realistic daylight"),
    "warm_mediterranean": ("Śródziemnomorski", "a warm Mediterranean living room with limewashed walls, natural stone, linen textures and bright Greek daylight"),
    "bright_family": ("Rodzinny", "a bright welcoming family living room, practical but premium, natural daylight, subtle decor and realistic proportions"),
}

HTML = r"""<!doctype html>
<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>EUROSOFA AI Studio</title>
<style>
:root{--bg:#f4f0ea;--card:#fff;--ink:#171717;--muted:#6e6e6e;--line:#ddd5ca;--dark:#151515;--ok:#176b39;--bad:#a32323}
*{box-sizing:border-box}body{margin:0;font-family:Inter,system-ui,-apple-system,Segoe UI,Arial;background:var(--bg);color:var(--ink)}
header{background:var(--dark);color:#fff}.top{max-width:1220px;margin:auto;padding:18px 22px;display:flex;justify-content:space-between;align-items:center}.logo{font-weight:900;letter-spacing:.05em}.logo span{font-weight:400}.badge{font-size:11px;border:1px solid #555;padding:7px 10px;border-radius:99px}
main{max-width:1220px;margin:auto;padding:24px}.hero{padding:14px 0 24px}.hero h1{font-size:38px;margin:0 0 8px}.hero p{color:var(--muted);font-size:17px;margin:0}.grid{display:grid;grid-template-columns:390px 1fr;gap:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:20px;box-shadow:0 8px 25px rgba(0,0,0,.04)}h2{margin:0 0 16px}h3{margin:18px 0 10px}
label{display:block;font-size:12px;font-weight:800;margin:13px 0 6px}input,textarea,select{width:100%;border:1px solid var(--line);border-radius:10px;padding:11px;font:inherit}textarea{resize:vertical}.row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
button,.btn{display:inline-block;border:0;border-radius:10px;padding:11px 14px;background:#171717;color:#fff;font-weight:800;cursor:pointer;text-decoration:none}.primary{width:100%;margin-top:18px}.secondary{background:#eee8df;color:#171717}.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.notice{margin-top:12px;padding:12px;background:#f1ede6;border-radius:10px;color:#555}.ok{color:var(--ok)}.error{color:var(--bad)}
.source{background:#eee;border-radius:14px;overflow:hidden;min-height:280px;display:flex;align-items:center;justify-content:center}.source img{width:100%;max-height:460px;object-fit:contain}
.gallery{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.shot{border:1px solid var(--line);border-radius:14px;overflow:hidden;background:#faf9f7}.shot img{width:100%;aspect-ratio:1/1;object-fit:cover;display:block}.shot .meta{padding:11px}.shot strong{display:block}.shot small{color:var(--muted)}
.history{margin-top:18px}.projects{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.project{border:1px solid var(--line);border-radius:12px;padding:10px;display:flex;gap:10px;align-items:center}.project img{width:64px;height:64px;object-fit:cover;border-radius:8px}.project div{flex:1}.project small{display:block;color:var(--muted);margin-top:3px}
.spinner{display:inline-block;width:18px;height:18px;border:3px solid #ddd;border-top-color:#171717;border-radius:50%;animation:spin 1s linear infinite;vertical-align:middle;margin-right:8px}@keyframes spin{to{transform:rotate(360deg)}}
@media(max-width:900px){.grid{grid-template-columns:1fr}.projects{grid-template-columns:1fr}.gallery{grid-template-columns:1fr}.hero h1{font-size:29px}}
</style></head><body>
<header><div class="top"><div class="logo">EUROSOFA <span>AI STUDIO</span></div><div class="badge">v0.2 • IMAGE STUDIO</div></div></header>
<main><section class="hero"><h1>Profesjonalne zdjęcia mebli z AI</h1><p>Dodaj zdjęcie produktu i wygeneruj cztery gotowe aranżacje reklamowe.</p></section>
<div class="grid"><section class="card"><h2>Nowy projekt</h2>
<form action="/create" method="post" enctype="multipart/form-data">
<label>Zdjęcie produktu</label><input type="file" name="image" accept="image/*" required>
<label>Nazwa produktu</label><input name="product_name" placeholder="np. Vivra" required>
<div class="row"><div><label>Cena €</label><input name="price"></div><div><label>Stara cena €</label><input name="old_price"></div></div>
<label>Cechy produktu</label><textarea name="features" rows="4" placeholder="modułowy, wiele tkanin, wysoka jakość..."></textarea>
<button class="primary">Utwórz projekt</button></form>
<div class="notice">Po utworzeniu projektu kliknij „Generuj 4 obrazy AI”. Każde kliknięcie wykorzystuje płatne API OpenAI.</div></section>
<section class="card">{%PROJECT%}</section></div>
<section class="card history"><h2>Ostatnie projekty</h2><div class="projects">{%HISTORY%}</div></section></main>
<script>
async function generateSet(id){
 const status=document.getElementById('status'); const btn=document.getElementById('genbtn');
 btn.disabled=true; status.className='notice'; status.innerHTML='<span class="spinner"></span>Generuję 4 obrazy. To może potrwać kilka minut…';
 try{const r=await fetch('/images/'+id,{method:'POST'}); const d=await r.json(); if(!r.ok)throw new Error(d.detail||'Błąd'); location.reload();}
 catch(e){status.className='notice error';status.textContent='Błąd: '+e.message;btn.disabled=false;}
}
</script></body></html>"""


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS projects(
        id TEXT PRIMARY KEY, created_at INTEGER, product_name TEXT, price TEXT,
        old_price TEXT, features TEXT, script TEXT, source_image TEXT,
        status TEXT, error TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS generated_images(
        id TEXT PRIMARY KEY, project_id TEXT, created_at INTEGER, style_key TEXT,
        style_name TEXT, filename TEXT, FOREIGN KEY(project_id) REFERENCES projects(id)
    )""")
    c.commit()
    return c


def save_upload(file: UploadFile) -> str:
    ext = Path(file.filename or "image.jpg").suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise HTTPException(400, "Dozwolone: JPG, PNG, WEBP.")
    data = file.file.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(400, "Plik jest większy niż 20 MB.")
    name = uuid.uuid4().hex + ext
    (UPLOADS / name).write_bytes(data)
    return name


def greek_script(name: str, price: str, old_price: str, features: str) -> str:
    pts = [x.strip() for x in features.replace("\n", ",").split(",") if x.strip()]
    feature_text = ", ".join(pts[:3]) if pts else "άνεση, ποιότητα και σύγχρονο design"
    price_text = f" Από {old_price}€, τώρα {price}€." if price and old_price else (f" Τιμή: {price}€." if price else "")
    return f"Ανακαλύψτε τον {name} της EUROSOFA. Συνδυάζει {feature_text}.{price_text} Επισκεφθείτε μας για περισσότερες πληροφορίες."


def project_images(c, pid: str):
    return c.execute("SELECT * FROM generated_images WHERE project_id=? ORDER BY created_at, style_name", (pid,)).fetchall()


def render_project(p, imgs):
    if not p:
        return '<h2>AI Studio</h2><p>Utwórz projekt po lewej stronie.</p>'
    cards = "".join(
        f'''<div class="shot"><img src="/media/outputs/{escape(i['filename'])}"><div class="meta"><strong>{escape(i['style_name'])}</strong><small>Format 9:16</small><div class="actions"><a class="btn secondary" href="/download/image/{escape(i['id'])}">Pobierz</a></div></div></div>'''
        for i in imgs
    )
    gallery = f'<h3>Wygenerowane obrazy</h3><div class="gallery">{cards}</div><div class="actions"><a class="btn secondary" href="/download/all/{p["id"]}">Pobierz wszystkie ZIP</a></div>' if cards else ""
    return f'''
    <h2>{escape(p['product_name'])}</h2>
    <div class="source"><img src="/media/uploads/{escape(p['source_image'])}"></div>
    <label>Scenariusz po grecku</label><textarea rows="5" readonly>{escape(p['script'])}</textarea>
    <div class="actions"><button id="genbtn" onclick="generateSet('{p['id']}')">Generuj 4 obrazy AI</button><a class="btn secondary" href="/download/script/{p['id']}">Pobierz tekst</a></div>
    <div id="status" class="notice">Status: {escape(p['status'] or 'gotowy')}{(' — '+escape(p['error'])) if p['error'] else ''}</div>
    {gallery}
    '''


def render_history(rows):
    if not rows:
        return "<p>Brak projektów.</p>"
    return "".join(
        f'''<div class="project"><img src="/media/uploads/{escape(p['source_image'])}"><div><strong>{escape(p['product_name'])}</strong><small>{escape(p['status'] or 'gotowy')}</small></div><a class="btn secondary" href="/?project={p['id']}">Otwórz</a></div>'''
        for p in rows
    )


@app.get("/", response_class=HTMLResponse)
def home(project: str | None = None):
    c = conn()
    p = c.execute("SELECT * FROM projects WHERE id=?", (project,)).fetchone() if project else c.execute("SELECT * FROM projects ORDER BY created_at DESC LIMIT 1").fetchone()
    imgs = project_images(c, p["id"]) if p else []
    rows = c.execute("SELECT * FROM projects ORDER BY created_at DESC LIMIT 12").fetchall()
    c.close()
    return HTMLResponse(HTML.replace("{%PROJECT%}", render_project(p, imgs)).replace("{%HISTORY%}", render_history(rows)))


@app.post("/create")
def create(product_name: str = Form(...), price: str = Form(""), old_price: str = Form(""), features: str = Form(""), image: UploadFile = File(...)):
    pid = uuid.uuid4().hex
    source = save_upload(image)
    script = greek_script(product_name, price, old_price, features)
    c = conn()
    c.execute("INSERT INTO projects(id,created_at,product_name,price,old_price,features,script,source_image,status) VALUES(?,?,?,?,?,?,?,?,?)",
              (pid, int(time.time()), product_name, price, old_price, features, script, source, "project_ready"))
    c.commit(); c.close()
    return RedirectResponse(f"/?project={pid}", status_code=303)


@app.get("/media/{folder}/{name}")
def media(folder: str, name: str):
    if folder not in {"uploads", "outputs"}:
        raise HTTPException(404)
    path = (UPLOADS if folder == "uploads" else OUTPUTS) / name
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path)


def generate_one(client: OpenAI, source: Path, product_name: str, style_prompt: str) -> bytes:
    prompt = (
        f"Create a vertical 9:16 ultra-photorealistic premium furniture catalog image for EUROSOFA. "
        f"The uploaded image contains the exact product {product_name}. Preserve the product identity exactly: "
        f"same geometry, dimensions, upholstery color, fabric texture, stitching, seams, cushions, armrests, backrests, legs and proportions. "
        f"Do not redesign, recolor, simplify, add or remove any product element. Place the unchanged product naturally in {style_prompt}. "
        f"Correct perspective and scale, realistic contact shadows, professional interior photography, no people, no text, no logo, no watermark."
    )
    with source.open("rb") as fh:
        result = client.images.edit(model=os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1"), image=fh, prompt=prompt, size="1024x1536")
    item = result.data[0]
    if getattr(item, "b64_json", None):
        return base64.b64decode(item.b64_json)
    if getattr(item, "url", None):
        r = requests.get(item.url, timeout=180); r.raise_for_status(); return r.content
    raise RuntimeError("OpenAI nie zwróciło obrazu.")


@app.post("/images/{pid}")
def make_images(pid: str):
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        raise HTTPException(400, "Dodaj OPENAI_API_KEY w Render → Environment.")
    c = conn()
    p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p:
        c.close(); raise HTTPException(404, "Projekt nie istnieje.")
    try:
        client = OpenAI(api_key=key)
        created = []
        for style_key, (style_name, style_prompt) in STYLES.items():
            image_bytes = generate_one(client, UPLOADS / p["source_image"], p["product_name"], style_prompt)
            iid = uuid.uuid4().hex
            filename = iid + ".png"
            (OUTPUTS / filename).write_bytes(image_bytes)
            c.execute("INSERT INTO generated_images(id,project_id,created_at,style_key,style_name,filename) VALUES(?,?,?,?,?,?)",
                      (iid, pid, int(time.time()), style_key, style_name, filename))
            created.append(iid)
        c.execute("UPDATE projects SET status=?,error=NULL WHERE id=?", ("4_images_ready", pid))
        c.commit()
        return {"ok": True, "count": len(created)}
    except Exception as e:
        c.execute("UPDATE projects SET status=?,error=? WHERE id=?", ("error", str(e)[:1000], pid)); c.commit()
        raise HTTPException(500, str(e))
    finally:
        c.close()


@app.get("/download/image/{iid}")
def download_image(iid: str):
    c = conn(); i = c.execute("SELECT * FROM generated_images WHERE id=?", (iid,)).fetchone(); c.close()
    if not i:
        raise HTTPException(404)
    return FileResponse(OUTPUTS / i["filename"], filename=f"EUROSOFA_{i['style_name']}.png")


@app.get("/download/all/{pid}")
def download_all(pid: str):
    c = conn(); p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone(); imgs = project_images(c, pid); c.close()
    if not p or not imgs:
        raise HTTPException(404)
    zip_path = OUTPUTS / f"{pid}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for i in imgs:
            z.write(OUTPUTS / i["filename"], f"{p['product_name']}_{i['style_name']}.png")
        z.writestr(f"{p['product_name']}_opis_grecki.txt", p["script"])
    return FileResponse(zip_path, filename=f"{p['product_name']}_EUROSOFA_AI.zip")


@app.get("/download/script/{pid}")
def download_script(pid: str):
    c = conn(); p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone(); c.close()
    if not p:
        raise HTTPException(404)
    path = OUTPUTS / f"{pid}.txt"; path.write_text(p["script"], encoding="utf-8")
    return FileResponse(path, filename=f"{p['product_name']}_scenariusz.txt")
