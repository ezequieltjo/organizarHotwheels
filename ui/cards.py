"""Componentes de card do carro: foto, zoom, ações, lista desktop/mobile."""
import base64
from functools import partial

import streamlit as st

from ui.filters import list_toolbar, nomes_repetidos
from ui.photos import img_thumb_b64, resolve_photo

TAM_PAGINA = 60


def is_mobile() -> bool:
    """True em celular (User-Agent com 'Mobi'). iPad não tem 'Mobi' — recebe layout desktop."""
    ua = st.context.headers.get("User-Agent") or ""
    return "Mobi" in ua


def foto_html(car) -> str:
    """HTML da foto em 4:3 com borda na cor do carro; swatch da cor se sem foto.

    data-hw-card marca o card para o JS do layout mobile (hw_pair_row_css).
    Foto embutida em base64: passa pelo login do Cloud junto com a página."""
    if resolve_photo(car.foto_path) is not None:
        return (f"<div data-hw-card style='border:3px solid {car.cor_hex};border-radius:6px;overflow:hidden'>"
                f"<img src='data:image/jpeg;base64,{img_thumb_b64(car.foto_path)}' "
                f"style='width:100%;aspect-ratio:4/3;object-fit:cover;display:block'></div>")
    return (f"<div data-hw-card style='border:3px solid {car.cor_hex};border-radius:6px;"
            f"overflow:hidden;aspect-ratio:4/3;background:{car.cor_hex}'></div>")


def act_zoom(car) -> None:
    if resolve_photo(car.foto_path) is not None:
        st.session_state["_zoom_id"] = car.id


def zoom_dialog(car) -> None:
    titulo = f"{car.marca} {car.modelo}".strip()
    if car.ano:
        titulo += f" ({car.ano})"
    if car.serie_tipo:
        titulo += f" — {car.serie_tipo}"

    @st.dialog(titulo, width="large")
    def _show() -> None:
        resolved = resolve_photo(car.foto_path)
        b64 = base64.b64encode(resolved.read_bytes()).decode()
        st.markdown(
            f"<div style='display:flex;justify-content:center'>"
            f"<img src='data:image/jpeg;base64,{b64}' "
            f"style='max-width:100%;max-height:70vh;object-fit:contain;border-radius:8px'></div>",
            unsafe_allow_html=True)

    _show()


def maybe_zoom() -> None:
    """Abre o dialog de zoom se um botão de zoom foi clicado (chamar dentro do fragment)."""
    zoom_id = st.session_state.pop("_zoom_id", None)
    if zoom_id is None:
        return
    car = next((c for c in st.session_state.cars if c.id == zoom_id), None)
    if car:
        zoom_dialog(car)


def zoom_btn(car, prefix: str) -> None:
    """Botão invisível sobreposto à foto via CSS (ver regra :has no inject_base_css)."""
    if resolve_photo(car.foto_path) is None:
        return
    st.button("🔍", key=f"zoom_{prefix}_{car.id}",
              on_click=act_zoom, args=(car,), type="primary")


def badges_html(car, repetidos: set) -> str:
    """Pills coloridas: arquivado · custom · repetido (★ favorito dormente)."""
    pills = []
    if car.reserva:
        pills.append('<span class="hw-badge hw-badge-arq" title="Arquivado (não posicionado)">arquivado</span>')
    if car.customizada:
        pills.append('<span class="hw-badge hw-badge-custom" title="Customizado">custom</span>')
    if car.modelo in repetidos:
        pills.append('<span class="hw-badge hw-badge-rep" title="Modelo repetido na coleção">repetido</span>')
    if not pills:
        return ""
    return '<span class="hw-badges">' + "".join(pills) + "</span>"


def render_car_card(car, repetidos: set, prefix: str, actions: list,
                    compacto: bool = False) -> None:
    """Card vertical (mobile da lista e grade da coleção): foto, texto central, botões.

    compacto: só nome + badges (grade da coleção), sem fabricante/série."""
    st.markdown(foto_html(car), unsafe_allow_html=True)
    zoom_btn(car, "card")
    if compacto:
        texto = f"<b>{car.marca} {car.modelo}</b>{badges_html(car, repetidos)}"
    else:
        texto = (f"<b>{car.marca} {car.modelo}</b> — "
                 f"{car.fabricante or '?'} | {car.serie_tipo}"
                 f"{badges_html(car, repetidos)}")
    st.markdown(f"<div style='text-align:center;min-height:2.75rem'>{texto}</div>",
                unsafe_allow_html=True)
    btns = st.columns(len(actions))
    for i, (btn_col, (icon, help_text, fn)) in enumerate(zip(btns, actions)):
        ic = icon(car) if callable(icon) else icon
        if btn_col.button("", icon=ic, key=f"act_{prefix}_{i}_{car.id}", help=help_text,
                          width="stretch"):
            fn(car)


