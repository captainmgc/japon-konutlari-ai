from crewai.tools import BaseTool
from pydantic import BaseModel, Field
import httpx
import os
import json
from typing import Optional

N8N_API_KEY = os.getenv(
    "JK_API_KEY",
    "n8n_jk_2026_f8e3d7c4a1b9e6f2d5c8a3b7e9f1d4c6a2b8e5f3d9c7a4b1e8f2d6c3a9b5e7f4",
)
EXTERNAL_API_KEY = os.getenv(
    "JK_EXTERNAL_API_KEY",
    "c8b98691ab613210f671733cf27ee560b6d179f43682ed234bd97ae3a04d9871",
)
BASE_URL = "https://fiyat.japonkonutlari.com/api"

PROJE_ENDPOINTLERI = {
    "bahtiyaroglu": f"{BASE_URL}/n8n/products/bahtiyaroglu",
    "s26": f"{BASE_URL}/n8n/products/sancaktepe26",
    "s25": f"{BASE_URL}/n8n/products/sancaktepe25",
    "emre_tuna": f"{BASE_URL}/n8n/products/emre-tuna",
}


def _fiyat_formatla(tutar: float) -> str:
    return f"{tutar:,.0f} ₺".replace(",", ".")


def _proje_ozeti_olustur(data: dict, proje_adi: str) -> str:
    """Ham API verisini ajan için okunabilir özete dönüştür."""
    satirlar = [f"### {proje_adi} Projesi — Aktif Daireler\n"]

    # Başlangıç fiyatları
    if "startingPrices" in data:
        satirlar.append("**Başlangıç Fiyatları:**")
        for sp in data["startingPrices"]:
            tip = sp.get("apartmentType", "?")
            fiyat = _fiyat_formatla(sp.get("minPrice", 0))
            adet = sp.get("count", 0)
            satirlar.append(f"  • {tip}: {fiyat}'den başlayan fiyatlarla ({adet} adet)")

    # Ödeme koşulları
    ok = data.get("odemeKosullari", {})
    if ok:
        pesiant = int(ok.get("minPesinatOrani", 0) * 100)
        vade = ok.get("maxVade", 0)
        satirlar.append(f"\n**Ödeme Koşulları:** Min. %{pesiant} peşinat, max {vade} ay taksit")

    # Daire detayları (ilk 8 aktif daire)
    daireler = [d for d in data.get("data", []) if d.get("isActive")][:8]
    if daireler:
        satirlar.append("\n**Mevcut Daireler (örnek):**")
        for d in daireler:
            p = d.get("properties", {})
            ad = d.get("name", "?")
            fiyat = _fiyat_formatla(d.get("listeFiyati", 0))
            tip = p.get("apartmentType") or p.get("layout", "?")
            kat = p.get("floor", "?")
            net = p.get("netM2") or p.get("NET_M2", "?")
            brut = p.get("brutM2") or p.get("BRUT_M2", "?")
            blok = p.get("block", "?")
            satirlar.append(f"  • {ad}: {fiyat} | {tip} | Blok:{blok} Kat:{kat} | Net:{net}m² Brüt:{brut}m²")

    return "\n".join(satirlar)


# -------------------------------------------------------------------
# N8N API Projeleri (Bahtiyaroğlu, S26, S25, Emre Tuna)
# -------------------------------------------------------------------

class ProjeInput(BaseModel):
    proje: str = Field(
        ...,
        description="Proje adı: 'bahtiyaroglu', 's26', 's25' veya 'emre_tuna'",
    )
    filtre_tip: Optional[str] = Field(
        None,
        description="Daire tipi filtresi (örn. '2+1', '3+1'). Boş bırakılırsa tümü.",
    )


class ProjeDaireBilgisiTool(BaseTool):
    name: str = "proje_daire_bilgisi"
    description: str = (
        "Japon Konutları projelerinden (Bahtiyaroğlu, S26, S25, Emre Tuna) "
        "aktif daireleri, başlangıç fiyatlarını ve ödeme koşullarını getirir. "
        "Müşteri fiyat, daire tipi, m², kat, ödeme planı veya müsaitlik sorduğunda kullan. "
        "Proje adları: 'bahtiyaroglu', 's26', 's25', 'emre_tuna'"
    )
    args_schema: type[BaseModel] = ProjeInput

    def _run(self, proje: str, filtre_tip: Optional[str] = None) -> str:
        proje = proje.lower().replace(" ", "_").replace("-", "_")
        url = PROJE_ENDPOINTLERI.get(proje)
        if not url:
            return (
                f"Geçersiz proje: '{proje}'. "
                f"Geçerli seçenekler: {list(PROJE_ENDPOINTLERI.keys())}"
            )
        try:
            resp = httpx.get(url, headers={"x-api-key": N8N_API_KEY}, timeout=15)
            resp.raise_for_status()
            data = resp.json()

            if filtre_tip:
                data["data"] = [
                    d for d in data.get("data", [])
                    if filtre_tip.lower() in str(
                        d.get("properties", {}).get("apartmentType", "")
                    ).lower()
                    or filtre_tip.lower() in str(
                        d.get("properties", {}).get("layout", "")
                    ).lower()
                ]
                data["startingPrices"] = [
                    sp for sp in data.get("startingPrices", [])
                    if sp.get("apartmentType", "").lower() == filtre_tip.lower()
                ]

            proje_adi = data.get("project", {}).get("name", proje.upper())
            return _proje_ozeti_olustur(data, proje_adi)
        except Exception as e:
            return f"Veri alınamadı ({proje}): {e}"


