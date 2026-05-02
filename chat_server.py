"""
Japon Konutları — Multi-Persona Chat API

4 kullanıcı tipi: yonetici | calisan | ik | musteri
Çalıştır: .venv\Scripts\python.exe chat_server.py
"""

import os
import sys
import uuid
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from crewai import Agent, Task, Crew, Process, LLM

from src.gayrimenkul_satis.personas import (
    Persona,
    mesajdan_persona_tespit,
    PERSONA_SORU,
    yonetici_ajani_olustur,
    calisan_ajani_olustur,
    ik_ajani_olustur,
    musteri_ajani_olustur,
)

# ------------------------------------------------------------------ #
# LLM
# ------------------------------------------------------------------ #
LLM_MODEL = LLM(
    model="openrouter/deepseek/deepseek-v4-flash",
    api_key=os.getenv("OPENROUTER_API_KEY"),
    base_url="https://openrouter.ai/api/v1",
)

PERSONA_ETIKETLERI = {
    Persona.YONETICI: "👔 Yönetici Asistanı",
    Persona.CALISAN:  "🧑‍💼 Çalışan Asistanı",
    Persona.IK:       "📋 İK Asistanı",
    Persona.MUSTERI:  "🏠 Satış Danışmanı",
}

# ------------------------------------------------------------------ #
# Oturum yönetimi
# ------------------------------------------------------------------ #
class Oturum:
    def __init__(self):
        self.gecmis: list[dict] = []
        self.persona: Persona = Persona.BILINMIYOR

OTURUMLAR: dict[str, Oturum] = {}


def _ajan_sec(persona: Persona) -> Agent:
    fabrikalar = {
        Persona.YONETICI: yonetici_ajani_olustur,
        Persona.CALISAN:  calisan_ajani_olustur,
        Persona.IK:       ik_ajani_olustur,
        Persona.MUSTERI:  musteri_ajani_olustur,
    }
    return fabrikalar[persona](LLM_MODEL)


def _ajanla_yanit_al(ajan: Agent, gecmis: list[dict], mesaj: str, persona: Persona) -> str:
    gecmis_metni = "\n".join(
        f"{'Kullanıcı' if m['rol'] == 'kullanici' else 'Asistan'}: {m['mesaj']}"
        for m in gecmis[-12:]
    )

    persona_bağlamı = {
        Persona.YONETICI: "Yönetici ile konuşuyorsun. Özlü, aksiyon odaklı yanıtlar ver.",
        Persona.CALISAN:  "Şirket çalışanı ile konuşuyorsun. Yardımsever ve açıklayıcı ol.",
        Persona.IK:       "İK ekibi ile konuşuyorsun. Analitik ve profesyonel ol. Kariyer.net araçlarını gerektiğinde kullan.",
        Persona.MUSTERI:  "Müşteri ile konuşuyorsun. Samimi ve satış odaklı ol. Fiyat sorusunda tool kullan.",
    }

    gorev = Task(
        description=(
            f"Sohbet geçmişi:\n{gecmis_metni}\n\n"
            f"Kullanıcının son mesajı: {mesaj}\n\n"
            f"Bağlam: {persona_bağlamı.get(persona, '')}\n"
            "Uygun, doğal ve yardımsever bir yanıt ver. Markdown formatı kullan."
        ),
        expected_output="Kullanıcıya verilecek yanıt",
        agent=ajan,
    )

    crew = Crew(agents=[ajan], tasks=[gorev], process=Process.sequential, verbose=False)
    return crew.kickoff().raw.strip()

# ------------------------------------------------------------------ #
# FastAPI
# ------------------------------------------------------------------ #
app = FastAPI(title="Japon Konutları Multi-Persona Chat API")

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)


class MesajIstegi(BaseModel):
    oturum_id: str | None = None
    mesaj: str


class MesajYaniti(BaseModel):
    oturum_id: str
    yanit: str
    persona: str
    persona_etiket: str


@app.get("/", response_class=HTMLResponse)
async def anasayfa():
    return HTMLResponse((Path(__file__).parent / "chat.html").read_text(encoding="utf-8"))


