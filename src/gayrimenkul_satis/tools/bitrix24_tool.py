from crewai.tools import BaseTool
from pydantic import BaseModel, Field
import httpx
import os
from typing import Optional


BITRIX_WEBHOOK = os.getenv("BITRIX24_WEBHOOK_URL", "")

SATIS_ASAMALARI = {
    "TANITIM": "C1:NEW",
    "TEKLIF": "C1:PREPARATION",
    "RANDEVU": "C1:PREPAYMENT_INVOICE",
    "ZIYARET": "C1:EXECUTING",
    "MUSTERI_ONAY": "C1:FINAL_INVOICE",
    "KAPORA": "C1:WON",
    "SOZLESME": "C1:1",
    "GOREV_SONU": "C1:2",
}

PERSONEL_IDS = {
    "okan_hocaoglu": os.getenv("BITRIX_USER_OKAN", "1"),
    "asli_gokcen_parlar": os.getenv("BITRIX_USER_ASLI", "2"),
    "satis_temsilcisi": os.getenv("BITRIX_USER_SATIS", "3"),
}


def _bitrix_call(method: str, params: dict) -> dict:
    if not BITRIX_WEBHOOK:
        return {"error": "BITRIX24_WEBHOOK_URL ayarlanmamış"}
    url = f"{BITRIX_WEBHOOK}/{method}"
    resp = httpx.post(url, json=params, timeout=15)
    resp.raise_for_status()
    return resp.json()


class CreateLeadInput(BaseModel):
    musteri_adi: str = Field(..., description="Müşteri adı soyadı")
    telefon: str = Field(..., description="WhatsApp telefon numarası")
    notlar: Optional[str] = Field(None, description="Ek notlar")


class CreateLeadTool(BaseTool):
    name: str = "bitrix_lead_olustur"
    description: str = "Bitrix24'te yeni müşteri lead kartı oluştur."
    args_schema: type[BaseModel] = CreateLeadInput

    def _run(self, musteri_adi: str, telefon: str, notlar: Optional[str] = None) -> str:
        try:
            result = _bitrix_call("crm.lead.add", {
                "fields": {
                    "TITLE": f"WhatsApp – {musteri_adi}",
                    "NAME": musteri_adi.split()[0] if musteri_adi else "",
                    "LAST_NAME": " ".join(musteri_adi.split()[1:]) if len(musteri_adi.split()) > 1 else "",
                    "PHONE": [{"VALUE": telefon, "VALUE_TYPE": "MOBILE"}],
                    "COMMENTS": notlar or "",
                    "STATUS_ID": SATIS_ASAMALARI["TANITIM"],
                    "SOURCE_ID": "WEB",
                }
            })
            lead_id = result.get("result", "?")
            return f"Lead oluşturuldu. ID: {lead_id}"
        except Exception as e:
            return f"Lead oluşturulamadı: {e}"


class UpdateStageInput(BaseModel):
    lead_id: str = Field(..., description="Bitrix24 lead ID")
    asama: str = Field(..., description="Yeni aşama (TANITIM, TEKLIF, RANDEVU, ZIYARET, MUSTERI_ONAY, KAPORA, SOZLESME, GOREV_SONU)")


class UpdateStageTool(BaseTool):
    name: str = "bitrix_asama_guncelle"
    description: str = "Bitrix24'te müşteri lead kartının satış aşamasını güncelle."
    args_schema: type[BaseModel] = UpdateStageInput

    def _run(self, lead_id: str, asama: str) -> str:
        status_id = SATIS_ASAMALARI.get(asama)
        if not status_id:
            return f"Geçersiz aşama: {asama}. Geçerli aşamalar: {list(SATIS_ASAMALARI.keys())}"
        try:
            _bitrix_call("crm.lead.update", {
                "id": lead_id,
                "fields": {"STATUS_ID": status_id}
            })
            return f"Lead {lead_id} aşaması {asama} olarak güncellendi."
        except Exception as e:
            return f"Aşama güncellenemedi: {e}"


class AddNoteInput(BaseModel):
    lead_id: str = Field(..., description="Bitrix24 lead ID")
    not_metni: str = Field(..., description="Eklenecek not")


class AddNoteTool(BaseTool):
    name: str = "bitrix_not_ekle"
    description: str = "Bitrix24 lead kartına not ekle."
    args_schema: type[BaseModel] = AddNoteInput

    def _run(self, lead_id: str, not_metni: str) -> str:
        try:
            _bitrix_call("crm.timeline.comment.add", {
                "fields": {
                    "ENTITY_TYPE": "lead",
                    "ENTITY_ID": lead_id,
                    "COMMENT": not_metni,
                }
            })
            return f"Not eklendi: Lead {lead_id}"
        except Exception as e:
            return f"Not eklenemedi: {e}"


class CreateTaskInput(BaseModel):
    baslik: str = Field(..., description="Görev başlığı")
    aciklama: str = Field(..., description="Görev açıklaması")
    sorumlu: str = Field(..., description="Sorumlu kişi (okan_hocaoglu, asli_gokcen_parlar, satis_temsilcisi)")
    lead_id: Optional[str] = Field(None, description="İlişkili lead ID")
    bitis_tarihi: Optional[str] = Field(None, description="Bitiş tarihi (YYYY-MM-DD)")


class CreateTaskTool(BaseTool):
    name: str = "bitrix_gorev_olustur"
    description: str = "Bitrix24'te görev oluştur ve ilgili personele ata."
    args_schema: type[BaseModel] = CreateTaskInput

    def _run(
        self,
        baslik: str,
        aciklama: str,
        sorumlu: str,
        lead_id: Optional[str] = None,
        bitis_tarihi: Optional[str] = None,
    ) -> str:
        user_id = PERSONEL_IDS.get(sorumlu, sorumlu)
        task_fields: dict = {
            "TITLE": baslik,
            "DESCRIPTION": aciklama,
            "RESPONSIBLE_ID": user_id,
        }
        if bitis_tarihi:
            task_fields["DEADLINE"] = f"{bitis_tarihi}T18:00:00+03:00"
        if lead_id:
            task_fields["UF_CRM_TASK"] = [f"L_{lead_id}"]
        try:
            result = _bitrix_call("tasks.task.add", {"fields": task_fields})
            task_id = result.get("result", {}).get("task", {}).get("id", "?")
            return f"Görev oluşturuldu. ID: {task_id} → {sorumlu}"
        except Exception as e:
            return f"Görev oluşturulamadı: {e}"


class ReserveApartmentInput(BaseModel):
    lead_id: str = Field(..., description="Bitrix24 lead ID")
    daire_kodu: str = Field(..., description="Daire kodu veya numarası")
    durum: str = Field(default="REZERVE", description="REZERVE veya SATILDI")


class ReserveApartmentTool(BaseTool):
    name: str = "bitrix_daire_rezerve_et"
    description: str = "Daireyi Bitrix24'te rezerve veya satıldı olarak işaretle."
    args_schema: type[BaseModel] = ReserveApartmentInput

    def _run(self, lead_id: str, daire_kodu: str, durum: str = "REZERVE") -> str:
        try:
            _bitrix_call("crm.lead.update", {
                "id": lead_id,
                "fields": {
                    "UF_DAIRE_KODU": daire_kodu,
                    "UF_DAIRE_DURUMU": durum,
                    "COMMENTS": f"Daire {daire_kodu} – {durum}",
                }
            })
            return f"Daire {daire_kodu} {durum} olarak işaretlendi. Lead: {lead_id}"
        except Exception as e:
            return f"Daire durumu güncellenemedi: {e}"
