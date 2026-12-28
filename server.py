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
    provider: str = "edge"  # "edge" hoặc "viettel"

@app.post("/api/tts")
async def text_to_speech(req: TTSRequest):
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Văn bản trống.")

    # Nếu chọn giọng Viettel AI (Miền Bắc)
    if req.provider == "viettel":
        token = os.getenv("VIETTEL_AI_TOKEN", "")
        if not token:
            raise HTTPException(status_code=400, detail="Chưa cấu hình VIETTEL_AI_TOKEN trên Render.")
        
        # Quy đổi tốc độ từ thanh trượt (-40%..+60%) sang chuẩn Viettel (0.8..1.2)
        try:
            rate_val = int(req.rate.replace("%", "").replace("+", ""))
            speed = round(max(0.8, min(1.2, 1.0 + rate_val / 100.0)), 2)
        except Exception:
            speed = 1.0

        url = "https://viettelai.vn/tts/speech_synthesis"
        headers = {
            "accept": "*/*",
            "Content-Type": "application/json",
        }
        payload = {
            "text": text,
            "voice": req.voice,
            "speed": speed,
            "tts_return_option": 3,  # 3 = định dạng MP3
            "token": token,
            "without_filter": False,
        }
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(url, headers=headers, json=payload)
            if r.status_code != 200:
                raise HTTPException(status_code=r.status_code, detail=f"Lỗi Viettel AI: {r.text}")
            return StreamingResponse(io.BytesIO(r.content), media_type="audio/mpeg")

    # Mặc định: Edge TTS (Miễn phí không giới hạn)
    communicate = edge_tts.Communicate(text=text, voice=req.voice, rate=req.rate, pitch=req.pitch)
    audio_buffer = io.BytesIO()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_buffer.write(chunk["data"])
    audio_buffer.seek(0)
    return StreamingResponse(audio_buffer, media_type="audio/mpeg")
