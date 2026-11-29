"""Testes do sync_upload: o rerun após aplicar um recorte não pode
sobrescrever _pending_photo com os bytes originais do file_uploader.

Reproduz o bug: editar miniatura, subir foto, recortar e aplicar — o rerun
do apply copiava o upload de volta e o corte era perdido ao salvar.
"""
from types import SimpleNamespace

import pytest

import ui.photos
from ui.photos import sync_upload


class _FakeUpload:
    """Mínimo da interface de UploadedFile usada pelo sync_upload."""

    def __init__(self, bytes_: bytes):
        self._bytes = bytes_

    def getvalue(self) -> bytes:
        return self._bytes


class _State(dict):
    """session_state de mentira: aceita item e atributo (como o real)."""

    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError as e:
            raise AttributeError(k) from e

    def __setattr__(self, k, v):
        self[k] = v


@pytest.fixture
def sess(monkeypatch):
    """session_state mutável no lugar de st.session_state de ui.photos."""
    state = _State()
    monkeypatch.setattr(ui.photos, "st", SimpleNamespace(session_state=state))
    return state


def test_primeiro_upload_sincroniza(sess):
    sync_upload("add", _FakeUpload(b"AAA"))
    assert sess["_pending_photo"] == b"AAA"
    assert "_upload_sig_add" in sess


def test_rerun_com_mesmo_arquivo_preserva_recorte(sess):
    sync_upload("add", _FakeUpload(b"AAA"))
    sess["_pending_photo"] = b"CORTADO"  # recorte aplicado em memória

    # rerun pós-recorte: uploader reenvia os mesmos bytes
    sync_upload("add", _FakeUpload(b"AAA"))

    assert sess["_pending_photo"] == b"CORTADO"


def test_upload_diferente_sincroniza_por_cima(sess):
    sync_upload("add", _FakeUpload(b"AAA"))
    sess["_pending_photo"] = b"CORTADO"

    sync_upload("add", _FakeUpload(b"BBB"))  # usuário trocou a foto

    assert sess["_pending_photo"] == b"BBB"


def test_sem_upload_limpa_marcacao(sess):
    sync_upload("add", _FakeUpload(b"AAA"))
    sync_upload("add", None)  # uploader esvaziado

    assert "_upload_sig_add" not in sess

    # re-upload do mesmo arquivo volta a sincronizar (pending recolhido antes)
    sess.pop("_pending_photo")
    sync_upload("add", _FakeUpload(b"AAA"))
    assert sess["_pending_photo"] == b"AAA"


def test_sync_recolhe_pending_ausente_mesmo_com_sig_igual(sess):
    sync_upload("add", _FakeUpload(b"AAA"))
    sess.pop("_pending_photo")  # ex.: salvo/cancelado, uploader ainda cheio

    sync_upload("add", _FakeUpload(b"AAA"))

    assert sess["_pending_photo"] == b"AAA"


def test_prefixos_independentes(sess):
    sync_upload("edit", _FakeUpload(b"AAA"))
    sync_upload("add", _FakeUpload(b"AAA"))
    sess["_pending_photo"] = b"CORTADO"

    sync_upload("edit", _FakeUpload(b"AAA"))  # sig do edit é do mesmo arquivo

    assert sess["_pending_photo"] == b"CORTADO"
