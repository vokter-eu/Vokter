#!/usr/bin/env python3
"""stream_turn_persistence_test.py — un turno sobrevive aunque el stream NO termine normal.

GATE DEL NÚCLEO (vara permanente). Antes del arreglo este test estaba en ROJO reproduciendo el bug
"Vokter olvida el turno que paré": los generadores SSE guardaban pregunta+respuesta JUNTAS solo al
completar, así que STOP (socket roto a propósito, main.js:369 → CancelledError) o un error del motor
descartaban el intercambio ENTERO, incluida la pregunta del usuario, que seguía en pantalla
(app.js:708-709) → pantalla y memoria en desacuerdo = olvido SELECTIVO.

Arreglo (app/chat.py `_stream_and_persist` + `_save_user_turn`/`_save_assistant_turn`): la pregunta del
usuario se persiste AL RECIBIR (antes de generar); el turno del asistente se guarda en un `finally`
exactamente una vez — sin marca al completar, o con marca de truncado si el stream se cortó. El parcial
se CONSERVA (es el texto que el usuario paró a leer) pero MARCADO con una sentinela neutral, verdadera
tanto si paró el usuario como si cayó el motor, para que el modelo lea su propio turno como incompleto.

Se decide LEYENDO LAS FILAS guardadas y el payload del turno siguiente, NO las respuestas.

Escenarios (texto + visión):
  1. NORMAL        — se agota: pregunta y respuesta guardadas, SIN marca.
  2. STOP (tokens) — el usuario para tras unos tokens: pregunta guardada; PARCIAL guardado CON marca.
  3. STOP (0 tokens) — el usuario para antes del 1er token: pregunta guardada; SIN fila de asistente.
  4. ERROR (parcial) — el motor cae a media respuesta: pregunta guardada; PARCIAL guardado CON marca.
  5. VISIÓN STOP   — el MISMO arreglo por el camino de imagen (la ruta que un refactor apresurado deja
                     caer): pregunta "[image]…" guardada; parcial CON marca.

EXIT 0 = arreglo correcto. EXIT 1 = el defecto persiste (alguna pregunta de usuario se pierde, o el
parcial no se marca). Hermético: no necesita Ollama (motor stub + capacidad de visión monkeypatched).
Ejecutar:  desktop/runtime/venv/bin/python tests/stream_turn_persistence_test.py
"""
import asyncio
import base64
import copy
import json
import os
import sys
import tempfile

_TMP = tempfile.mkdtemp(prefix="vokter_streamturn_")
os.environ["VOKTER_DB"] = os.path.join(_TMP, "main.db")
os.environ.pop("VOKTER_DB_KEY", None)
os.environ.setdefault("VOKTER_HUMAN_SESSION_TOKEN", "TOK_streamturn_human")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import chat
from chat import Question
from config import MAX_HISTORY

TOKEN = os.environ["VOKTER_HUMAN_SESSION_TOKEN"]
USER_Q = "Please remember this: my dog is named Pixel."       # frase llana, sin pinta de secreto
NEEDLE = "pixel"
FOLLOWUP_Q = "What did I just ask you to remember?"
OPEN, CLOSE = chat._TRUNC_OPEN, chat._TRUNC_CLOSE
_real_get_engine = chat.get_engine

FAILS = []
def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


class StreamStubEngine:
    def __init__(self, deltas, raise_after=None):
        self._deltas, self._raise_after = deltas, raise_after

    async def chat(self, req):
        return "".join(self._deltas)

    async def chat_stream(self, req):
        for i, d in enumerate(self._deltas):
            if self._raise_after is not None and i >= self._raise_after:
                raise RuntimeError("engine dropped mid-stream")
            yield d
            await asyncio.sleep(0)


class SlowStartEngine:
    """Bloquea ANTES del primer token → permite probar STOP con CERO tokens (la pregunta ya se guardó
    al recibir, pero no llegó nada del asistente)."""
    async def chat(self, req):
        return "late"

    async def chat_stream(self, req):
        await asyncio.sleep(30)
        yield "late"


