# Terra — Markdown to DOCX Converter

Convert AI chat markdown to Word documents with native OMML equations, syntax-highlighted code blocks, and preserved formatting.

Built for Gemini, Claude, and any AI assistant output. Paste markdown → get a `.docx`.

## Features

- **Native OMML equations** — LaTeX `$$...$$` and `$...$` math converts to native Word equations (not images or fallback). Handles unclosed `$$` gracefully.
- **Syntax-highlighted code** — Fenced code blocks render with Pygments syntax highlighting in Word.
- **Tables, headings, lists** — Full markdown-it parsing.
- **Chat-style UI** — Web interface with conversation history and one-click download.
- **FastAPI backend** — Single POST endpoint for programmatic use.

## Quick Start

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python main.py
```

Open http://localhost:8888. Paste markdown, press Enter, download `.docx`.

## API

### POST `/api/convert`

```json
{
  "markdown": "# Hello\n\n$$E = mc^2$$\n",
  "filename": "my_doc"
}
```

Returns a `.docx` file with `Content-Disposition: attachment`.

## How It Works

1. **Preprocess** — Normalizes math delimiters (blank lines around `$$`, closes unclosed display math).
2. **Parse** — `markdown-it` with dollarmath plugin builds an inline/block token stream.
3. **Build DOCX** — Walks tokens, maps `math_block`/`inline_math` to OMML via `latex2mathml` + XSL transform.
4. **Serve** — FastAPI streams the binary back.

## Project Structure

```
gemini2docx/
├── converter/
│   ├── __init__.py
│   ├── preprocess.py      # Math delimiter normalization
│   ├── pipeline.py        # Token walk → docx builder
│   ├── docx_builder.py    # python-docx document construction
│   ├── math_convert.py    # LaTeX → MathML → OMML
│   └── code_highlight.py  # Pygments code highlighting
├── static/
│   └── index.html         # Web UI
├── MML2OMML.xsl           # MathML → OMML transform
├── main.py                # FastAPI server
└── requirements.txt
```

## Requirements

- Python 3.10+
- FastAPI, uvicorn, python-docx, markdown-it-py, latex2mathml, lxml, Pygments

## License

MIT
