# EUROSOFA AI Studio v0.2

Nowości:
- 4 aranżacje AI z jednego zdjęcia produktu,
- galeria wyników,
- pobieranie pojedynczych obrazów,
- pobieranie kompletu jako ZIP,
- pasek stanu podczas generowania,
- mocniejsze instrukcje zachowania wyglądu mebla.

## Render
W `Environment` dodaj:
- `OPENAI_API_KEY` — klucz z OpenAI Platform,
- `OPENAI_IMAGE_MODEL` — opcjonalnie, domyślnie `gpt-image-1`.

Build command:
`pip install -r requirements.txt`

Start command:
`uvicorn main:app --host 0.0.0.0 --port $PORT`

Uwaga: darmowy dysk Render jest nietrwały. Po restarcie lub ponownym wdrożeniu projekty i obrazy mogą zniknąć. W kolejnej wersji należy podłączyć trwały storage.