class RecordingEngine:
    def __init__(self):
        self.last = None

    async def chat(self, req):
        self.last = copy.deepcopy(req.messages)
        return "ok"

    async def chat_stream(self, req):
        self.last = copy.deepcopy(req.messages)
        yield "ok"


def _hist(conv):
    return chat._load_history(conv, MAX_HISTORY, human=True)


def _marked(content: str) -> bool:
    """Marca de truncado = glifos sentinela AL FINAL del turno del asistente (regla de strip)."""
    return OPEN in content and content.rstrip().endswith(CLOSE)


async def _next_payload(conv):
    rec = RecordingEngine()
    chat.get_engine = lambda: rec
    try:
        await chat.ask(Question(question=FOLLOWUP_Q, conversation_id=conv, stream=False),
                       x_vokter_human_session=TOKEN)
    finally:
        chat.get_engine = _real_get_engine
    return rec.last


async def _drive_stream(q, engine):
    """Agota el stream del todo (NORMAL / ERROR-con-frame-de-error)."""
    chat.get_engine = lambda: engine
    try:
        resp = await chat.ask(q, x_vokter_human_session=TOKEN)
        async for _ in resp.body_iterator:
            pass
    finally:
        chat.get_engine = _real_get_engine


async def _drive_stop(q, engine, stop_after):
    """Consume stop_after frames y luego inyecta CancelledError en el punto de yield (= destroy() del
    socket del botón Stop). Con el arreglo, el finally persiste el parcial y la excepción se propaga."""
    chat.get_engine = lambda: engine
    try:
        resp = await chat.ask(q, x_vokter_human_session=TOKEN)
        it = resp.body_iterator
        try:
            for _ in range(stop_after):
                await it.__anext__()
            await it.athrow(asyncio.CancelledError)
        except (asyncio.CancelledError, StopAsyncIteration):
            pass
        finally:
            try:
                await it.aclose()
            except Exception:
                pass
    finally:
        chat.get_engine = _real_get_engine


async def _drive_stop_zero(q, engine):
    """STOP antes del primer token: arranca el generador (corre _save_user_turn + bloquea en el motor)
    y cancela esa espera — fiel a parar instantáneamente."""
    chat.get_engine = lambda: engine
    try:
        resp = await chat.ask(q, x_vokter_human_session=TOKEN)
        it = resp.body_iterator
        fut = asyncio.ensure_future(it.__anext__())
        await asyncio.sleep(0.05)             # deja que el gen corra _save_user_turn y bloquee
        fut.cancel()
        try:
            await fut
        except asyncio.CancelledError:
            pass
        try:
            await it.aclose()
        except Exception:
            pass
    finally:
        chat.get_engine = _real_get_engine


def _q(conv):
    return Question(question=USER_Q, conversation_id=conv, stream=True)


