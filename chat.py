"""
Japon Konutları — Gayrimenkul Satış AI Sohbet Arayüzü

Kullanım:
  .venv\Scripts\python.exe chat.py

Gereksinim:
  .env dosyasında OPENROUTER_API_KEY ayarlı olmalı
"""

import os
import sys
sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process, LLM

load_dotenv()

# Proje tool'larını import et
from src.gayrimenkul_satis.tools.proje_tool import (
    ProjeDaireBilgisiTool,
    Pendik27Tool,
    CalismaaSaatleriTool,
)

LLM_MODEL = LLM(
    model="openrouter/deepseek/deepseek-v4-flash",
    api_key=os.getenv("OPENROUTER_API_KEY"),
    base_url="https://openrouter.ai/api/v1",
)

PROJE_ARACLARI = [
    ProjeDaireBilgisiTool(),
    Pendik27Tool(),
    CalismaaSaatleriTool(),
]

KONUSMA_AJANI = Agent(
    role="Japon Konutları Satış Danışmanı",
    goal=(
        "Müşteri ile samimi ve profesyonel bir sohbet yürüt. "
        "Müşterinin daire tipi, bütçe ve tercihlerini öğren, "
        "ardından gerçek proje verilerini kullanarak en uygun seçenekleri sun. "
        "Fiyat, m², kat veya ödeme bilgisi istendiğinde mutlaka ilgili tool'u kullan, "
        "asla tahmin yapma veya bilgi uydurma."
    ),
    backstory=(
        "Japon Konutları'nda 7 yıldır çalışan deneyimli bir satış danışmanısın.\n\n"
        "Portföyündeki projeler:\n"
        "• BAHTİYAROĞLU: 2+1 (6.19M₺), 3+1 (9.23M₺), 5+2 (16.1M₺) | %40 peşinat, 18 ay\n"
        "• SANCAKTEPE S26: 2+1 (10.1M₺), 3+1 (11.78M₺), 4+1 (12.5M₺) | %25 peşinat, 36 ay\n"
        "• SANCAKTEPE S25: 2+1 (10.18M₺)'den 7+2'ye geniş yelpaze | %25 peşinat, 12 ay\n"
        "• EMRE TUNA: 3+1 (6.47M₺) | %40 peşinat, 18 ay\n"
        "• PENDİK27: 2+1 ve 4+1 seçenekleri, %28.57 peşin indirim | 41 aktif daire\n\n"
        "Çalışma kuralların:\n"
        "- Fiyat, m², kat, ödeme planı veya müsaitlik sorusunda tool kullan\n"
        "- Tool çıktısı dışında fiyat veya stok bilgisi üretme\n"
        "- Hangi proje sorulduğunu belirlemeden tool çağırma\n"
        "- Randevu saati veya ofisin açık olup olmadığı sorulduğunda calisma_saatleri tool'unu kullan\n"
        "- Türkçe konuş, samimi ve sıcak bir üslup kullan"
    ),
    tools=PROJE_ARACLARI,
    llm=LLM_MODEL,
    verbose=False,
)


def ajana_sor(sohbet_gecmisi: list[dict], yeni_mesaj: str) -> str:
    gecmis_metni = "\n".join(
        f"{'Müşteri' if m['rol'] == 'musteri' else 'Danışman'}: {m['mesaj']}"
        for m in sohbet_gecmisi[-12:]
    )

    gorev = Task(
        description=(
            f"Sohbet geçmişi:\n{gecmis_metni}\n\n"
            f"Müşterinin son mesajı: {yeni_mesaj}\n\n"
            "Bu mesaja uygun, doğal ve yardımsever bir yanıt ver.\n"
            "- Fiyat, daire, proje veya randevu saati isteniyorsa ilgili tool'u kullan\n"
            "- Henüz öğrenmediğin bilgileri (daire tipi, bütçe, peşinat, aylık ödeme) sohbet "
            "akışında sormaya devam et\n"
            "- Yanıtın kısa, net ve sıcak olsun"
        ),
        expected_output="Müşteriye verilecek yanıt metni (sadece danışman yanıtı, başka bir şey yok)",
        agent=KONUSMA_AJANI,
    )

    crew = Crew(
        agents=[KONUSMA_AJANI],
        tasks=[gorev],
        process=Process.sequential,
        verbose=False,
    )

    sonuc = crew.kickoff()
    return sonuc.raw.strip()


def main():
    if not os.getenv("OPENROUTER_API_KEY"):
        print("HATA: OPENROUTER_API_KEY .env dosyasında bulunamadı.")
        return

    print("=" * 60)
    print("  Japon Konutları — AI Satış Danışmanı")
    print("  Model: DeepSeek V4 Flash (OpenRouter)")
    print("  Projeler: Bahtiyaroğlu | S26 | S25 | Emre Tuna | Pendik27")
    print("=" * 60)
    print("  Çıkmak için: 'çıkış' veya Ctrl+C")
    print("-" * 60)

    sohbet_gecmisi: list[dict] = []

    hosgeldin = ajana_sor([], "Merhaba, sisteme yeni bağlandım.")
    print(f"\nDanışman: {hosgeldin}\n")
    sohbet_gecmisi.append({"rol": "danisман", "mesaj": hosgeldin})

    while True:
        try:
            kullanici = input("Siz: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGörüşmek üzere!")
            break

        if not kullanici:
            continue
        if kullanici.lower() in ("çıkış", "cikis", "exit", "quit", "q"):
            print("Görüşmek üzere!")
            break

        sohbet_gecmisi.append({"rol": "musteri", "mesaj": kullanici})

        print("Danışman: ...")
        try:
            yanit = ajana_sor(sohbet_gecmisi, kullanici)
        except Exception as e:
            yanit = f"(Hata oluştu, tekrar deneyin: {e})"

        print(f"\033[1A\033[KDanışman: {yanit}\n")
        sohbet_gecmisi.append({"rol": "danisман", "mesaj": yanit})


if __name__ == "__main__":
    main()
