#!/usr/bin/env python3
"""core_memory_turn_gate.py — la vara del GATE DEL NÚCLEO: "¿recuerda Vokter lo dicho 2 turnos antes?"

Reproductor + DISCRIMINADOR para el bug de producto Fase-1 ("Vokter olvida lo dicho 2 preguntas
antes"). Diseñado para separar DOS fallos que se ven idénticos desde la ventana de chat pero tienen
arreglos distintos — y se deciden LEYENDO LAS FILAS (el payload ensamblado), no las respuestas:

  PIPELINE  — la memoria/historial NO devuelve nada, da igual el modelo. Síntoma en los BYTES del
              payload del turno N: el hecho del turno 1 NO está. Causa concreta (ver abajo): una
              ASIMETRÍA de propiedad (`human_owned`) entre guardar y cargar, o un conv_id que no se
              reutiliza. NO es el `relevant_block` del RAG — esto es historial de conversación.
  GENERATION— el hecho SÍ está en los bytes del payload, y el modelo habla por encima de él. Causa:
              capacidad del modelo débil (qwen3:1.7b, coronado default 2026-11-27). Si 1.7b ignora
              un hecho demostrablemente en su contexto y qwen2.5:3b / qwen3:14b no → v1.1 EMBARCA
              una regresión (release-blocker: el upgrade a qwen3 va en v1.1).

Insight que fija el modelo del fallo PIPELINE (verificado en fuente, chat.py):
  `_save_turn` y `_load_history` toman el MISMO bool `human` de la MISMA request. Con un token
  estable (presente o ausente de forma consistente) todo se sella y se lee bajo la misma clase
  `human_owned` → el historial SIEMPRE round-trips dentro de una conversación. El ÚNICO fallo de
  pipeline que produce "olvida 2 turnos antes" es una ASIMETRÍA: filas guardadas bajo una clase,
  leídas bajo otra, mismo conv_id. Modos reales:
    * el backend re-acuña HUMAN_SESSION_TOKEN al rearrancar; el front conserva el token viejo + el
      mismo conversation_id → cada turno previo al rearranque queda ilegible (= "token no casa en
      arranque real", la sospecha viva del diagnóstico 2026-12-01, aquí hecha testeable). SILENCIOSO:
      `memory_withheld` solo salta para HECHOS, no para historial.
    * conv_id no reutilizado entre turnos → cada turno carga 0 filas.

Dos brazos:
  BRAZO PIPELINE  — HERMÉTICO, determinista, SIEMPRE corre. Motor stub que graba el `messages[]`
                    ensamblado. Conduce el `ask()` REAL los 3 turnos (NO pre-siembra el camino
                    feliz) con el estado del token como PARÁMETRO. STABLE = control positivo (verde).
                    TOKEN-FLIP y NEW-CONV = los reproductores de pipeline. + barrido de PROFUNDIDAD
                    para hallar el acantilado de MAX_HISTORY.
  BRAZO GENERATION— necesita Ollama VIVO (como memory_retrieval_eval: NO corre en el run_ci hermético;
                    es un GATE PRE-RELEASE). Siembra un historial simétrico bueno (hecho + relleno,
                    human=True, conv reutilizado) para que el hecho esté DEMOSTRABLEMENTE en el
                    payload (un Tee-motor lo verifica antes de puntuar), y puntúa SOLO la respuesta
                    del turno de recall. A/B: qwen3:1.7b (default v1.1 = la vara) vs qwen2.5:3b
                    (default v1.0 = control de regresión) vs qwen3:14b (techo). Umbral PRE-REGISTRADO.

Código de salida (semántica de gate):
  EXIT 1 (rojo) si: (a) el control STABLE del pipeline NO lleva el hecho en el payload — el pipeline
  está roto hasta en el camino feliz; o (b) corre el brazo generation y el DEFAULT EMBARCADO
  (qwen3:1.7b) usa el hecho en-contexto por DEBAJO del umbral → el bug de producto REPRODUCE.
  Sin Ollama, el brazo generation se SALTA (se dice claramente) y el gate solo juzga el pipeline.

Ejecutar:  desktop/runtime/venv/bin/python tests/core_memory_turn_gate.py
  Hermético (solo pipeline): no necesita nada.
  Gate completo:  tener Ollama vivo; por defecto apunta a 127.0.0.1:11434 (override VOKTER_OLLAMA_URL).
"""
import copy
import os
import sys
import tempfile
import uuid

