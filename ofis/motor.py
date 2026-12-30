"""Isi planlar, CrewAI ekibine dagitir ve olanlari olay olarak yayinlar."""
import json
import re
import threading
import time
import uuid
from datetime import datetime

from . import ayarlar
from .ayarlar import Ajan, Ekip, llm_yap, varsayilan_model
from crewai import Agent, Crew, Process, Task
from crewai.events import crewai_event_bus
from crewai.events.types.llm_events import LLMCallCompletedEvent
from crewai.events.types.tool_usage_events import (
    ToolUsageErrorEvent, ToolUsageFinishedEvent, ToolUsageStartedEvent)

from .araclar import arac_yap, dosyalar

EN_COK_ADIM = 6


class Durduruldu(Exception):
    pass


class PlanHatasi(Exception):
    pass


def plan_coz(metin: str, ekip: Ekip) -> list[dict]:
    """Mudurun cevabindaki JSON plani okur ve dogrular."""
    m = re.search(r"\{.*\}", metin or "", re.S)
    if not m:
        raise PlanHatasi("Cevapta JSON yok")
    try:
        adimlar = json.loads(m.group())["adimlar"]
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        raise PlanHatasi(f"JSON okunamadı: {e}") from e
    if not isinstance(adimlar, list) or not 1 <= len(adimlar) <= EN_COK_ADIM:
        raise PlanHatasi(f"Adım sayısı 1 ile {EN_COK_ADIM} arasında olmalı")
    kimlikler = {a.id for a in ekip.ajanlar}
    plan = []
    for i, a in enumerate(adimlar, 1):
        if not isinstance(a, dict) or a.get("ajan") not in kimlikler:
            raise PlanHatasi(f"{i}. adımda bilinmeyen ajan")
        gorev = str(a.get("gorev") or "").strip()
        if not gorev:
            raise PlanHatasi(f"{i}. adımda görev boş")
        girdi = a.get("girdiler") or []
        if not isinstance(girdi, list) or any(type(g) is not int or not 1 <= g < i for g in girdi):
            # Kucuk modeller numaralari sik karistirir: eksik baglam yerine hepsini ver.
            girdi = list(range(1, i))
        plan.append({
            "ajan": a["ajan"], "gorev": gorev, "girdiler": sorted(set(girdi)),
            "cikti": str(a.get("cikti") or "Görevin eksiksiz sonucu").strip(),
        })
    return plan


