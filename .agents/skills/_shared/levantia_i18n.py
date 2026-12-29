#!/usr/bin/env python3
"""Every text the scripts write into a survey, in each supported language.

The language of a run is chosen at extract.py init and stored in its state. Runs stored
without one predate the choice and are Spanish.
"""
from __future__ import annotations

from dataclasses import dataclass

DEFAULT_LANGUAGE = "es"


@dataclass(frozen=True)
class Texts:
    code: str
    name: str

    # survey layout
    guide_file: str
    guide_sections: tuple[str, ...]
    sheet_sections: tuple[str, ...]
    glossary_sections: tuple[str, ...]
    questions_sections: tuple[str, ...]
    open_questions_section: str
    trace_section: str
    derived_mark: str
    confirmed_mark: str
    none_found: str
    process_table_header: str
    confidence: dict[str, str]
    decision_basis: str          # decision, answer

    # traceability block
    no_references: str
    relative_paths: str          # source
    trace_header: str
    decision_origin: str         # decision
    no_source: str

    # coverage
    mandatory: str
    recommended: str
    statuses: dict[str, str]
    verdicts: dict[str, str]
    coverage_title: str          # system
    verdict: str                 # verdict
    criteria_heading: str
    criteria_header: str
    gaps_heading: str
    figures_heading: str
    figures_header: str
    figures: tuple[str, ...]
    without_claims_heading: str
    skipped_heading: str
    none_item: str

    # closing report
    validity: dict[str, str]
    cross_cutting: str
    outside_processes: str
    derived_item: str            # claim, statement, basis
    closing_title: str           # system
    closing_verdict: str         # verdict
    closing_run: str             # run, date
    closing_sources: str         # source, documents, batches
    summary_heading: str
    summary_facts: str           # declared, derived, confirmed, facts
    summary_decisions: str       # asked, followed, deferred
    summary_questions: str       # questions
    summary_processes: str       # processes, weak
    origin_heading: str
    origin_intro: str
    origin_header: str
    origin_total: str
    derived_heading: str
    derived_intro: str
    derived_header: str
    derived_none: str
    decisions_heading: str
    decisions_header: str
    confirmed_outcome: str       # claim
    open_outcome: str
    not_recommended_legend: str
    decisions_none: str
    deferred_intro: str
    deferred_header: str
    pending_heading: str
    none: str
    quality_heading: str
    quality_claims: str          # total, technical, share, excluded
    quality_contradictions: str  # count
    quality_validity: str        # items
    quality_without_claims: str  # count
    quality_skipped: str         # count
    coverage_heading: str
    coverage_detail: str         # verdict, report
    all_criteria_met: str
    requests_heading: str
    no_requests: str
    appendix_heading: str
    appendix_link: str
    percent: str                 # value


