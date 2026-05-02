from crewai.flow import Flow, listen, start, router
from pydantic import BaseModel
from typing import Optional
import json
import redis
import os

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

ASAMA_SIRASI = [
    "TANITIM",
    "TEKLIF",
    "RANDEVU",
    "ZIYARET",
    "MUSTERI_ONAY",
    "KAPORA",
    "SOZLESME",
    "GOREV_SONU",
]


class MusteriDurumu(BaseModel):
    musteri_id: str = ""
    musteri_adi: str = ""
    telefon: str = ""
    lead_id: Optional[str] = None
    mevcut_asama: str = "TANITIM"
    son_mesaj: str = ""
    musteri_bilgileri: dict = {}
    teklifler: dict = {}
    randevu_bilgileri: dict = {}
    ziyaret_bilgileri: dict = {}
    onay_bilgileri: dict = {}
    kapora_bilgileri: dict = {}
    sozlesme_bilgileri: dict = {}
    hata: Optional[str] = None


def _redis_client():
    return redis.from_url(REDIS_URL, decode_responses=True)


def _session_key(musteri_id: str) -> str:
    return f"session:{musteri_id}"


def _oturum_yukle(musteri_id: str) -> MusteriDurumu:
    try:
        r = _redis_client()
        data = r.get(_session_key(musteri_id))
        if data:
            return MusteriDurumu(**json.loads(data))
    except Exception:
        pass
    return MusteriDurumu(musteri_id=musteri_id)


def _oturum_kaydet(durum: MusteriDurumu) -> None:
    try:
        r = _redis_client()
        r.setex(
            _session_key(durum.musteri_id),
            48 * 3600,  # 48 saat TTL
            json.dumps(durum.model_dump()),
        )
    except Exception:
        pass


