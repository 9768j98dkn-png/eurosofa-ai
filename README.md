# EUROSOFA AI Studio — wersja uproszczona dla Render

Ta wersja ma tylko 4 pliki w katalogu głównym, dzięki czemu można je łatwo wgrać przez stronę GitHub bez problemów z folderami.

## Pliki do GitHub
- main.py
- requirements.txt
- render.yaml
- README.md

## Wdrożenie na Render
1. Wgraj cztery pliki do repozytorium `eurosofa-ai`.
2. W Render wybierz `New` → `Blueprint`.
3. Połącz repozytorium `eurosofa-ai`.
4. Render odczyta `render.yaml` i utworzy aplikację.
5. Po wdrożeniu dostaniesz adres `https://...onrender.com`.

## Klucze do prawdziwego AI
W Render → Environment dodaj:
- OPENAI_API_KEY
- HEYGEN_API_KEY
- HEYGEN_AVATAR_ID
- HEYGEN_VOICE_ID
- APP_URL (pełny adres aplikacji Render)

Bez kluczy działa:
- panel,
- upload produktu,
- zapis projektów,
- scenariusz po grecku,
- pobieranie zdjęcia i tekstu.

Z kluczem OpenAI działa generowanie obrazu.
Z kluczami HeyGen działa wysyłanie filmu z aktorem AI.