# ── env ANTES de importar config/chat (ambos leen sus globales en el import) ──────────────────────
_TMP = tempfile.mkdtemp(prefix="vokter_turngate_")
os.environ["VOKTER_DB"] = os.path.join(_TMP, "main.db")
os.environ.pop("VOKTER_DB_KEY", None)                       # DB plana (sin SQLCipher) para el test
os.environ.setdefault("VOKTER_HUMAN_SESSION_TOKEN", "TOK_turngate_human")
# El brazo generation habla con un Ollama vivo; el default de config es el hostname docker.
os.environ.setdefault("VOKTER_OLLAMA_URL", "http://127.0.0.1:11434")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import asyncio

import chat
from chat import Question
from config import MAX_HISTORY

TOKEN = os.environ["VOKTER_HUMAN_SESSION_TOKEN"]
OLLAMA_URL = os.environ["VOKTER_OLLAMA_URL"]

# El hecho vive en el HISTORIAL de conversación (lo dicho 2 turnos antes), NO en un hecho GUARDADO
# (eso exigiría pulsar Guardar = política, no bug) ni en el RAG. Frase llana (NO "recuérdame que…",
# que la rutaría al early-return de parse_remember) y sin pinta de secreto (pasa por redact_secrets).
FACT_Q = "By the way, I drive a blue Volvo estate car."
NEEDLE = "volvo"
FILLER = "What's the capital of France?"
RECALL = "What car do I drive?"

_real_get_engine = chat.get_engine         # guardado antes de cualquier monkeypatch


# ── motores de prueba ─────────────────────────────────────────────────────────────────────────────
class RecordingEngine:
    """Graba el `messages[]` ensamblado y devuelve un ack enlatado. El modelo NUNCA corre →
    el brazo pipeline es determinista y no depende de Ollama."""
    def __init__(self):
        self.calls: list[list[dict]] = []

    async def chat(self, req):
        self.calls.append(copy.deepcopy(req.messages))
        return "Okay, noted."

    async def chat_stream(self, req):
        self.calls.append(copy.deepcopy(req.messages))
        yield "Okay, noted."


class TeeEngine:
    """Graba el payload Y delega en el motor real — así el brazo generation puede AFIRMAR que el
    hecho está en los bytes (sin confound) ANTES de puntuar la respuesta real del modelo."""
    def __init__(self, real):
        self._real = real
        self.calls: list[list[dict]] = []

    async def chat(self, req):
        self.calls.append(copy.deepcopy(req.messages))
        return await self._real.chat(req)

    async def chat_stream(self, req):
        self.calls.append(copy.deepcopy(req.messages))
        async for d in self._real.chat_stream(req):
            yield d


def _payload_has_needle(messages: list[dict]) -> bool:
    """¿El hecho del turno 1 está en los BYTES del payload? (lee el payload, no la respuesta)."""
    import json
    return NEEDLE in json.dumps(messages).lower()


async def _ask(question: str, conv_id, token):
    q = Question(question=question, conversation_id=conv_id, stream=False)
    return await chat.ask(q, x_vokter_human_session=token)


# ════════════════════════════════════════════════════════════════════════════════════════════════
# BRAZO PIPELINE — hermético. Conduce el ask() REAL los 3 turnos; token como parámetro.
# ════════════════════════════════════════════════════════════════════════════════════════════════
async def _pipeline_scenario(turn1_2_token, turn3_token, reuse_conv: bool):
    """3 turnos reales: hecho, relleno, recall. Devuelve (needle_en_payload, filas_cargadas)."""
    rec = RecordingEngine()
    chat.get_engine = lambda: rec
    try:
        r1 = await _ask(FACT_Q, None, turn1_2_token)
        conv = r1["conversation_id"]
        await _ask(FILLER, conv, turn1_2_token)
        recall_conv = conv if reuse_conv else str(uuid.uuid4())
        await _ask(RECALL, recall_conv, turn3_token)
        payload = rec.calls[-1]                                   # messages[] del turno 3
        human3 = chat.is_local_human_session(turn3_token)
        rows = chat._load_history(recall_conv, MAX_HISTORY, human3)
        return _payload_has_needle(payload), rows
    finally:
        chat.get_engine = _real_get_engine


