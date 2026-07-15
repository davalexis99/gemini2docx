"""FastAPI server for Syncly - Markdown to DOCX conversion."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from converter import convert_markdown_to_docx

app = FastAPI(title="Syncly", version="1.0.0")


class ConvertRequest(BaseModel):
    markdown: str
    filename: str = "output"


@app.post("/api/convert")
async def convert(req: ConvertRequest):
    """Convert markdown to DOCX and return the file."""
    if not req.markdown.strip():
        raise HTTPException(status_code=400, detail="Markdown content is empty")

    try:
        docx_bytes = convert_markdown_to_docx(req.markdown)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Conversion failed: {str(e)}")

    filename = req.filename.strip() or "output"
    if not filename.endswith(".docx"):
        filename += ".docx"

    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/")
async def index():
    """Serve the main page."""
    return FileResponse("static/index.html")


# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8888)
