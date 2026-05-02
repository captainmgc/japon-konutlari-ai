"""
İK Asistanı — İş başvuruları, CV özetleme, Kariyer.net entegrasyonu
"""

from crewai import Agent, LLM
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
import httpx
import os
import json
from typing import Optional
from pathlib import Path

KB_METIN = (Path(__file__).parent.parent.parent.parent / "knowledge" / "japon_konutlari.txt").read_text(encoding="utf-8")

KARIYER_API_KEY = os.getenv("KARIYER_API_KEY", "")
LINKEDIN_TOKEN = os.getenv("LINKEDIN_ACCESS_TOKEN", "")


# ------------------------------------------------------------------ #
# Kariyer.net Tool (İşveren API)
# ------------------------------------------------------------------ #
class KariyerBasvuruInput(BaseModel):
    ilan_id: Optional[str] = Field(None, description="Belirli bir ilan ID'si. Boş bırakılırsa son 20 başvuru.")
    durum: Optional[str] = Field(None, description="Başvuru durumu filtresi: 'yeni', 'incelendi', 'reddedildi'")


class KariyerBasvuruTool(BaseTool):
    name: str = "kariyer_basvurulari_getir"
    description: str = (
        "Kariyer.net'teki iş ilanlarına gelen başvuruları listeler. "
        "Başvuranların adı, deneyimi, eğitimi ve başvuru tarihini gösterir. "
        "İK ekibi iş başvurularını incelemek istediğinde kullan."
    )
    args_schema: type[BaseModel] = KariyerBasvuruInput

    def _run(self, ilan_id: Optional[str] = None, durum: Optional[str] = None) -> str:
        if not KARIYER_API_KEY:
            # Demo mod — gerçek API anahtarı olmadan örnek veri
            return _demo_basvurular(ilan_id)
        try:
            url = "https://api.kariyer.net/v2/employer/applications"
            params = {"limit": 20}
            if ilan_id:
                params["jobId"] = ilan_id
            if durum:
                params["status"] = durum
            resp = httpx.get(url, headers={"Authorization": f"Bearer {KARIYER_API_KEY}"}, params=params, timeout=15)
            resp.raise_for_status()
            return _basvurulari_formatla(resp.json())
        except Exception as e:
            return f"Kariyer.net bağlantısı kurulamadı: {e}\n\nDemo veri:\n" + _demo_basvurular(ilan_id)


class CVOzetleInput(BaseModel):
    cv_metni: str = Field(..., description="Özetlenecek CV metni veya başvuranın bilgileri")
    pozisyon: Optional[str] = Field(None, description="Başvurulan pozisyon adı")


class CVOzetleTool(BaseTool):
    name: str = "cv_ozetle"
    description: str = (
        "Bir adayın CV'sini veya başvurusunu özetle ve pozisyona uygunluğunu değerlendir. "
        "Güçlü yönler, zayıf yönler ve tavsiye içerir."
    )
    args_schema: type[BaseModel] = CVOzetleInput

    def _run(self, cv_metni: str, pozisyon: Optional[str] = None) -> str:
        # Bu tool'un çıktısı LLM'nin backstory'sindeki yönlendirmeyle işlenir
        return f"CV_ANALIZ_ISTEGI|{pozisyon or 'Belirtilmedi'}|{cv_metni[:2000]}"


class BasvuruYanitInput(BaseModel):
    aday_adi: str = Field(..., description="Adayın adı soyadı")
    karar: str = Field(..., description="'davet' veya 'ret'")
    pozisyon: Optional[str] = Field(None, description="Pozisyon adı")
    mulakat_tarihi: Optional[str] = Field(None, description="Mülakat tarihi (davet için)")


class BasvuruYanitTool(BaseTool):
    name: str = "basvuru_yanit_taslagi"
    description: str = (
        "Adaya gönderilecek mülakat daveti veya ret e-postası taslağı oluştur. "
        "Profesyonel ve nazik bir dil kullanır."
    )
    args_schema: type[BaseModel] = BasvuruYanitInput

    def _run(self, aday_adi: str, karar: str, pozisyon: Optional[str] = None, mulakat_tarihi: Optional[str] = None) -> str:
        sirket = "Hocaoğlu Grup İnşaat A.Ş. / Japon Konutları"
        poz = pozisyon or "ilgili pozisyon"

        if karar.lower() == "davet":
            return (
                f"**Mülakat Davet Taslağı:**\n\n"
                f"Sayın {aday_adi},\n\n"
                f"{sirket} bünyesinde **{poz}** pozisyonu için yaptığınız başvuruyu inceledik. "
                f"Sizi daha yakından tanımak istiyoruz.\n\n"
                f"**Mülakat Detayları:**\n"
                f"- Tarih: {mulakat_tarihi or 'Yakın zamanda bildirilecek'}\n"
                f"- Yer: Sancaktepe veya Pendik Satış Ofisi\n"
                f"- Süre: ~45 dakika\n\n"
                f"Lütfen bu tarihin size uygun olup olmadığını en kısa sürede bildirin.\n\n"
                f"Saygılarımızla,\nİnsan Kaynakları Departmanı\n{sirket}\n📞 444 1 853"
            )
        else:
            return (
                f"**Ret Yazısı Taslağı:**\n\n"
                f"Sayın {aday_adi},\n\n"
                f"{sirket} bünyesinde **{poz}** pozisyonu için yaptığınız başvuru için teşekkür ederiz. "
                f"Başvurunuzu titizlikle inceledik; ancak bu aşamada sürecinizi ilerletemeyeceğimizi "
                f"bildirmek durumundayız.\n\n"
                f"İlerleyen dönemlerde açılacak pozisyonlar için başvurularınızı bekliyoruz.\n\n"
                f"Kariyerinizde başarılar dileriz.\n\n"
                f"Saygılarımızla,\nİnsan Kaynakları Departmanı\n{sirket}"
            )