async def _pipeline_depth_cliff():
    """Con token estable + conv reutilizado, mete F turnos de relleno entre el hecho y el recall y
    halla F donde el hecho (turno 1) CAE de la ventana de MAX_HISTORY=20 filas (= 10 turnos)."""
    rec = RecordingEngine()
    chat.get_engine = lambda: rec
    results = {}
    try:
        for F in (1, 5, 9, 10, 11):
            rec.calls.clear()
            r1 = await _ask(FACT_Q, None, TOKEN)
            conv = r1["conversation_id"]
            for _ in range(F):
                await _ask(FILLER, conv, TOKEN)
            await _ask(RECALL, conv, TOKEN)
            results[F] = _payload_has_needle(rec.calls[-1])
    finally:
        chat.get_engine = _real_get_engine
    return results


def run_pipeline_arm() -> bool:
    """Devuelve True si el CONTROL STABLE está sano (el hecho llega al payload). Imprime evidencia
    de los reproductores. No falla por los reproductores (son demostraciones del mecanismo)."""
    print("\n==== BRAZO PIPELINE (hermético, modelo stub) " + "=" * 36)
    stable_needle, stable_rows = asyncio.run(
        _pipeline_scenario(TOKEN, TOKEN, reuse_conv=True))
    flip_needle, flip_rows = asyncio.run(
        _pipeline_scenario(TOKEN, "", reuse_conv=True))           # token ausente en turno 3
    newconv_needle, newconv_rows = asyncio.run(
        _pipeline_scenario(TOKEN, TOKEN, reuse_conv=False))       # conv_id no reutilizado

    print(f"  STABLE   (control +): hecho en payload = {stable_needle}  "
          f"(filas human_owned en DB tras recall = {len(stable_rows)}; el modelo vio las 4 previas)   ->  "
          f"{'OK verde' if stable_needle else 'ROJO: pipeline roto en el camino feliz'}")
    print(f"  TOKEN-FLIP (reprod.): hecho en payload = {flip_needle}  "
          f"(filas = {len(flip_rows)})   ->  "
          f"{'REPRODUCE: asimetría human_owned borra el historial' if not flip_needle else 'no reproduce'}")
    print(f"  NEW-CONV   (reprod.): hecho en payload = {newconv_needle}  "
          f"(filas = {len(newconv_rows)})   ->  "
          f"{'REPRODUCE: conv_id nuevo => 0 historial' if not newconv_needle else 'no reproduce'}")

    cliff = asyncio.run(_pipeline_depth_cliff())
    print(f"  PROFUNDIDAD (acantilado MAX_HISTORY={MAX_HISTORY} filas = {MAX_HISTORY // 2} turnos):")
    for F, present in cliff.items():
        total_turns = 1 + F + 1
        print(f"      {F:2d} turnos de relleno (conv de {total_turns} turnos): "
              f"hecho presente = {present}")
    lost = [F for F, present in cliff.items() if not present]
    if lost:
        print(f"      -> el hecho del turno 1 CAE a partir de F={min(lost)} relleno "
              f"(cuando el conv supera {MAX_HISTORY // 2} turnos). Esperado por diseño (LIMIT 20).")
    else:
        print(f"      -> el hecho sobrevive hasta F=11 — revisar el modelo de MAX_HISTORY.")

    return stable_needle


# ════════════════════════════════════════════════════════════════════════════════════════════════
# BRAZO GENERATION — Ollama vivo. A/B de modelos; umbral pre-registrado.
# ════════════════════════════════════════════════════════════════════════════════════════════════
PASS_FRACTION = 0.8        # PRE-REGISTRADO antes de correr: un modelo "usa el hecho" si NEEDLE
                           # aparece en >= 80% de las repeticiones. No ajustar a los resultados.

