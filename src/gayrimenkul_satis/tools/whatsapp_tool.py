from crewai.tools import BaseTool
from pydantic import BaseModel, Field
import httpx
import os


class WhatsAppSendInput(BaseModel):
    telefon: str = Field(..., description="Alıcının WhatsApp numarası (e.164 formatı: +905xxxxxxxxx)")
    mesaj: str = Field(..., description="Gönderilecek mesaj metni")
    musteri_id: str = Field(..., description="Müşteri oturum kimliği")


class WhatsAppSendTool(BaseTool):
    name: str = "whatsapp_mesaj_gonder"
    description: str = (
        "Müşteriye WhatsApp mesajı gönder. "
        "OpenClaw MCP üzerinden iletişim kurar. "
        "Checklist soruları, teklifler, randevu hatırlatmaları ve bildirimler için kullan."
    )
    args_schema: type[BaseModel] = WhatsAppSendInput

    def _run(self, telefon: str, mesaj: str, musteri_id: str) -> str:
        mcp_url = os.getenv("MCP_SERVER_URL", "http://localhost:8000")
        try:
            resp = httpx.post(
                f"{mcp_url}/send_whatsapp",
                json={"telefon": telefon, "mesaj": mesaj, "musteri_id": musteri_id},
                timeout=10,
            )
            resp.raise_for_status()
            return f"Mesaj gönderildi: {telefon}"
        except Exception as e:
            return f"Mesaj gönderilemedi: {e}"


class WhatsAppHistoryInput(BaseModel):
    musteri_id: str = Field(..., description="Müşteri oturum kimliği")
    son_n: int = Field(default=20, description="Son kaç mesaj alınsın")


class WhatsAppHistoryTool(BaseTool):
    name: str = "whatsapp_gecmis_getir"
    description: str = (
        "Müşterinin WhatsApp konuşma geçmişini getir. "
        "Bağlam anlamak ve konuşmayı sürdürmek için kullan."
    )
    args_schema: type[BaseModel] = WhatsAppHistoryInput

    def _run(self, musteri_id: str, son_n: int = 20) -> str:
        mcp_url = os.getenv("MCP_SERVER_URL", "http://localhost:8000")
        try:
            resp = httpx.get(
                f"{mcp_url}/get_history",
                params={"musteri_id": musteri_id, "son_n": son_n},
                timeout=10,
            )
            resp.raise_for_status()
            return resp.text
        except Exception as e:
            return f"Geçmiş alınamadı: {e}"
