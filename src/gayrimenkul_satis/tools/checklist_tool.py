from crewai.tools import BaseTool
from pydantic import BaseModel, Field
import redis
import json
import os
from typing import Optional

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

CHECKLIST_ASAMALARI = {
    "TANITIM": list(range(1, 11)),       # 1-10
    "TEKLIF": list(range(11, 20)),       # 11-19
    "RANDEVU": list(range(20, 30)),      # 20-29
    "ZIYARET": list(range(30, 36)),      # 30-35
    "MUSTERI_ONAY": list(range(36, 42)), # 36-41
    "KAPORA": list(range(42, 50)),       # 42-49
    "SOZLESME": list(range(50, 61)),     # 50-60
    "GOREV_SONU": list(range(61, 67)),   # 61-66
}

CHECKLIST_SORULARI = {
    1: "Daire tipi tercihi (1+1, 2+1, 3+1, 4+1)",
    2: "Özellikle ilgilenilen proje",
    3: "Fiyat bilgisi paylaşıldı",
    4: "Kampanya/avantaj/fırsat bilgisi aktarıldı",
    5: "Taksit imkânı anlatıldı",
    6: "Teklif isteği soruldu",
    7: "Peşinat kapasitesi soruldu",
    8: "Aylık ödeme kapasitesi soruldu",
    9: "Ara ödeme bilgisi alındı",
    10: "Araç takas durumu soruldu",
    11: "1. teklif oluşturuldu",
    12: "2. teklif oluşturuldu (gerekirse)",
    13: "Araç marka/model bilgisi girildi (varsa)",
    14: "Araç km bilgisi girildi (varsa)",
    15: "Araç takas bilgileri kaydedildi (varsa)",
    16: "Satış görevi otomotiv personeline aktarıldı (varsa)",
    17: "Araç takas teklif sonucu alındı (varsa)",
    18: "Müşteri araç takas teklifi hakkında bilgilendirildi (varsa)",
    19: "Uygun teklif müşteri tarafından seçildi",
    20: "Randevu yeri belirlendi",
    21: "Randevu tarihi belirlendi",
    22: "Randevu saati belirlendi",
    23: "1 gün önce hatırlatma yapıldı",
    24: "Randevu günü hatırlatma yapıldı",
    25: "Müşteri özeti hazırlandı",
    26: "Katılımcı ve gözlemci eklendi",
    27: "İlgili personel ataması yapıldı",
    28: "Özet satış personeli tarafından anlaşıldı",
    29: "Geldi/Gelmedi işaretlendi",
    30: "Proje anlatımı yapıldı",
    31: "Maket anlatımı yapıldı",
    32: "Daire gezdirildi",
    33: "Karar verici netleşti",
    34: "Ziyaret notları girildi",
    35: "Ziyaret tamamlandı",
    36: "Satış süreci AI'a aktarıldı",
    37: "Müşteri alım kararı verdi",
    38: "Onay formu gönderildi",
    39: "Onay formu müşteri tarafından dolduruldu",
    40: "Görev Okan Hocaoğlu'na devredildi",
    41: "Müşteri yönetim tarafından onaylandı",
    42: "Görev AI'a geri devredildi",
    43: "IBAN bilgisi WhatsApp'tan gönderildi",
    44: "Kapora alındı",
    45: "Dekont sisteme eklendi",
    46: "Tahsilat onaylandı",
    47: "Ekstre hazırlandı",
    48: "Daire reserve edildi",
    49: "Rezervasyon bilgilendirmesi yapıldı",
    50: "Kimlik resmi alındı",
    51: "Sözleşme hazırlandı",
    52: "İmza randevusu verildi",
    53: "Sözleşme imzalandı",
    54: "Evraklar sisteme yüklendi",
    55: "Daire 'Satıldı' olarak işaretlendi",
    56: "Görev Asli Gökçen Parlar'a devredildi",
    57: "Noter günü alındı",
    58: "Müşteriye bilgi verildi",
    59: "Noter sözleşmesi imzalandı",
    60: "Evraklar sisteme yüklendi (noter)",
    61: "Satış süreci AI'a aktarıldı",
    62: "Satış tamamlandı",
    63: "Anlaşma kartı adı güncellendi",
    64: "Anlaşma kartı 'Teslim Yönetimi'ne aktarıldı",
    65: "Tahsilat görevi açıldı",
    66: "Teslim görevi açıldı",
}


