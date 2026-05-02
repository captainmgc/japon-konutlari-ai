from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task

from .tools import (
    WhatsAppSendTool,
    WhatsAppHistoryTool,
    CreateLeadTool,
    UpdateStageTool,
    AddNoteTool,
    CreateTaskTool,
    ReserveApartmentTool,
    ChecklistUpdateTool,
    ChecklistStatusTool,
    ChecklistNextTool,
    ScheduleReminderTool,
    CheckReminderQueueTool,
)

_whatsapp_araclari = [WhatsAppSendTool(), WhatsAppHistoryTool()]
_checklist_araclari = [ChecklistUpdateTool(), ChecklistStatusTool(), ChecklistNextTool()]
_crm_araclari = [
    CreateLeadTool(),
    UpdateStageTool(),
    AddNoteTool(),
    CreateTaskTool(),
    ReserveApartmentTool(),
]
_randevu_araclari = [ScheduleReminderTool(), CheckReminderQueueTool()]


@CrewBase
class GayrimenkulSatisCrew:
    """Gayrimenkul satış otomasyon crew'u — 8 aşama, 6 ajan."""

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    # ------------------------------------------------------------------
    # AJANLAR
    # ------------------------------------------------------------------

    @agent
    def orchestrator(self) -> Agent:
        return Agent(
            config=self.agents_config["orchestrator"],
            verbose=True,
        )

    @agent
    def konusma_ajani(self) -> Agent:
        return Agent(
            config=self.agents_config["konusma_ajani"],
            tools=_whatsapp_araclari + _checklist_araclari,
            verbose=True,
        )

    @agent
    def teklif_ajani(self) -> Agent:
        return Agent(
            config=self.agents_config["teklif_ajani"],
            tools=_whatsapp_araclari + _checklist_araclari + [CreateTaskTool()],
            verbose=True,
        )

    @agent
    def randevu_ajani(self) -> Agent:
        return Agent(
            config=self.agents_config["randevu_ajani"],
            tools=_whatsapp_araclari + _checklist_araclari + _randevu_araclari + [CreateTaskTool(), AddNoteTool()],
            verbose=True,
        )

    @agent
    def crm_ajani(self) -> Agent:
        return Agent(
            config=self.agents_config["crm_ajani"],
            tools=_crm_araclari + _checklist_araclari + _whatsapp_araclari,
            verbose=True,
        )

    @agent
    def karar_ajani(self) -> Agent:
        return Agent(
            config=self.agents_config["karar_ajani"],
            tools=_whatsapp_araclari + _checklist_araclari + [CreateTaskTool(), AddNoteTool()],
            verbose=True,
            allow_delegation=True,
        )

    # ------------------------------------------------------------------
    # GÖREVLER
    # ------------------------------------------------------------------

    @task
    def tanitim_gorevi(self) -> Task:
        return Task(config=self.tasks_config["tanitim_gorevi"])

    @task
    def teklif_olusturma_gorevi(self) -> Task:
        return Task(config=self.tasks_config["teklif_olusturma_gorevi"])

    @task
    def randevu_planlama_gorevi(self) -> Task:
        return Task(config=self.tasks_config["randevu_planlama_gorevi"])

    @task
    def ziyaret_kayit_gorevi(self) -> Task:
        return Task(config=self.tasks_config["ziyaret_kayit_gorevi"])

    @task
    def musteri_onay_gorevi(self) -> Task:
        return Task(
            config=self.tasks_config["musteri_onay_gorevi"],
            human_input=True,  # Okan Hocaoğlu onayı
        )

    @task
    def kapora_gorevi(self) -> Task:
        return Task(config=self.tasks_config["kapora_gorevi"])

    @task
    def sozlesme_gorevi(self) -> Task:
        return Task(config=self.tasks_config["sozlesme_gorevi"])

    @task
    def gorev_sonu_gorevi(self) -> Task:
        return Task(config=self.tasks_config["gorev_sonu_gorevi"])

    # ------------------------------------------------------------------
    # CREW
    # ------------------------------------------------------------------

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
            manager_agent=self.orchestrator(),
        )