def _paginar(prefix: str, total: int) -> int:
    """Seletor de página (renderizado na 2ª linha da toolbar, via list_toolbar);
    reseta para 1 ao mudar busca/filtro/ordem. Retorna a página ativa (clampada)."""
    chaves = ("busca", "filtro_marca", "filtro_serie", "filtro_fabricante",
              "filtro_status", "ordem")
    # versão dos filtros no índice 0: o ↺ troca as chaves dos widgets do
    # popover (não limpa os valores antigos), então a versão é o sinal do reset
    assinatura = ((st.session_state.get(f"_versao_filtros_{prefix}", 0),)
                  + tuple(st.session_state.get(f"{k}_{prefix}") for k in chaves))
    n_paginas = max(1, -(-total // TAM_PAGINA))
    if assinatura != st.session_state.get(f"_pag_sig_{prefix}"):
        st.session_state[f"pagina_{prefix}"] = 1
        st.session_state[f"_pag_sig_{prefix}"] = assinatura
    pagina = min(st.session_state.get(f"pagina_{prefix}") or 1, n_paginas)
    if n_paginas > 1:
        st.session_state.setdefault(f"pagina_{prefix}", pagina)
        st.segmented_control("Página", range(1, n_paginas + 1),
                             key=f"pagina_{prefix}", label_visibility="collapsed")
    return pagina


@st.fragment
def render_car_list(source: list, prefix: str, actions: list) -> None:
    """Grade de cards (padrão) ou lista em linhas (seletor Grade|Lista), paginados.

    actions: (emoji|fn(car), help, fn(car)). Fragment: busca, filtros, visão e
    página rerunam só este bloco; as ações chamam st.rerun() padrão
    (scope='app') porque atualizam contagens do cabeçalho."""
    repetidos = nomes_repetidos(source)
    cars, pagina = list_toolbar(source, prefix, paginar=partial(_paginar, prefix),
                                visao_opcoes=("Grade", "Lista"))
    maybe_zoom()
    cars = cars[(pagina - 1) * TAM_PAGINA: pagina * TAM_PAGINA]
    if (st.session_state.get(f"visao_{prefix}") or "Grade") == "Grade":
        per_row = 2 if is_mobile() else 5
        for i in range(0, len(cars), per_row):
            cols = st.columns(per_row)
            for col, car in zip(cols, cars[i:i + per_row]):
                with col:
                    render_car_card(car, repetidos, prefix, actions, compacto=True)
        return
    if is_mobile():
        for i in range(0, len(cars), 2):
            cols = st.columns(2)
            for col, car in zip(cols, cars[i:i + 2]):
                with col:
                    render_car_card(car, repetidos, prefix, actions)
        return
    for car in cars:
        with st.container():
            # ações na 3ª coluna estreita (só o necessário p/ 3 botões de 40px),
            # alinhadas à direita pelo CSS e encostadas no formulário
            col1, col2, col3 = st.columns([1.3, 5.5, 1.7])
            with col1:
                if resolve_photo(car.foto_path) is not None:
                    st.markdown(
                        f"<div data-hw-card data-hw-thumb style='border:3px solid {car.cor_hex};border-radius:6px;overflow:hidden;min-height:60px;height:100%;box-sizing:border-box'>"
                        f"<img src='data:image/jpeg;base64,{img_thumb_b64(car.foto_path)}' style='width:100%;height:100%;object-fit:cover'></div>",
                        unsafe_allow_html=True)
                    zoom_btn(car, "row")
                else:
                    # margin-bottom replica o slot do botão de zoom (gap de 16px
                    # do bloco vertical) — sem ela a linha fica mais baixa que
                    # o quadrado de 60px e ele encosta no card seguinte
                    st.markdown(
                        f"<div data-hw-card data-hw-thumb style='border:3px solid {car.cor_hex};"
                        f"border-radius:6px;overflow:hidden;box-sizing:border-box;"
                        f"background:{car.cor_hex};min-height:60px;height:100%;"
                        f"margin-bottom:1rem'></div>",
                        unsafe_allow_html=True)
            with col2:
                st.markdown(
                    f"**{car.marca} {car.modelo}** — {car.fabricante or '?'} | "
                    f"{car.serie_tipo}{badges_html(car, repetidos)}",
                    unsafe_allow_html=True)
            with col3:
                btns = st.columns(len(actions))
                for i, (btn_col, (icon, help_text, fn)) in enumerate(zip(btns, actions)):
                    ic = icon(car) if callable(icon) else icon
                    if btn_col.button("", icon=ic, key=f"act_{prefix}_{i}_{car.id}", help=help_text,
                                      width="stretch"):
                        fn(car)
