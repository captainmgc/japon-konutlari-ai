"""
Gayrimenkul Satış Otomasyon Sistemi — Giriş Noktası

Kullanım:
  # Komut satırından test
  python -m gayrimenkul_satis.main

  # MCP sunucusunu başlat
  uvicorn gayrimenkul_satis.mcp_server:app --host 0.0.0.0 --port 8000 --reload
"""

import sys
from .flow import GayrimenkulSatisFlow, MusteriDurumu


def run():
    """Tek müşteri oturumu simülasyonu — geliştirme ve test için."""
    print("=" * 60)
    print("Gayrimenkul Satış Otomasyon Sistemi — Test Modu")
    print("=" * 60)

    test_durumu = MusteriDurumu(
        musteri_id="test_musteri_001",
        musteri_adi="Ahmet Yılmaz",
        telefon="+905551234567",
        son_mesaj="Merhaba, daire almak istiyorum, bilgi alabilir miyim?",
        mevcut_asama="TANITIM",
    )

    flow = GayrimenkulSatisFlow()
    flow.kickoff(inputs=test_durumu.model_dump())


def train(n_iterations: int = 3, filename: str = "training_data.pkl"):
    """Crew eğitimi."""
    from .crews import GayrimenkulSatisCrew
    GayrimenkulSatisCrew().crew().train(
        n_iterations=n_iterations,
        filename=filename,
        inputs={
            "musteri_adi": "Test Müşterisi",
            "mesajlar": "2+1 daire arıyorum",
            "checklist_durumu": "{}",
        },
    )


def replay(task_id: str):
    """Belirli görevden yeniden başlat."""
    from .crews import GayrimenkulSatisCrew
    GayrimenkulSatisCrew().crew().replay(task_id=task_id)


def test(n_iterations: int = 1, openai_model_name: str = "gpt-4o-mini"):
    """Crew test çalıştırması."""
    from .crews import GayrimenkulSatisCrew
    GayrimenkulSatisCrew().crew().test(
        n_iterations=n_iterations,
        openai_model_name=openai_model_name,
        inputs={
            "musteri_adi": "Test Müşterisi",
            "mesajlar": "2+1 daire arıyorum",
            "checklist_durumu": "{}",
        },
    )


if __name__ == "__main__":
    run()