# -------------------------------------------------------------------
# External API — Pendik27
# -------------------------------------------------------------------

class Pendik27Input(BaseModel):
    filtre_tip: Optional[str] = Field(
        None,
        description="Daire tipi filtresi (örn. '2+1', '4+1'). Boş bırakılırsa tümü.",
    )
    filtre_kat: Optional[str] = Field(
        None,
        description="Kat filtresi (örn. '3', '7'). Boş bırakılırsa tümü.",
    )


class Pendik27Tool(BaseTool):
    name: str = "pendik27_daire_bilgisi"
    description: str = (
        "Pendik27 projesine ait aktif daireleri, liste ve peşin fiyatları, "
        "indirim oranı, kat, blok ve m² bilgilerini getirir. "
        "Müşteri Pendik27 projesi hakkında fiyat, daire tipi, kat veya detay sorduğunda kullan. "
        "Pendik27'nin %28.57 peşin indirimi vardır."
    )
    args_schema: type[BaseModel] = Pendik27Input

    def _run(
        self,
        filtre_tip: Optional[str] = None,
        filtre_kat: Optional[str] = None,
    ) -> str:
        url = f"{BASE_URL}/external/hesaplama/products?proje=PENDIK27"
        try:
            resp = httpx.get(
                url,
                headers={"Authorization": f"Bearer {EXTERNAL_API_KEY}"},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()

            urunler = data.get("urunler", [])

            if filtre_tip:
                urunler = [u for u in urunler if u.get("daire_tipi", "").lower() == filtre_tip.lower()]
            if filtre_kat:
                urunler = [u for u in urunler if str(u.get("kat", "")) == str(filtre_kat)]

            if not urunler:
                return f"Pendik27'de '{filtre_tip or ''} kat:{filtre_kat or ''}' kriteriyle daire bulunamadı."

            # Özet oluştur
            satirlar = ["### Pendik27 Projesi — Aktif Daireler\n"]

            # Tip bazında fiyat özeti
            tip_ozet: dict = {}
            for u in urunler:
                tip = u["daire_tipi"]
                if tip not in tip_ozet:
                    tip_ozet[tip] = {"min_liste": u["liste_fiyati"], "min_pesin": u["pesin_fiyati"], "adet": 0}
                tip_ozet[tip]["min_liste"] = min(tip_ozet[tip]["min_liste"], u["liste_fiyati"])
                tip_ozet[tip]["min_pesin"] = min(tip_ozet[tip]["min_pesin"], u["pesin_fiyati"])
                tip_ozet[tip]["adet"] += 1

            satirlar.append("**Başlangıç Fiyatları:**")
            for tip, o in sorted(tip_ozet.items()):
                satirlar.append(
                    f"  • {tip}: {_fiyat_formatla(o['min_liste'])} liste / "
                    f"{_fiyat_formatla(o['min_pesin'])} peşin ({o['adet']} adet)"
                )

            # İndirim notu
            if urunler:
                indirim = urunler[0].get("indirim_orani", 0)
                satirlar.append(f"\n**Peşin İndirimi:** %{indirim:.2f}")

            # Detay (ilk 8)
            satirlar.append("\n**Mevcut Daireler (örnek):**")
            for u in urunler[:8]:
                satirlar.append(
                    f"  • {u['ad']}: {_fiyat_formatla(u['liste_fiyati'])} liste | "
                    f"{u['daire_tipi']} | Blok:{u['blok']} Kat:{u['kat']} | "
                    f"Net:{u['net_alan']}m² Brüt:{u['brut_alan']}m²"
                )

            return "\n".join(satirlar)
        except Exception as e:
            return f"Pendik27 verisi alınamadı: {e}"


# -------------------------------------------------------------------
# Çalışma Saatleri
# -------------------------------------------------------------------

class CalismaaSaatleriTool(BaseTool):
    name: str = "calisma_saatleri"
    description: str = (
        "Satış ofisinin gün bazlı açık/kapalı ve saat bilgisini getirir. "
        "Müşteri randevu saati, ofisin açık olup olmadığını veya "
        "belirli bir günün uygunluğunu sorduğunda kullan. "
        "Bu tool kullanılmadan saat veya açık/kapalı bilgisi verme."
    )
    args_schema: type[BaseModel] = type("EmptyInput", (BaseModel,), {})

    def _run(self) -> str:
        url = f"{BASE_URL}/n8n/working-hours"
        try:
            resp = httpx.get(url, headers={"x-api-key": N8N_API_KEY}, timeout=10)
            resp.raise_for_status()
            data = resp.json()

            satirlar = ["### Satış Ofisi Çalışma Saatleri\n"]
            for gun, bilgi in data.get("workingHours", {}).items():
                if bilgi.get("open"):
                    satirlar.append(f"  • {gun}: {bilgi['start']} – {bilgi['end']}")
                else:
                    satirlar.append(f"  • {gun}: Kapalı")

            ofisler = data.get("satisOfisleri", [])
            if ofisler:
                satirlar.append("\n**Satış Ofisleri:**")
                for o in ofisler:
                    satirlar.append(f"  • {o.get('name', '')}")

            return "\n".join(satirlar)
        except Exception as e:
            return f"Çalışma saatleri alınamadı: {e}"
