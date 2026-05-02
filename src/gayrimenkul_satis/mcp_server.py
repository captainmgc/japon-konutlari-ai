"""
MCP (Model Context Protocol) Sunucusu — OpenClaw ↔ CrewAI Köprüsü

OpenClaw'un mcporter.json dosyasına ekleyin:
{
  "servers": {
    "gayrimenkul-satis": {
      "command": "python",
      "args": ["-m", "gayrimenkul_satis.mcp_server"],
      "env": { "MCP_SERVER_URL": "http://localhost:8000" }
    }
  }
}

Çalıştırmak için:
  uvicorn gayrimenkul_satis.mcp_server:app --host 0.0.0.0 --port 8000
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import redis
import json
import os
import uuid
from datetime import datetime

from .flow import GayrimenkulSatisFlow, MusteriDurumu

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
RATE_LIMIT_MAX = int(os.getenv("RATE_LIMIT_MAX", "10"))  # dakikada max mesaj
RATE_LIMIT_WINDOW = 60  # saniye

app = FastAPI(title="Gayrimenkul Satış MCP Sunucusu", version="1.0.0")


def _redis_client():
    return redis.from_url(REDIS_URL, decode_responses=True)


def _rate_limit_kontrol(musteri_id: str) -> bool:
    """Dakikada max 10 mesaj kontrolü."""
    r = _redis_client()
    key = f"ratelimit:{musteri_id}"
    pipe = r.pipeline()
    pipe.incr(key)
    pipe.expire(key, RATE_LIMIT_WINDOW)
    sayac, _ = pipe.execute()
    return int(sayac) <= RATE_LIMIT_MAX


class WhatsAppMesajiGelen(BaseModel):
    telefon: str
    mesaj: str
    musteri_adi: str = ""
    zaman: str = ""


class WhatsAppMesajiGiden(BaseModel):
    telefon: str
    mesaj: str
    musteri_id: str


class GecmisIstek(BaseModel):
    musteri_id: str
    son_n: int = 20


@app.post("/webhook/whatsapp")
async def whatsapp_webhook(veri: WhatsAppMesajiGelen):
    """
    OpenClaw bu endpoint'i çağırır — gelen WhatsApp mesajını işler.
    Müşteriye özgü oturum oluşturur ve CrewAI Flow'u başlatır.
    """
    telefon = veri.telefon.strip()

    # Telefon numarasından tutarlı müşteri ID'si üret
    musteri_id = f"m_{telefon.replace('+', '').replace(' ', '')}"

    if not _rate_limit_kontrol(musteri_id):
        raise HTTPException(status_code=429, detail="Rate limit aşıldı")

    # Konuşma geçmişine ekle
    r = _redis_client()
    gecmis_key = f"gecmis:{musteri_id}"
    r.rpush(gecmis_key, json.dumps({
        "yon": "gelen",
        "mesaj": veri.mesaj,
        "zaman": veri.zaman or datetime.now().isoformat(),
    }))
    r.expire(gecmis_key, 48 * 3600)

    # Flow'u başlat
    flow = GayrimenkulSatisFlow()
    baslangic_durumu = MusteriDurumu(
        musteri_id=musteri_id,
        musteri_adi=veri.musteri_adi,
        telefon=telefon,
        son_mesaj=veri.mesaj,
    )

    try:
        await flow.kickoff_async(inputs=baslangic_durumu.model_dump())
        return {"durum": "islendi", "musteri_id": musteri_id}
    except Exception as e:
        return {"durum": "hata", "hata": str(e), "musteri_id": musteri_id}


@app.post("/send_whatsapp")
async def send_whatsapp(veri: WhatsAppMesajiGiden):
    """
    CrewAI ajanları bu endpoint'i çağırır — WhatsApp mesajı gönderir.
    Gerçek gönderim OpenClaw'un outbound API'sine yönlendirilir.
    """
    openclaw_url = os.getenv("OPENCLAW_API_URL", "http://localhost:3000")
    import httpx
    try:
        resp = httpx.post(
            f"{openclaw_url}/api/send",
            json={"to": veri.telefon, "text": veri.mesaj},
            headers={"Authorization": f"Bearer {os.getenv('OPENCLAW_TOKEN', '')}"},
            timeout=10,
        )
        resp.raise_for_status()

        # Giden mesajı geçmişe kaydet
        r = _redis_client()
        gecmis_key = f"gecmis:{veri.musteri_id}"
        r.rpush(gecmis_key, json.dumps({
            "yon": "giden",
            "mesaj": veri.mesaj,
            "zaman": datetime.now().isoformat(),
        }))
        r.expire(gecmis_key, 48 * 3600)

        return {"durum": "gonderildi"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gönderilemedi: {e}")


@app.get("/get_history")
async def get_history(musteri_id: str, son_n: int = 20):
    """Müşteri konuşma geçmişini döndür."""
    r = _redis_client()
    gecmis_key = f"gecmis:{musteri_id}"
    mesajlar = r.lrange(gecmis_key, -son_n, -1)
    return {"musteri_id": musteri_id, "mesajlar": [json.loads(m) for m in mesajlar]}


@app.get("/health")
async def health():
    return {"durum": "calisiyor", "zaman": datetime.now().isoformat()}