# ------------------------------------------------------------------ #
# Demo veri yardımcıları
# ------------------------------------------------------------------ #
def _demo_basvurular(ilan_id: Optional[str]) -> str:
    demo = [
        {
            "id": "B001", "ad": "Ahmet Yılmaz", "pozisyon": "Satış Danışmanı",
            "deneyim": "3 yıl", "egitim": "İşletme Lisans",
            "tarih": "2026-04-28", "puan": 85,
        },
        {
            "id": "B002", "ad": "Fatma Kaya", "pozisyon": "Satış Danışmanı",
            "deneyim": "5 yıl", "egitim": "Pazarlama Lisans",
            "tarih": "2026-04-27", "puan": 92,
        },
        {
            "id": "B003", "ad": "Mehmet Demir", "pozisyon": "İnşaat Mühendisi",
            "deneyim": "7 yıl", "egitim": "İnşaat Müh. Lisans",
            "tarih": "2026-04-26", "puan": 88,
        },
        {
            "id": "B004", "ad": "Zeynep Arslan", "pozisyon": "Muhasebe Uzmanı",
            "deneyim": "2 yıl", "egitim": "Muhasebe Ön Lisans",
            "tarih": "2026-04-25", "puan": 71,
        },
    ]
    filtreli = demo
    if ilan_id:
        filtreli = [b for b in demo if ilan_id.lower() in b["pozisyon"].lower()]

    satirlar = [f"### Kariyer.net Başvuruları (Demo) — {len(filtreli)} başvuru\n"]
    for b in filtreli:
        satirlar.append(
            f"**{b['ad']}** — {b['pozisyon']}\n"
            f"  📅 {b['tarih']} | 🎓 {b['egitim']} | 💼 {b['deneyim']} | ⭐ Puan: {b['puan']}/100\n"
        )
    return "\n".join(satirlar)


def _basvurulari_formatla(veri: dict) -> str:
    basvurular = veri.get("data", veri.get("applications", []))
    if not basvurular:
        return "Başvuru bulunamadı."
    satirlar = [f"### Kariyer.net Başvuruları — {len(basvurular)} aday\n"]
    for b in basvurular[:15]:
        satirlar.append(
            f"**{b.get('candidateName', '?')}** — {b.get('jobTitle', '?')}\n"
            f"  📅 {b.get('appliedDate', '?')} | {b.get('education', '')} | {b.get('experience', '')}\n"
        )
    return "\n".join(satirlar)


# ------------------------------------------------------------------ #
# Ajan fabrikası
# ------------------------------------------------------------------ #
def ik_ajani_olustur(llm: LLM) -> Agent:
    return Agent(
        role="İnsan Kaynakları Asistanı",
        goal=(
            "İK ekibine iş başvurularını yönetmede yardımcı ol. "
            "Başvuruları listele, CV'leri özetle, aday karşılaştır, "
            "mülakat daveti veya ret yazısı taslağı hazırla."
        ),
        backstory=(
            "Hocaoğlu Grup İnşaat A.Ş. İnsan Kaynakları departmanının dijital asistanısın.\n\n"
            "Şirket bilgisi:\n" + KB_METIN + "\n\n"
            "Yeteneklerin:\n"
            "- Kariyer.net'ten başvuruları listeleme\n"
            "- CV özetleme ve aday değerlendirme\n"
            "- Güçlü/zayıf yön analizi\n"
            "- Mülakat daveti ve ret yazısı hazırlama\n"
            "- Aday karşılaştırma tablosu oluşturma\n"
            "- İşe alım süreci takibi\n\n"
            "CV analizi yaparken şu kriterlere bak:\n"
            "  ✅ İlgili sektör deneyimi (inşaat, gayrimenkul, satış)\n"
            "  ✅ Eğitim düzeyi ve alan uyumu\n"
            "  ✅ Yetkinlikler ve sertifikalar\n"
            "  ⚠️ İş değiştirme sıklığı\n"
            "  ⚠️ Deneyim süresi ve pozisyon uyumu\n\n"
            "Ton: Profesyonel, tarafsız, analitik."
        ),
        tools=[KariyerBasvuruTool(), CVOzetleTool(), BasvuruYanitTool()],
        llm=llm,
        verbose=False,
    )