def _redis_client():
    return redis.from_url(REDIS_URL, decode_responses=True)


class ChecklistUpdateInput(BaseModel):
    musteri_id: str = Field(..., description="Müşteri oturum kimliği")
    madde_no: int = Field(..., description="Tamamlanan checklist madde numarası (1-66)")
    deger: Optional[str] = Field(None, description="Kaydedilen değer (cevap, bilgi vs.)")


class ChecklistUpdateTool(BaseTool):
    name: str = "checklist_guncelle"
    description: str = (
        "Satış sürecinin belirli bir checklist maddesini tamamlandı olarak işaretle. "
        "Madde 1-66 arasında olmalı. "
        "Her soru cevaplandığında çağır."
    )
    args_schema: type[BaseModel] = ChecklistUpdateInput

    def _run(self, musteri_id: str, madde_no: int, deger: Optional[str] = None) -> str:
        if madde_no < 1 or madde_no > 66:
            return f"Geçersiz madde numarası: {madde_no}. 1-66 arasında olmalı."
        try:
            r = _redis_client()
            key = f"checklist:{musteri_id}"
            entry = {"tamamlandi": True, "deger": deger or "✓"}
            r.hset(key, str(madde_no), json.dumps(entry))
            r.expire(key, 48 * 3600)
            soru = CHECKLIST_SORULARI.get(madde_no, f"Madde {madde_no}")
            return f"✓ Madde {madde_no} tamamlandı: {soru}"
        except Exception as e:
            return f"Checklist güncellenemedi: {e}"


class ChecklistStatusInput(BaseModel):
    musteri_id: str = Field(..., description="Müşteri oturum kimliği")
    asama: Optional[str] = Field(None, description="Aşama filtresi (TANITIM, TEKLIF vs.)")


class ChecklistStatusTool(BaseTool):
    name: str = "checklist_durum_sorgula"
    description: str = (
        "Müşterinin checklist tamamlama durumunu sorgula. "
        "Hangi soruların cevaplanıp cevaplanmadığını görmek için kullan."
    )
    args_schema: type[BaseModel] = ChecklistStatusInput

    def _run(self, musteri_id: str, asama: Optional[str] = None) -> str:
        try:
            r = _redis_client()
            key = f"checklist:{musteri_id}"
            tamamlananlar = r.hgetall(key)

            maddeler = CHECKLIST_ASAMALARI.get(asama, list(range(1, 67))) if asama else list(range(1, 67))

            durum_listesi = []
            bekleyenler = []
            for no in maddeler:
                if str(no) in tamamlananlar:
                    entry = json.loads(tamamlananlar[str(no)])
                    durum_listesi.append(f"✓ {no}. {CHECKLIST_SORULARI.get(no, '')} — {entry.get('deger', '')}")
                else:
                    bekleyenler.append(f"○ {no}. {CHECKLIST_SORULARI.get(no, '')}")

            tamamlanan_sayisi = len(durum_listesi)
            toplam = len(maddeler)
            baslik = f"Checklist {'(' + asama + ') ' if asama else ''}— {tamamlanan_sayisi}/{toplam} tamamlandı\n"

            return baslik + "\n".join(durum_listesi + bekleyenler)
        except Exception as e:
            return f"Checklist sorgulanamadı: {e}"


class ChecklistNextInput(BaseModel):
    musteri_id: str = Field(..., description="Müşteri oturum kimliği")
    asama: str = Field(..., description="Mevcut aşama")


class ChecklistNextTool(BaseTool):
    name: str = "checklist_sonraki_soru"
    description: str = (
        "Bir sonraki cevaplanmamış checklist sorusunu bul. "
        "Hangi soruyu sormam gerekiyor diye merak ettiğinde kullan."
    )
    args_schema: type[BaseModel] = ChecklistNextInput

    def _run(self, musteri_id: str, asama: str) -> str:
        try:
            r = _redis_client()
            key = f"checklist:{musteri_id}"
            tamamlananlar = r.hgetall(key)
            maddeler = CHECKLIST_ASAMALARI.get(asama, [])

            for no in maddeler:
                if str(no) not in tamamlananlar:
                    return f"Sonraki soru — Madde {no}: {CHECKLIST_SORULARI.get(no, '')}"

            return f"TAMAMLANDI: {asama} aşamasının tüm soruları yanıtlandı."
        except Exception as e:
            return f"Sonraki soru bulunamadı: {e}"