SPANISH = Texts(
    code="es",
    name="Spanish",
    guide_file="guia-funcional.md",
    guide_sections=(
        "Qué problema resuelve",
        "Actores y responsabilidades",
        "Recorrido general y puntos de decisión",
        "Mapa de procesos",
        "Magnitudes y alcance de lo observado",
        "Cómo leer este levantamiento",
        "Limitaciones de las fuentes",
        "Trazabilidad",
    ),
    sheet_sections=(
        "Propósito y alcance",
        "Actores",
        "Recorrido",
        "Reglas de negocio",
        "Excepciones y recuperación",
        "Datos y estados",
        "Integraciones",
        "Tareas programadas",
        "Preguntas abiertas",
        "Trazabilidad",
    ),
    glossary_sections=("Términos", "Trazabilidad"),
    questions_sections=("Preguntas abiertas", "Trazabilidad"),
    open_questions_section="Preguntas abiertas",
    trace_section="Trazabilidad",
    derived_mark="(deducido)",
    confirmed_mark="(confirmado)",
    none_found="No se identifican en las fuentes.",
    process_table_header="| Proceso | Ficha | Propósito |",
    confidence={"declared": "declarado", "derived": "deducido", "hypothesis": "hipótesis",
                "confirmed": "confirmado"},
    decision_basis="Decisión {decision}: {answer}",
    no_references="_Sin referencias en este documento._",
    relative_paths="Rutas relativas al conjunto de fuentes `{source}`.",
    trace_header="| Ref | Confianza | Origen |",
    decision_origin="Decisión {decision} (respuesta del usuario)",
    no_source="Sin fuente: inferencia del levantamiento",
    mandatory="Obligatorio",
    recommended="Recomendado",
    statuses={"MET": "Cumple", "PARTIAL": "Parcial", "NOT_MET": "No cumple", "NOT_APPLICABLE": "No aplica"},
    verdicts={"FIT": "APTO", "FIT_WITH_RESERVATIONS": "APTO CON RESERVAS", "NOT_FIT": "NO APTO"},
    coverage_title="# Informe de cobertura del levantamiento — {system}",
    verdict="**Veredicto: {verdict}**",
    criteria_heading="## Criterios",
    criteria_header="| Criterio | Descripción | Tipo | Estado | Justificación |",
    gaps_heading="## Huecos que conviene cerrar",
    figures_heading="## Cifras del levantamiento",
    figures_header="| Medida | Valor |",
    figures=(
        "Procesos documentados",
        "Afirmaciones extraídas",
        "Declaradas / deducidas / hipótesis / confirmadas",
        "Decisiones preguntadas al usuario / resueltas / dejadas abiertas",
        "Dudas dejadas abiertas por el agente sin preguntar",
        "Solo técnicas (fuera del levantamiento)",
        "Excluidas por el mapa de procesos",
        "Citadas en el levantamiento",
        "Preguntas abiertas",
        "Documentos fuente",
    ),
    without_claims_heading="## Documentos fuente sin afirmaciones",
    skipped_heading="## Ficheros no analizados",
    none_item="- Ninguno.",
    validity={"historic": "históricas", "planned": "previstas", "unknown": "de vigencia desconocida"},
    cross_cutting="Transversales",
    outside_processes="Fuera de los procesos",
    derived_item="- [{claim}] {statement} — *Por qué:* {basis}",
    closing_title="# Informe de cierre — {system}",
    closing_verdict="- **Veredicto de cobertura:** {verdict}",
    closing_run="- **Ejecución:** `{run}` · {date}",
    closing_sources="- **Fuentes:** `{source}`, {documents} documento(s), {batches} lote(s) leídos",
    summary_heading="## Resumen",
    summary_facts="- De lo que afirma el levantamiento, {declared} lo dicen las fuentes, {derived} lo he deducido "
                  "y {confirmed} lo has confirmado tú ({facts} afirmaciones citadas).",
    summary_decisions="- Te he hecho {asked} pregunta(s); seguiste la recomendación en {followed}. He dejado "
                      "{deferred} duda(s) abiertas sin preguntar porque no cambiaban el levantamiento.",
    summary_questions="- Quedan {questions} pregunta(s) abiertas para quien conoce el sistema.",
    summary_processes="- {processes} proceso(s) documentados. {weak} criterio(s) de cobertura con huecos.",
    origin_heading="## 1. Qué viene de las fuentes y qué no",
    origin_intro="Afirmaciones citadas en cada ficha según su origen.",
    origin_header="| Proceso | Fuentes | Deducido | Confirmado por ti | Preguntas abiertas |",
    origin_total="**Total (todo el levantamiento)**",
    derived_heading="## 2. Lo que he deducido",
    derived_intro="Cada deducción con su motivo está en el [anexo A](#anexo-a-deducciones). Por proceso:",
    derived_header="| Proceso | Deducciones |",
    derived_none="No hay deducciones: todo lo citado lo dicen las fuentes o lo has confirmado tú.",
    decisions_heading="## 3. Decisiones",
    decisions_header="| Decisión | Pregunta | Recomendé | Elegiste | Resultado |",
    confirmed_outcome="Confirmado ({claim})",
    open_outcome="Pregunta abierta",
    not_recommended_legend="⚠ marca las respuestas distintas de la recomendada.",
    decisions_none="No ha hecho falta preguntarte nada.",
    deferred_intro="Dudas que dejé abiertas sin preguntar:",
    deferred_header="| Decisión | Afirmaciones | Motivo |",
    pending_heading="## 4. Preguntas abiertas pendientes",
    none="Ninguna.",
    quality_heading="## 5. Calidad de las fuentes",
    quality_claims="- Afirmaciones extraídas: {total}; solo técnicas: {technical} ({share}); excluidas por el "
                   "mapa: {excluded}.",
    quality_contradictions="- Contradicciones entre fuentes tratadas: {count}.",
    quality_validity="- Afirmaciones de negocio {items}.",
    quality_without_claims="- Documentos sin ninguna afirmación: {count}.",
    quality_skipped="- Ficheros no analizados: {count}.",
    coverage_heading="## 6. Cobertura",
    coverage_detail="**{verdict}**. Detalle en el [informe de cobertura]({report}).",
    all_criteria_met="Todos los criterios se cumplen.",
    requests_heading="## 7. Qué documentación pedir",
    no_requests="Nada: la cobertura es completa.",
    appendix_heading="## Anexo A. Deducciones",
    appendix_link="anexo-a-deducciones",
    percent="{value} %",
)

