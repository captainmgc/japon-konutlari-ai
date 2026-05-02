"""
Persona Dedektörü
Gelen mesajdan kullanıcı tipini belirler; bilinmiyorsa soru sorar.
"""

from enum import Enum
from crewai import Agent, Task, Crew, Process, LLM
import os


class Persona(str, Enum):
    YONETICI = "yonetici"
    CALISAN = "calisan"
    IK = "ik"
    MUSTERI = "musteri"
    BILINMIYOR = "bilinmiyor"


PERSONA_SORU = (
    "Merhaba! Size daha iyi yardımcı olabilmem için kimliğinizi öğrenebilir miyim?\n\n"
    "Lütfen aşağıdakilerden birini seçin:\n"
    "1️⃣ **Yönetici** — Yönetici asistanı olarak çalışayım\n"
    "2️⃣ **Çalışan** — Şirket içi yardımcı asistan\n"
    "3️⃣ **İnsan Kaynakları** — İş başvuruları ve İK süreçleri\n"
    "4️⃣ **Müşteri** — Proje ve daire bilgisi almak istiyorum\n"
)

PERSONA_ANAHTAR_KELIMELER = {
    Persona.YONETICI: [
        "yönetici", "müdür", "ceo", "genel müdür", "direktör",
        "patron", "şef", "1", "bir", "1️⃣",
    ],
    Persona.CALISAN: [
        "çalışan", "personel", "eleman", "stajyer", "departman",
        "izin", "maaş", "2", "iki", "2️⃣",
    ],
    Persona.IK: [
        "ik", "insan kaynakları", "hr", "kariyer", "işe alım",
        "başvuru", "cv", "özgeçmiş", "3", "üç", "3️⃣",
    ],
    Persona.MUSTERI: [
        "müşteri", "daire", "ev", "almak istiyorum", "fiyat",
        "konut", "proje", "4", "dört", "4️⃣",
    ],
}


def mesajdan_persona_tespit(mesaj: str) -> Persona:
    """Anahtar kelime eşleşmesiyle hızlı persona tespiti."""
    metin = mesaj.lower()
    for persona, kelimeler in PERSONA_ANAHTAR_KELIMELER.items():
        if any(k in metin for k in kelimeler):
            return persona
    return Persona.BILINMIYOR


def ai_ile_persona_tespit(mesaj: str, llm: LLM) -> Persona:
    """
    LLM kullanarak daha akıllı persona tespiti.
    Kısa ve belirsiz mesajlarda kullanılır.
    """
    ajan = Agent(
        role="Kullanıcı Tipi Analist",
        goal="Mesajdan kullanıcının kim olduğunu belirle",
        backstory=(
            "Bir şirketin iç sisteminde kullanıcı tipini belirleyen analistsin. "
            "Sadece şu 4 tipten birini döndürürsün: yonetici, calisan, ik, musteri. "
            "Emin değilsen 'bilinmiyor' döndür."
        ),
        llm=llm,
        verbose=False,
    )
    gorev = Task(
        description=(
            f"Şu mesajı yazan kişinin tipi ne? Mesaj: '{mesaj}'\n"
            "Sadece şu değerlerden birini yaz: yonetici, calisan, ik, musteri, bilinmiyor\n"
            "Başka hiçbir şey yazma."
        ),
        expected_output="yonetici veya calisan veya ik veya musteri veya bilinmiyor",
        agent=ajan,
    )
    crew = Crew(agents=[ajan], tasks=[gorev], process=Process.sequential, verbose=False)
    sonuc = crew.kickoff().raw.strip().lower()

    for persona in Persona:
        if persona.value in sonuc:
            return persona
    return Persona.BILINMIYOR