class GayrimenkulSatisFlow(Flow[MusteriDurumu]):
    """
    8 aşamalı gayrimenkul satış süreci akışı.
    WhatsApp mesajı geldiğinde ilgili aşama crew'unu çalıştırır.
    """

    @start()
    def mesaj_al(self):
        """Yeni WhatsApp mesajı geldi — oturumu yükle ve aşamayı belirle."""
        durum = _oturum_yukle(self.state.musteri_id)
        durum.musteri_id = self.state.musteri_id
        durum.telefon = self.state.telefon
        durum.son_mesaj = self.state.son_mesaj
        if self.state.musteri_adi:
            durum.musteri_adi = self.state.musteri_adi
        self.state = durum
        print(f"[FLOW] Müşteri: {durum.musteri_id} | Aşama: {durum.mevcut_asama}")

    @router(mesaj_al)
    def asama_yonlendir(self):
        """Mevcut aşamaya göre doğru işleyiciye yönlendir."""
        return self.state.mevcut_asama.lower()

    @listen("tanitim")
    def tanitim_isle(self):
        from .crews import GayrimenkulSatisCrew
        crew = GayrimenkulSatisCrew()
        sonuc = crew.crew().kickoff(inputs={
            "musteri_adi": self.state.musteri_adi,
            "mesajlar": self.state.son_mesaj,
            "checklist_durumu": "{}",
        })
        self._asama_sonucunu_isle(sonuc, "TEKLIF")

    @listen("teklif")
    def teklif_isle(self):
        from .crews import GayrimenkulSatisCrew
        crew = GayrimenkulSatisCrew()
        sonuc = crew.crew().kickoff(inputs={
            "musteri_bilgileri": json.dumps(self.state.musteri_bilgileri),
            "teklifler": json.dumps(self.state.teklifler),
        })
        self._asama_sonucunu_isle(sonuc, "RANDEVU")

    @listen("randevu")
    def randevu_isle(self):
        from .crews import GayrimenkulSatisCrew
        crew = GayrimenkulSatisCrew()
        sonuc = crew.crew().kickoff(inputs={
            "musteri_adi": self.state.musteri_adi,
            "secilen_teklif": json.dumps(self.state.teklifler.get("secilen_teklif", {})),
            "mesajlar": self.state.son_mesaj,
        })
        self._asama_sonucunu_isle(sonuc, "ZIYARET")

    @listen("ziyaret")
    def ziyaret_isle(self):
        from .crews import GayrimenkulSatisCrew
        crew = GayrimenkulSatisCrew()
        sonuc = crew.crew().kickoff(inputs={
            "musteri_adi": self.state.musteri_adi,
            "randevu_bilgileri": json.dumps(self.state.randevu_bilgileri),
        })
        self._asama_sonucunu_isle(sonuc, "MUSTERI_ONAY")

    @listen("musteri_onay")
    def musteri_onay_isle(self):
        from .crews import GayrimenkulSatisCrew
        crew = GayrimenkulSatisCrew()
        # human_input=True görev bu aşamada Okan Hocaoğlu'ndan onay bekler
        sonuc = crew.crew().kickoff(inputs={
            "musteri_adi": self.state.musteri_adi,
            "ziyaret_bilgileri": json.dumps(self.state.ziyaret_bilgileri),
        })
        self._asama_sonucunu_isle(sonuc, "KAPORA")

    @listen("kapora")
    def kapora_isle(self):
        from .crews import GayrimenkulSatisCrew
        crew = GayrimenkulSatisCrew()
        sonuc = crew.crew().kickoff(inputs={
            "musteri_adi": self.state.musteri_adi,
            "onay_bilgileri": json.dumps(self.state.onay_bilgileri),
        })
        self._asama_sonucunu_isle(sonuc, "SOZLESME")

    @listen("sozlesme")
    def sozlesme_isle(self):
        from .crews import GayrimenkulSatisCrew
        crew = GayrimenkulSatisCrew()
        sonuc = crew.crew().kickoff(inputs={
            "musteri_adi": self.state.musteri_adi,
            "kapora_bilgileri": json.dumps(self.state.kapora_bilgileri),
        })
        self._asama_sonucunu_isle(sonuc, "GOREV_SONU")

    @listen("gorev_sonu")
    def gorev_sonu_isle(self):
        from .crews import GayrimenkulSatisCrew
        crew = GayrimenkulSatisCrew()
        sonuc = crew.crew().kickoff(inputs={
            "musteri_adi": self.state.musteri_adi,
            "sozlesme_bilgileri": json.dumps(self.state.sozlesme_bilgileri),
        })
        print(f"[FLOW] Satış tamamlandı: {self.state.musteri_adi}")
        print(f"[FLOW] Sonuç: {sonuc.raw}")
        self._oturumu_kapat()

    def _asama_sonucunu_isle(self, sonuc, sonraki_asama: str) -> None:
        try:
            cikti = json.loads(sonuc.raw) if sonuc.raw else {}
        except (json.JSONDecodeError, AttributeError):
            cikti = {}

        if cikti.get("checklist_tamamlandi"):
            self.state.mevcut_asama = sonraki_asama
            print(f"[FLOW] Aşama geçişi: {sonraki_asama}")

        # İlgili bilgileri state'e kaydet
        if sonraki_asama == "TEKLIF":
            self.state.musteri_bilgileri = cikti
        elif sonraki_asama == "RANDEVU":
            self.state.teklifler = cikti
        elif sonraki_asama == "ZIYARET":
            self.state.randevu_bilgileri = cikti
        elif sonraki_asama == "MUSTERI_ONAY":
            self.state.ziyaret_bilgileri = cikti
        elif sonraki_asama == "KAPORA":
            self.state.onay_bilgileri = cikti
        elif sonraki_asama == "SOZLESME":
            self.state.kapora_bilgileri = cikti
        elif sonraki_asama == "GOREV_SONU":
            self.state.sozlesme_bilgileri = cikti

        _oturum_kaydet(self.state)

    def _oturumu_kapat(self) -> None:
        try:
            r = _redis_client()
            r.delete(_session_key(self.state.musteri_id))
        except Exception:
            pass