ENGLISH = Texts(
    code="en",
    name="English",
    guide_file="functional-guide.md",
    guide_sections=(
        "Problem it solves",
        "Actors and responsibilities",
        "End-to-end flow and decision points",
        "Process map",
        "Magnitudes and observed scope",
        "How to read this survey",
        "Limitations of the sources",
        "Traceability",
    ),
    sheet_sections=(
        "Purpose and scope",
        "Actors",
        "Flow",
        "Business rules",
        "Exceptions and recovery",
        "Data and states",
        "Integrations",
        "Scheduled tasks",
        "Open questions",
        "Traceability",
    ),
    glossary_sections=("Terms", "Traceability"),
    questions_sections=("Open questions", "Traceability"),
    open_questions_section="Open questions",
    trace_section="Traceability",
    derived_mark="(derived)",
    confirmed_mark="(confirmed)",
    none_found="None identified in the sources.",
    process_table_header="| Process | Sheet | Purpose |",
    confidence={"declared": "declared", "derived": "derived", "hypothesis": "hypothesis",
                "confirmed": "confirmed"},
    decision_basis="Decision {decision}: {answer}",
    no_references="_No references in this document._",
    relative_paths="Paths relative to the source set `{source}`.",
    trace_header="| Ref | Confidence | Origin |",
    decision_origin="Decision {decision} (user's answer)",
    no_source="No source: inferred by the survey",
    mandatory="Mandatory",
    recommended="Recommended",
    statuses={"MET": "Met", "PARTIAL": "Partial", "NOT_MET": "Not met", "NOT_APPLICABLE": "Not applicable"},
    verdicts={"FIT": "FIT", "FIT_WITH_RESERVATIONS": "FIT WITH RESERVATIONS", "NOT_FIT": "NOT FIT"},
    coverage_title="# Survey coverage report — {system}",
    verdict="**Verdict: {verdict}**",
    criteria_heading="## Criteria",
    criteria_header="| Criterion | Description | Type | Status | Justification |",
    gaps_heading="## Gaps worth closing",
    figures_heading="## Survey figures",
    figures_header="| Measure | Value |",
    figures=(
        "Processes documented",
        "Claims extracted",
        "Declared / derived / hypotheses / confirmed",
        "Decisions asked to the user / resolved / kept open",
        "Doubts kept open by the agent without asking",
        "Technical only (outside the survey)",
        "Excluded by the process map",
        "Cited in the survey",
        "Open questions",
        "Source documents",
    ),
    without_claims_heading="## Source documents without claims",
    skipped_heading="## Files not analysed",
    none_item="- None.",
    validity={"historic": "historic", "planned": "planned", "unknown": "of unknown validity"},
    cross_cutting="Cross-cutting",
    outside_processes="Outside the processes",
    derived_item="- [{claim}] {statement} — *Why:* {basis}",
    closing_title="# Closing report — {system}",
    closing_verdict="- **Coverage verdict:** {verdict}",
    closing_run="- **Run:** `{run}` · {date}",
    closing_sources="- **Sources:** `{source}`, {documents} document(s), {batches} batch(es) read",
    summary_heading="## Summary",
    summary_facts="- Of what the survey states, {declared} is said by the sources, {derived} I deduced and "
                  "{confirmed} you confirmed ({facts} cited statements).",
    summary_decisions="- I asked you {asked} question(s); you followed the recommendation in {followed}. I kept "
                      "{deferred} doubt(s) open without asking because they did not change the survey.",
    summary_questions="- {questions} open question(s) remain for whoever knows the system.",
    summary_processes="- {processes} process(es) documented. {weak} coverage criterion(s) with gaps.",
    origin_heading="## 1. What comes from the sources and what does not",
    origin_intro="Statements cited in each sheet by origin.",
    origin_header="| Process | Sources | Derived | Confirmed by you | Open questions |",
    origin_total="**Total (whole survey)**",
    derived_heading="## 2. What I deduced",
    derived_intro="Every deduction with its reason is in [appendix A](#appendix-a-deductions). By process:",
    derived_header="| Process | Deductions |",
    derived_none="There are no deductions: everything cited is said by the sources or was confirmed by you.",
    decisions_heading="## 3. Decisions",
    decisions_header="| Decision | Question | I recommended | You chose | Result |",
    confirmed_outcome="Confirmed ({claim})",
    open_outcome="Open question",
    not_recommended_legend="⚠ marks answers that differ from the recommendation.",
    decisions_none="There was nothing to ask you.",
    deferred_intro="Doubts I kept open without asking:",
    deferred_header="| Decision | Claims | Reason |",
    pending_heading="## 4. Pending open questions",
    none="None.",
    quality_heading="## 5. Source quality",
    quality_claims="- Claims extracted: {total}; technical only: {technical} ({share}); excluded by the map: "
                   "{excluded}.",
    quality_contradictions="- Contradictions between sources handled: {count}.",
    quality_validity="- Business claims {items}.",
    quality_without_claims="- Documents without any claim: {count}.",
    quality_skipped="- Files not analysed: {count}.",
    coverage_heading="## 6. Coverage",
    coverage_detail="**{verdict}**. Details in the [coverage report]({report}).",
    all_criteria_met="Every criterion is met.",
    requests_heading="## 7. What documentation to ask for",
    no_requests="Nothing: coverage is complete.",
    appendix_heading="## Appendix A. Deductions",
    appendix_link="appendix-a-deductions",
    percent="{value}%",
)

LANGUAGES = {texts.code: texts for texts in (SPANISH, ENGLISH)}


def language_of(state: dict) -> str:
    return state.get("language", DEFAULT_LANGUAGE)


def texts(state: dict) -> Texts:
    return LANGUAGES[language_of(state)]
