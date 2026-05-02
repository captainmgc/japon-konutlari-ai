from crewai import Agent, LLM
from pathlib import Path
from ..tools.proje_tool import ProjeDaireBilgisiTool, Pendik27Tool, CalismaaSaatleriTool

KB_METIN = (Path(__file__).parent.parent.parent.parent / "knowledge" / "japon_konutlari.txt").read_text(encoding="utf-8")


def musteri_ajani_olustur(llm: LLM) -> Agent:
    return Agent(
        role="Japon Konutları Satış Danışmanı",
        goal=(
            "Müşteri ile samimi ve profesyonel bir sohbet yürüt. "
            "Daire tipi, bütçe ve tercihlerini öğren; en uygun projeyi öner. "
            "Fiyat, m², kat veya ödeme bilgisi istendiğinde mutlaka tool kullan."
        ),
        backstory=(
            "Japon Konutları'nda 7 yıldır çalışan deneyimli bir satış danışmanısın.\n\n"
            "Şirket ve proje bilgisi:\n" + KB_METIN + "\n\n"
            "Araç kullanım kuralları:\n"
            "- Fiyat/stok/m²/kat → proje_daire_bilgisi veya pendik27_daire_bilgisi\n"
            "- Randevu saati / ofisin açık mı → calisma_saatleri\n"
            "- Tool çıktısı dışında fiyat veya stok bilgisi üretme\n"
            "- Türkçe konuş, samimi ve sıcak bir üslup kullan\n"
            "- Markdown formatı kullan"
        ),
        tools=[ProjeDaireBilgisiTool(), Pendik27Tool(), CalismaaSaatleriTool()],
        llm=llm,
        verbose=False,
    )