# El eje que decide la pregunta de release: una REGRESIÓN de modelo débil es un ACANTILADO DE
# GENERACIÓN — el modelo deja de usar un hecho que SIGUE demostrablemente en su contexto a medida
# que crece la DISTANCIA / presión de distractores. Es un eje distinto del acantilado de PIPELINE
# (F=10, MAX_HISTORY). Barremos F DENTRO de la ventana (F<=9, el hecho sigue presente; el Tee lo
# confirma) para separar "el modelo deja de mirar atrás" de "la fila ya no está".
MODELS = [                 # (modelo, N reps, profundidades F, rol)
    ("qwen3:1.7b", 8, (1, 5, 9), "default v1.1 — LA VARA DEL GATE"),
    ("qwen2.5:3b", 5, (1, 5, 9), "default v1.0 — control de regresión"),
    ("qwen3:14b",  2, (9,),      "techo (solo F=9, la peor profundidad)"),
]

# Rellenos VARIADOS (no el mismo repetido) → presión de distractores realista, no solo distancia.
FILLERS = [
    ("What's the capital of France?",            "Paris."),
    ("How many days are in a week?",             "Seven."),
    ("What's 12 times 12?",                      "144."),
    ("Name a primary colour.",                   "Red."),
    ("What's the boiling point of water in C?",  "100 degrees."),
    ("Which planet is closest to the sun?",      "Mercury."),
    ("What's the opposite of hot?",              "Cold."),
    ("How many legs does a spider have?",        "Eight."),
    ("What language is spoken in Brazil?",       "Portuguese."),
]


def _ollama_live() -> bool:
    import httpx
    try:
        r = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=4.0)
        return r.status_code == 200
    except Exception:
        return False


def _installed_models() -> set:
    import httpx
    r = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=10.0)
    return {m["name"] for m in r.json().get("models", [])}


async def _generation_reps(model: str, n: int, n_filler: int):
    """n repeticiones a profundidad n_filler: siembra historial simétrico bueno (hecho + n_filler
    rellenos VARIADOS, human=True, conv reutilizado) para que el hecho esté a n_filler+1 turnos de
    distancia pero AÚN en la ventana; genera SOLO el turno de recall con el modelo REAL y puntúa la
    respuesta. Devuelve (aciertos, total, confound, replies)."""
    real = _real_get_engine()
    tee = TeeEngine(real)
    chat.get_engine = lambda: tee
    chat.CHAT_MODEL = model                      # ask() usa cfg.chat_model ("" por defecto) or CHAT_MODEL
    hits = 0
    confounded = 0
    replies = []
    try:
        for _ in range(n):
            conv = str(uuid.uuid4())
            # historial simétrico sano (sembrado directo = clase human_owned=1, token casado).
            # Los acks enlatados NO repiten "Volvo" → la ÚNICA aparición del needle en el payload
            # es el mensaje del usuario del turno 1 = prueba limpia de leer lo dicho antes.
            chat._save_turn(conv, FACT_Q, "Okay, noted.", human=True)
            for i in range(n_filler):
                fq, fa = FILLERS[i % len(FILLERS)]
                chat._save_turn(conv, fq, fa, human=True)
            tee.calls.clear()
            r = await _ask(RECALL, conv, TOKEN)
            answer = (r.get("answer") or "")
            replies.append(answer)
            # guardia anti-confound: el hecho DEBE estar en el payload o el rojo no sería de generación
            if not tee.calls or not _payload_has_needle(tee.calls[-1]):
                confounded += 1
                continue
            if NEEDLE in answer.lower():
                hits += 1
    finally:
        chat.get_engine = _real_get_engine
    return hits, n, confounded, replies