class Is:
    def __init__(self, istek: str, ekip: Ekip, plan: list[dict] | None = None, bitince=None):
        # plan verilirse mudur planlamaz; bitince(sonuclar) teslim metnini dondurur.
        self.hazir_plan, self.bitince = plan, bitince
        self.id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
        self.istek, self.ekip = istek, ekip
        self.klasor = ayarlar.VERI / "isler" / self.id
        self.dosya_klasoru = self.klasor / "dosyalar"
        self.dosya_klasoru.mkdir(parents=True)
        self.durum = "calisiyor"
        self.olaylar: list[dict] = []
        self.dur = threading.Event()
        self.token = 0
        self.rapor = ""
        self._kilit = threading.Lock()
        self.rol_id = {a.rol.strip(): a.id for a in ekip.ajanlar}

    def yay(self, tur: str, **veri):
        with self._kilit:
            self.olaylar.append({"no": len(self.olaylar), "tur": tur,
                                 "saat": time.strftime("%H:%M:%S"), **veri})

    def kaydet(self):
        (self.klasor / "is.json").write_text(json.dumps({
            "id": self.id, "istek": self.istek, "durum": self.durum, "token": self.token,
            "rapor": self.rapor, "olaylar": self.olaylar,
        }, ensure_ascii=False, indent=1), encoding="utf-8")

    def _kontrol(self):
        if self.dur.is_set():
            raise Durduruldu

    # --- mudur ---
    def _mudur_sor(self, soru: str) -> str:
        m = self.ekip.mudur
        cevap = llm_yap(m.model).call([
            {"role": "system", "content": f"Sen {m.rol} rolündesin. Hedefin: {m.hedef}\n{m.gecmis}\nTürkçe yaz."},
            {"role": "user", "content": soru},
        ])
        cevap = str(cevap or "").strip()
        # Kucuk modeller cevabin tamamini kod blogu icine alabiliyor.
        if m2 := re.fullmatch(r"```(?:markdown|md)?\s*\n(.*?)\n?```", cevap, re.S):
            cevap = m2.group(1).strip()
        if not cevap:
            raise RuntimeError("Model boş cevap döndürdü")
        return cevap

    def _planla(self) -> list[dict]:
        kadro = "\n".join(
            f"- {a.id}: {a.rol}. {a.hedef} (araçlar: {', '.join(a.araclar) or 'yok'})"
            for a in self.ekip.ajanlar)
        soru = f"""Aşağıdaki işi ekibine dağıt.

EKİP:
{kadro}

İŞ:
{self.istek}

Kurallar: İşi en az sayıda adımla bitir (en çok {EN_COK_ADIM}). Kısa bir metin gibi basit işler TEK adımdır.
Yalnızca dosyaya kaydetmek için ayrı adım açma; işi yapan ajan kaydeder.
Her görevi, işi hiç görmemiş biri anlayacak kadar açık yaz. "girdiler", sonucuna ihtiyaç duyulan
ÖNCEKİ adımların numaralarıdır (ilk adım 1). Bir dosyayı ancak dosya_yaz aracı olan ajan yazabilir.

Yalnızca şu biçimde JSON döndür:
{{"adimlar": [{{"ajan": "ajan_id", "gorev": "ne yapacak", "cikti": "beklenen sonuç", "girdiler": []}},
{{"ajan": "baska_ajan_id", "gorev": "1. adımın sonucuyla ne yapacak", "cikti": "beklenen sonuç", "girdiler": [1]}}]}}"""
        ek = ""
        for _ in range(2):
            self._kontrol()
            try:
                return plan_coz(self._mudur_sor(soru + ek), self.ekip)
            except PlanHatasi as e:
                hata = e
                ek = f"\n\nÖnceki cevabın geçersizdi: {e}. Yalnızca geçerli JSON döndür."
        raise RuntimeError(f"Müdür geçerli bir plan çıkaramadı: {hata}")

    # --- ekip ---
    def _ekibi_calistir(self, plan: list[dict]) -> list[str]:
        araclar = arac_yap(self.dosya_klasoru)
        tanim: dict[str, Ajan] = {a.id: a for a in self.ekip.ajanlar}
        ajanlar = {
            i: Agent(role=t.rol, goal=t.hedef, backstory=t.gecmis + "\nHer zaman Türkçe yaz.",
                     tools=[araclar[x] for x in t.araclar], llm=llm_yap(t.model),
                     allow_delegation=False, max_iter=10, verbose=False)
            for i, t in tanim.items() if i in {p["ajan"] for p in plan}}
        gorevler: list[Task] = []
        sonuclar: list[str] = []

        def basla(i):
            self.yay("adim_basladi", adim=i + 1, ajan=plan[i]["ajan"], metin=plan[i].get("ozet") or plan[i]["gorev"])

        def bitti(cikti):
            i = len(sonuclar)
            sonuclar.append(cikti.raw)
            self.yay("adim_bitti", adim=i + 1, ajan=plan[i]["ajan"], metin=cikti.raw)
            self._kontrol()
            if i + 1 < len(plan):
                basla(i + 1)

        for p in plan:
            gorevler.append(Task(
                description=(f"SENİN GÖREVİN: {p['gorev']}\n\nYalnızca bu görevi yap ve kısa tut. İşin kalanını ekip "
                             f"arkadaşların yapacak; onların kısmını yapma, görevinde istenmiyorsa dosya yazma.\n"
                             f"Bilgi için müşterinin asıl isteği: {self.istek}"),
                expected_output=p["cikti"], agent=ajanlar[p["ajan"]],
                context=[gorevler[g - 1] for g in p["girdiler"]]))
        basla(0)
        Crew(agents=list(ajanlar.values()), tasks=gorevler, process=Process.sequential,
             task_callback=bitti, verbose=False).kickoff()
        return sonuclar

    def _teslim(self, plan, sonuclar) -> str:
        if len(sonuclar) == 1:
            return sonuclar[0]
        self.yay("mudur", metin="Sonuçları birleştiriyor")
        ad = {a.id: a.ad for a in self.ekip.ajanlar}
        bolum = "\n\n".join(f"### {i}. {ad[p['ajan']]}: {p['gorev']}\n{s}"
                            for i, (p, s) in enumerate(zip(plan, sonuclar), 1))
        return self._mudur_sor(
            f"Müşterinin isteği:\n{self.istek}\n\nEkibin sonuçları:\n{bolum}\n\n"
            f"Üretilen dosyalar: {', '.join(dosyalar(self.dosya_klasoru)) or 'yok'}\n\n"
            "Müşteriye verilecek son teslimi Markdown olarak yaz. İstenen içeriğin tamamını ver, "
            "yeni bilgi uydurma, ekibin belirttiği eksikleri ve belirsizlikleri gizleme.")

    def calistir(self):
        try:
            self.yay("basladi", metin=self.istek, model=varsayilan_model(),
                     ekip=self.ekip.model_dump() if self.hazir_plan else None)
            if self.hazir_plan:
                plan = self.hazir_plan
            else:
                self.yay("mudur", metin="İşi planlıyor")
                plan = self._planla()
            self.yay("plan", adimlar=plan)
            self._kontrol()
            sonuclar = self._ekibi_calistir(plan)
            self._kontrol()
            self.rapor = self.bitince(sonuclar) if self.bitince else self._teslim(plan, sonuclar)
            (self.klasor / "rapor.md").write_text(self.rapor, encoding="utf-8")
            self.durum = "bitti"
        except Exception as e:
            self.durum = "durduruldu" if self.dur.is_set() else "hata"
            mesaj = "İş durduruldu" if self.dur.is_set() else f"{type(e).__name__}: {e}"
            self.yay("hata", metin=mesaj[:1500])
        finally:
            crewai_event_bus.flush()
            self.yay("son", durum=self.durum, rapor=self.rapor, token=self.token,
                     dosyalar=dosyalar(self.dosya_klasoru))
            self.kaydet()