async def run():
    print("STREAM TURN PERSISTENCE (post-fix gate) — ¿sobrevive el turno si el stream no acaba normal?")
    print(f"  DB throwaway: {_TMP}   sentinela: {OPEN}…{CLOSE}\n")

    # 1. NORMAL ----------------------------------------------------------------------------------
    print("1. NORMAL (se agota):")
    await _drive_stream(_q("c-normal"), StreamStubEngine(["My ", "dog ", "is ", "Pixel."]))
    h = _hist("c-normal")
    u = [r for r in h if r["role"] == "user"]
    a = [r for r in h if r["role"] == "assistant"]
    check(any(NEEDLE in r["content"].lower() for r in u), "pregunta del usuario guardada")
    check(len(a) == 1 and not _marked(a[0]["content"]), "respuesta guardada SIN marca de truncado")
    pl = await _next_payload("c-normal")
    check(pl is not None and NEEDLE in json.dumps(pl).lower(), "la pregunta llega al payload del turno siguiente")

    # 2. STOP con tokens -------------------------------------------------------------------------
    print("2. STOP (botón Stop tras unos tokens):")
    await _drive_stop(_q("c-stop"), StreamStubEngine(["My ", "dog ", "is ", "named ", "Pixel."]), stop_after=2)
    h = _hist("c-stop")
    u = [r for r in h if r["role"] == "user"]
    a = [r for r in h if r["role"] == "assistant"]
    check(any(NEEDLE in r["content"].lower() for r in u), "pregunta del usuario guardada (ANTES el bug la perdía)")
    check(len(a) == 1 and _marked(a[0]["content"]), "parcial del asistente guardado CON marca de truncado")
    pl = await _next_payload("c-stop")
    check(pl is not None and NEEDLE in json.dumps(pl).lower(), "la pregunta parada llega al payload siguiente")
    check(pl is not None and OPEN in json.dumps(pl, ensure_ascii=False), "la marca de truncado viaja en el payload (el modelo la ve)")

    # 3. STOP con 0 tokens -----------------------------------------------------------------------
    print("3. STOP (antes del primer token):")
    await _drive_stop_zero(_q("c-stop0"), SlowStartEngine())
    h = _hist("c-stop0")
    u = [r for r in h if r["role"] == "user"]
    a = [r for r in h if r["role"] == "assistant"]
    check(any(NEEDLE in r["content"].lower() for r in u), "pregunta del usuario guardada")
    check(len(a) == 0, "SIN fila de asistente (no llegó nada que guardar)")

    # 4. ERROR con parcial -----------------------------------------------------------------------
    print("4. ERROR (el motor cae a media respuesta):")
    await _drive_stream(_q("c-error"), StreamStubEngine(["My ", "dog ", "is ", "named ", "Pixel."], raise_after=3))
    h = _hist("c-error")
    u = [r for r in h if r["role"] == "user"]
    a = [r for r in h if r["role"] == "assistant"]
    check(any(NEEDLE in r["content"].lower() for r in u), "pregunta del usuario guardada")
    check(len(a) == 1 and _marked(a[0]["content"]), "parcial guardado CON marca (texto NEUTRAL, no 'el usuario paró')")
    # la marca neutral NO debe afirmar que el usuario lo detuvo (sería falso en un error de motor)
    check("usuario" not in a[0]["content"].split(OPEN)[-1] and "user" not in a[0]["content"].split(OPEN)[-1],
          "la marca NO atribuye causa (neutral, verdadera en error de motor)")

    # 5. VISIÓN STOP (ejercita el call-site de imagen, no solo el helper) -------------------------
    print("5. VISIÓN STOP (camino de imagen → mismo arreglo):")
    _sv_vm, _sv_det, _sv_inst = chat.vision_model, chat.detect, chat._vision_installed
    async def _fake_installed(m):
        return True
    chat.vision_model = lambda det: {"model": "fake-vlm"}
    chat.detect = lambda: {}
    chat._vision_installed = _fake_installed
    try:
        img = base64.b64encode(b"fakeimagebytes").decode()
        qv = Question(question="What animal is in this photo?", conversation_id="c-vision",
                      stream=True, image=img)
        await _drive_stop(qv, StreamStubEngine(["A ", "cat ", "sitting ", "on ", "a ", "mat."]), stop_after=2)
    finally:
        chat.vision_model, chat.detect, chat._vision_installed = _sv_vm, _sv_det, _sv_inst
    h = _hist("c-vision")
    u = [r for r in h if r["role"] == "user"]
    a = [r for r in h if r["role"] == "assistant"]
    check(any(r["content"].startswith("[image]") for r in u), "turno de imagen del usuario guardado (save_q '[image]…')")
    check(len(a) == 1 and _marked(a[0]["content"]), "parcial de visión guardado CON marca — el camino de imagen está cubierto")

    print()
    if FAILS:
        print(f"ROJO: {len(FAILS)} aserción(es) fallan — el defecto persiste:")
        for m in FAILS:
            print("   - " + m)
        return 1
    print("VERDE: la pregunta del usuario sobrevive a STOP y ERROR (texto y visión); el parcial se")
    print("conserva marcado como truncado. El bug de olvido selectivo queda cerrado por el gate.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run()))