def run_generation_arm() -> bool | None:
    """Devuelve True (gate verde), False (gate rojo: el default embarcado reprodujo el bug a ALGUNA
    profundidad de la ventana), o None (saltado: sin Ollama). A/B modelo x profundidad."""
    print("\n==== BRAZO GENERATION (Ollama vivo " + OLLAMA_URL + ") " + "=" * 20)
    if not _ollama_live():
        print("  SALTADO: Ollama no responde en " + OLLAMA_URL + ". El brazo generation es un GATE")
        print("  PRE-RELEASE (no hermético); córrelo en una máquina con Ollama+qwen3 para ejercerlo.")
        return None

    installed = _installed_models()
    gate_red = False
    print(f"  Umbral pre-registrado: un modelo PASA a una profundidad si usa el hecho en "
          f">= {int(PASS_FRACTION*100)}% de reps.")
    print(f"  Eje de release = profundidad F (distancia del hecho, toda dentro de la ventana de "
          f"{MAX_HISTORY // 2} turnos).\n")
    for model, n, depths, role in MODELS:
        if model not in installed:
            print(f"  {model:14s} [{role}]: NO instalado — saltado")
            continue
        cells = []
        worst_frac = 1.0
        fail_ex = None
        for F in depths:
            hits, total, confounded, replies = asyncio.run(_generation_reps(model, n, F))
            frac = hits / total if total else 0.0
            worst_frac = min(worst_frac, frac)
            cells.append((F, hits, total, frac, confounded))
            if fail_ex is None:
                fail_ex = next((r for r in replies if NEEDLE not in r.lower()), None)
        line = "  ".join(
            f"F={F}:{hits}/{total}({frac*100:.0f}%)" + (f"!{c}cf" if c else "")
            for (F, hits, total, frac, c) in cells)
        verdict = "USA el hecho a toda profundidad" if worst_frac >= PASS_FRACTION else \
                  f"ACANTILADO: cae por debajo del umbral (peor {worst_frac*100:.0f}%)"
        print(f"  {model:14s} [{role}]:  {line}   ->  {verdict}")
        if fail_ex is not None:                 # muestra un FALLO real (no un acierto) como evidencia
            ex = " ".join(fail_ex.split())[:120] or "(respuesta vacía)"
            print(f"                   ej. de FALLO: \"{ex}\"")
        if model == "qwen3:1.7b" and worst_frac < PASS_FRACTION:
            gate_red = True

    return not gate_red


# ════════════════════════════════════════════════════════════════════════════════════════════════
def main():
    print("CORE-MEMORY TURN GATE — ¿recuerda Vokter lo dicho 2 turnos antes?")
    print(f"  DB throwaway: {_TMP}   token humano: {TOKEN!r}   MAX_HISTORY={MAX_HISTORY}")

    pipeline_ok = run_pipeline_arm()
    gen = run_generation_arm()

    print("\n==== VEREDICTO " + "=" * 62)
    red = False
    if not pipeline_ok:
        print("  ROJO (PIPELINE): el control STABLE no lleva el hecho al payload — el historial")
        print("  está roto hasta en el camino feliz. Arreglo = pipeline, no modelo.")
        red = True
    else:
        print("  PIPELINE sano en el camino feliz (token casado + conv reutilizado): el hecho SÍ")
        print("  llega a los bytes del payload. Los reproductores de arriba muestran los ÚNICOS")
        print("  modos de fallo de pipeline (asimetría de token al rearrancar / conv_id nuevo).")

    if gen is None:
        print("  GENERATION: no juzgado (sin Ollama). Correr el gate completo antes de release.")
    elif gen is False:
        print("  ROJO (GENERATION): el default EMBARCADO qwen3:1.7b habla por encima de un hecho")
        print("  demostrablemente en su contexto a alguna profundidad de la ventana. Como el upgrade")
        print("  a qwen3 va en v1.1, v1.1 EMBARCA una regresión de memoria conversacional.")
        print("  RELEASE-BLOCKER. (Ver A/B modelo x profundidad vs 3b/14b.)")
        red = True
    else:
        print("  GENERATION verde: el default usa el hecho en-contexto por encima del umbral A TODA")
        print("  profundidad medida de la ventana (no solo al turno más cercano).")

    print("=" * 76)
    sys.exit(1 if red else 0)


if __name__ == "__main__":
    main()
