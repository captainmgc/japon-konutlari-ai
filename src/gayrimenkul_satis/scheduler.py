"""
Randevu hatırlatma zamanlayıcısı.
Redis'teki zamanlanmış görevleri kontrol eder ve WhatsApp mesajı gönderir.
Her 60 saniyede bir çalışır.
"""

import asyncio
import json
import redis
import httpx
import os
from datetime import datetime

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://localhost:8000")


def _redis_client():
    return redis.from_url(REDIS_URL, decode_responses=True)


async def isleri_isle():
    r = _redis_client()
    zamanlanmis_key = "hatirlatma:zamanlanmis"
    su_an = datetime.now().timestamp()

    bekleyenler = r.zrangebyscore(zamanlanmis_key, 0, su_an)
    if not bekleyenler:
        return

    async with httpx.AsyncClient() as client:
        for item_json in bekleyenler:
            try:
                item = json.loads(item_json)
                await client.post(
                    f"{MCP_SERVER_URL}/send_whatsapp",
                    json={
                        "telefon": item["telefon"],
                        "mesaj": item["mesaj"],
                        "musteri_id": item["musteri_id"],
                    },
                    timeout=10,
                )
                r.zrem(zamanlanmis_key, item_json)
                print(f"[SCHEDULER] Hatırlatma gönderildi → {item['telefon']} ({item['tip']})")
            except Exception as e:
                print(f"[SCHEDULER] Hata: {e}")


async def main():
    print("[SCHEDULER] Randevu hatırlatma zamanlayıcısı başladı.")
    while True:
        try:
            await isleri_isle()
        except Exception as e:
            print(f"[SCHEDULER] Döngü hatası: {e}")
        await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(main())
