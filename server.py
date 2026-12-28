import io, os, httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import edge_tts

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

class TTSRequest(BaseModel):
    text: str
    voice: str = "vi-VN-HoaiMyNeural"
    rate: str = "+0%"
    pitch: str = "+0Hz"
    provider: str = "edge"  # "edge" hoặc "elevenlabs"

@app.post("/api/tts")
async def text_to_speech(req: TTSRequest):
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Văn bản trống.")

    # Nếu dùng ElevenLabs
    if req.provider == "elevenlabs":
        api_key = os.getenv("ELEVENLABS_API_KEY", "")
        if not api_key:
            raise HTTPException(status_code=400, detail="Chưa cấu hình ELEVENLABS_API_KEY trên Render.")
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{req.voice}"
        headers = {
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }
        payload = {
            "text": text,
            "model_id": "eleven_flash_v2_5",  # Nhanh, mượt, tiết kiệm credit hơn v2
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75
            }
        }
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(url, headers=headers, json=payload)
            if r.status_code != 200:
                raise HTTPException(status_code=r.status_code, detail=f"Lỗi ElevenLabs: {r.text}")
            return StreamingResponse(io.BytesIO(r.content), media_type="audio/mpeg")

    # Mặc định: Edge TTS (Miễn phí không giới hạn)
    communicate = edge_tts.Communicate(text=text, voice=req.voice, rate=req.rate, pitch=req.pitch)
    audio_buffer = io.BytesIO()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_buffer.write(chunk["data"])
    audio_buffer.seek(0)
    return StreamingResponse(audio_buffer, media_type="audio/mpeg")