@app.post("/chat", response_model=MesajYaniti)
async def chat(istek: MesajIstegi):
    if not os.getenv("OPENROUTER_API_KEY"):
        raise HTTPException(500, "OPENROUTER_API_KEY ayarlı değil")

    oturum_id = istek.oturum_id or str(uuid.uuid4())
    if oturum_id not in OTURUMLAR:
        OTURUMLAR[oturum_id] = Oturum()

    oturum = OTURUMLAR[oturum_id]
    oturum.gecmis.append({"rol": "kullanici", "mesaj": istek.mesaj})

    # ── 1. Persona belirleme ──────────────────────────────────────
    if oturum.persona == Persona.BILINMIYOR:
        tespit = mesajdan_persona_tespit(istek.mesaj)

        if tespit == Persona.BILINMIYOR:
            # Kim olduğunu sormadan önce — bu ilk mesaj mı?
            if len(oturum.gecmis) <= 1:
                yanit = PERSONA_SORU
            else:
                # İkinci deneme: önceki mesajlara bakarak tekrar tespit
                tum_metin = " ".join(m["mesaj"] for m in oturum.gecmis)
                tespit = mesajdan_persona_tespit(tum_metin)
                if tespit == Persona.BILINMIYOR:
                    yanit = (
                        "Sizi doğru yönlendirebilmek için kim olduğunuzu seçer misiniz?\n\n"
                        "1️⃣ Yönetici  2️⃣ Çalışan  3️⃣ İK  4️⃣ Müşteri"
                    )
                else:
                    oturum.persona = tespit
                    yanit = None

            if yanit:
                oturum.gecmis.append({"rol": "asistan", "mesaj": yanit})
                return MesajYaniti(
                    oturum_id=oturum_id,
                    yanit=yanit,
                    persona=Persona.BILINMIYOR,
                    persona_etiket="🤖 Asistan",
                )
        else:
            oturum.persona = tespit

    # ── 2. İlk kez persona belirlendiyse hoş geldin ──────────────
    if oturum.persona != Persona.BILINMIYOR:
        ajan = _ajan_sec(oturum.persona)

        # İlk tanışma mesajıysa (persona yeni belirlendi, önceki mesaj PERSONA_SORU ise)
        mesaj_sayisi = len(oturum.gecmis)
        onceki_yanit = oturum.gecmis[-2]["mesaj"] if mesaj_sayisi >= 2 else ""
        ilk_tanisinma = PERSONA_SORU in onceki_yanit or "1️⃣" in onceki_yanit

        if ilk_tanisinma:
            # Seçim mesajına doğrudan karşılama ver
            hosgeldin_mesajlari = {
                Persona.YONETICI: (
                    f"Merhaba! **Yönetici Asistanınız** olarak hizmetinizdeyim. 👔\n\n"
                    "Size şu konularda yardımcı olabilirim:\n"
                    "- 📊 Proje durum raporları\n"
                    "- 📝 Toplantı özetleri ve aksiyon maddeleri\n"
                    "- 📧 E-posta / mesaj taslakları\n"
                    "- 🎯 Önceliklendirme ve planlama\n\n"
                    "Ne yapmamı istersiniz?"
                ),
                Persona.CALISAN: (
                    f"Merhaba! **Çalışan Asistanınız** olarak buradayım. 🧑‍💼\n\n"
                    "Şirket içi her konuda yardımcı olabilirim:\n"
                    "- 📋 Şirket politikaları ve prosedürler\n"
                    "- 🏗️ Proje bilgileri\n"
                    "- 📄 Doküman hazırlama\n"
                    "- ❓ Her türlü soru\n\n"
                    "Nasıl yardımcı olayım?"
                ),
                Persona.IK: (
                    f"Merhaba! **İK Asistanınız** olarak hazırım. 📋\n\n"
                    "İş başvurularını yönetmenize yardımcı olabilirim:\n"
                    "- 👥 Kariyer.net başvurularını listeleme\n"
                    "- 📄 CV özetleme ve aday değerlendirme\n"
                    "- 📊 Aday karşılaştırma\n"
                    "- ✉️ Mülakat daveti / ret yazısı taslağı\n\n"
                    "Hangi pozisyon için başvuruları görmek istersiniz?"
                ),
                Persona.MUSTERI: (
                    f"Merhaba! **Japon Konutları Satış Danışmanınız** olarak buradayım. 🏠\n\n"
                    "Portföyümüzdeki projeler:\n"
                    "- 🏡 **Bahtiyaroğlu** — Pendik, Kentsel Dönüşüm\n"
                    "- 🏢 **Sancaktepe S25** — Tamamlanmış, İzolatörlü\n"
                    "- 🏗️ **Sancaktepe S26** — 2026 Aralık Teslim, İzolatörlü\n"
                    "- 🏘️ **Emre Tuna** — Samandıra, 2026 Aralık\n"
                    "- 🏙️ **Pendik27** — Ön Satış, İzolatörlü\n\n"
                    "Hangi proje hakkında bilgi almak istersiniz?"
                ),
            }
            yanit = hosgeldin_mesajlari.get(oturum.persona, "Merhaba!")
        else:
            yanit = _ajanla_yanit_al(ajan, oturum.gecmis, istek.mesaj, oturum.persona)

        oturum.gecmis.append({"rol": "asistan", "mesaj": yanit})
        if len(oturum.gecmis) > 30:
            oturum.gecmis = oturum.gecmis[-30:]

        return MesajYaniti(
            oturum_id=oturum_id,
            yanit=yanit,
            persona=oturum.persona.value,
            persona_etiket=PERSONA_ETIKETLERI.get(oturum.persona, "🤖"),
        )

    # Fallback
    return MesajYaniti(
        oturum_id=oturum_id,
        yanit=PERSONA_SORU,
        persona=Persona.BILINMIYOR,
        persona_etiket="🤖 Asistan",
    )


@app.delete("/chat/{oturum_id}")
async def sohbeti_sil(oturum_id: str):
    OTURUMLAR.pop(oturum_id, None)
    return {"durum": "silindi"}


@app.get("/chat/{oturum_id}/persona")
async def persona_sorgula(oturum_id: str):
    oturum = OTURUMLAR.get(oturum_id)
    if not oturum:
        return {"persona": "bilinmiyor"}
    return {"persona": oturum.persona.value, "etiket": PERSONA_ETIKETLERI.get(oturum.persona, "?")}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("chat_server:app", host="0.0.0.0", port=8080, reload=False)