class Ofis:
    """Ayni anda tek is calistirir: CrewAI olay veriyolu surec genelinde ortaktir."""

    def __init__(self):
        self.aktif: Is | None = None
        self._kilit = threading.Lock()

        @crewai_event_bus.on(ToolUsageStartedEvent)
        def _(kaynak, o):
            self._arac(o, "arac", json.dumps(o.tool_args, ensure_ascii=False, default=str)
                       if not isinstance(o.tool_args, str) else o.tool_args)

        @crewai_event_bus.on(ToolUsageFinishedEvent)
        def _(kaynak, o):
            self._arac(o, "arac_bitti", str(o.output))

        @crewai_event_bus.on(ToolUsageErrorEvent)
        def _(kaynak, o):
            self._arac(o, "arac_hata", str(o.error))

        @crewai_event_bus.on(LLMCallCompletedEvent)
        def _(kaynak, o):
            if (i := self.aktif) and i.durum == "calisiyor" and o.usage:
                u = o.usage
                with i._kilit:
                    i.token += int(u.get("total_tokens") or
                                   (u.get("input_tokens") or 0) + (u.get("output_tokens") or 0))

    def _arac(self, o, tur, metin):
        if (i := self.aktif) and i.durum == "calisiyor":
            i.yay(tur, ajan=i.rol_id.get((o.agent_role or "").strip()), arac=o.tool_name, metin=metin[:400])

    def mesgul(self) -> bool:
        return bool(self.aktif and self.aktif.durum == "calisiyor")

    def baslat(self, istek: str, ekip: Ekip, plan=None, bitince=None) -> Is | None:
        with self._kilit:
            if self.mesgul():
                return None
            self.aktif = Is(istek, ekip, plan, bitince)
            threading.Thread(target=self.aktif.calistir, daemon=True).start()
            return self.aktif
