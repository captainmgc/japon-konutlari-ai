from crewai.tools import BaseTool
from pydantic import BaseModel, Field
import redis
import json
import os
from datetime import datetime, timedelta
from typing import Optional

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")


def _redis_client():
    return redis.from_url(REDIS_URL, decode_responses=True)


class ScheduleReminderInput(BaseModel):
    musteri_id: str = Field(..., description="Müşteri oturum kimliği")
    telefon: str = Field(..., description="Müşteri WhatsApp numarası")
    randevu_datetime: str = Field(..., description="Randevu tarihi ve saati (YYYY-MM-DDTHH:MM)")
    musteri_adi: str = Field(..., description="Müşteri adı")
    randevu_yeri: str = Field(..., description="Randevu yeri")


class ScheduleReminderTool(BaseTool):
    name: str = "randevu_hatirlatma_planla"
    description: str = (
        "Randevu için 1 gün öncesi ve randevu sabahı hatırlatma mesajlarını planla. "
        "Hatırlatmalar Redis'te zamanlanmış görev olarak saklanır, "
        "scheduler servisi gönderimi üstlenir."
    )
    args_schema: type[BaseModel] = ScheduleReminderInput

    def _run(
        self,
        musteri_id: str,
        telefon: str,
        randevu_datetime: str,
        musteri_adi: str,
        randevu_yeri: str,
    ) -> str:
        try:
            randevu_dt = datetime.fromisoformat(randevu_datetime)
            bir_gun_once = randevu_dt - timedelta(days=1)
            sabah = randevu_dt.replace(hour=9, minute=0, second=0)

            r = _redis_client()
            hatirlat_1gun = {
                "musteri_id": musteri_id,
                "telefon": telefon,
                "mesaj": (
                    f"Sayın {musteri_adi}, yarın {randevu_dt.strftime('%H:%M')}'de "
                    f"{randevu_yeri} adresindeki randevunuzu hatırlatmak istedik. "
                    "Görüşmek üzere! 🏠"
                ),
                "gonder_zamaninda": bir_gun_once.isoformat(),
                "tip": "1_GUN_ONCE",
            }
            hatirlat_sabah = {
                "musteri_id": musteri_id,
                "telefon": telefon,
                "mesaj": (
                    f"Günaydın {musteri_adi}! Bugün saat {randevu_dt.strftime('%H:%M')}'de "
                    f"{randevu_yeri} adresinde görüşüyoruz. "
                    "Sizi bekliyoruz! 🏢"
                ),
                "gonder_zamaninda": sabah.isoformat(),
                "tip": "RANDEVU_SABAHI",
            }

            zamanlanmis_key = f"hatirlatma:zamanlanmis"
            r.zadd(zamanlanmis_key, {
                json.dumps(hatirlat_1gun): bir_gun_once.timestamp()
            })
            r.zadd(zamanlanmis_key, {
                json.dumps(hatirlat_sabah): sabah.timestamp()
            })

            return (
                f"Hatırlatmalar planlandı:\n"
                f"  • 1 gün önce: {bir_gun_once.strftime('%Y-%m-%d %H:%M')}\n"
                f"  • Randevu sabahı: {sabah.strftime('%Y-%m-%d %H:%M')}"
            )
        except Exception as e:
            return f"Hatırlatma planlanamadı: {e}"


class CheckReminderQueueInput(BaseModel):
    simdi: Optional[str] = Field(None, description="Şimdiki zaman (YYYY-MM-DDTHH:MM), boş bırakılırsa sistem saati kullanılır")


class CheckReminderQueueTool(BaseTool):
    name: str = "hatirlatma_kuyrugu_kontrol"
    description: str = (
        "Gönderilmesi gereken randevu hatırlatmalarını kontrol et. "
        "Zamanlayıcı servisi tarafından periyodik olarak çağrılır."
    )
    args_schema: type[BaseModel] = CheckReminderQueueInput

    def _run(self, simdi: Optional[str] = None) -> str:
        try:
            su_an = datetime.fromisoformat(simdi) if simdi else datetime.now()
            r = _redis_client()
            zamanlanmis_key = f"hatirlatma:zamanlanmis"

            bekleyenler = r.zrangebyscore(zamanlanmis_key, 0, su_an.timestamp())
            if not bekleyenler:
                return "Gönderilecek hatırlatma yok."

            sonuclar = []
            for item_json in bekleyenler:
                item = json.loads(item_json)
                sonuclar.append(
                    f"→ {item['telefon']} ({item['tip']}): {item['mesaj'][:60]}..."
                )
                r.zrem(zamanlanmis_key, item_json)

            return f"{len(sonuclar)} hatırlatma kuyruğa alındı:\n" + "\n".join(sonuclar)
        except Exception as e:
            return f"Kuyruk kontrol edilemedi: {e}"
