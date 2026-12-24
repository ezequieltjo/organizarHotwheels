"""Busca, filtros e ordenação da lista de carros."""
from collections import Counter

import streamlit as st

STATUS_FILTRO_OPTS = ["Todos", "Arquivados", "Não arquivados", "Customizados", "Não customizados", "Repetidos"]

ORDEM_OPTS = [
    "Adição (recentes primeiro)", "Adição (antigos primeiro)",
    "Alfabética (A-Z)", "Alfabética (Z-A)",
    "Ano (crescente)", "Ano (decrescente)",
    "Modificação (recentes primeiro)", "Modificação (antigos primeiro)",
]


def nomes_repetidos(cars: list) -> set:
    """Modelos com nome exatamente igual a outro carro da lista."""
    return {m for m, n in Counter(c.modelo for c in cars).items() if n > 1}


def filter_cars(cars: list, busca: str, marca: str, serie: str,
                status: str = "Todos", fabricante: str = "Todos",
                ano="Todos") -> list:
    """Aplica busca textual + filtros de marca, série, status (arquivado/custom), fabricante e ano."""
    if busca.strip():
        b = busca.lower()
        cars = [c for c in cars if b in c.modelo.lower() or b in c.marca.lower()
                or b in c.fabricante.lower() or b in c.serie_tipo.lower()
                or b in str(c.ano)]
    if marca != "Todas":
        cars = [c for c in cars if c.marca == marca]
    if serie != "Todas":
        cars = [c for c in cars if c.serie_tipo == serie]
    if fabricante != "Todos":
        cars = [c for c in cars if c.fabricante == fabricante]
    if status == "Arquivados":
        cars = [c for c in cars if c.reserva]
    elif status == "Não arquivados":
        cars = [c for c in cars if not c.reserva]
    elif status == "Customizados":
        cars = [c for c in cars if c.customizada]
    elif status == "Não customizados":
        cars = [c for c in cars if not c.customizada]
    elif status == "Repetidos":
        rep = nomes_repetidos(cars)
        cars = [c for c in cars if c.modelo in rep]
    if ano != "Todos":
        cars = [c for c in cars if c.ano == ano]
    return cars


def _chave(base: str, prefix: str) -> str:
    """Chave dos widgets de filtro dentro do popover, versionada a cada ↺.

    Com o popover fechado seus widgets ficam desmontados no frontend e a
    cache local deles não recebe o valor resetado pelo callback — na próxima
    interação com o fragmento o valor velho (ex.: "Repetidos") é reenviado ao
    servidor e sobrescreve o reset. Trocando a chave a cada reset, o widget
    novo não tem cache no frontend e nasce no default."""
    n = st.session_state.get(f"_versao_filtros_{prefix}", 0)
    return f"{base}_{prefix}" if n == 0 else f"{base}_{prefix}_{n}"


def reset_filtros(prefix: str) -> None:
    """Callback do botão ↺: limpa busca e filtros (roda antes do script).

    A busca fica fora do popover (sempre montada) e aceita gravação direta;
    os filtros do popover são limpados via _chave (nova versão = widgets
    novos, sem cache velha no frontend)."""
    st.session_state[f"busca_{prefix}"] = ""
    st.session_state[f"_versao_filtros_{prefix}"] = (
        st.session_state.get(f"_versao_filtros_{prefix}", 0) + 1)


def sort_cars(cars: list, ordem: str) -> list:
    match ordem:
        case "Alfabética (A-Z)":
            return sorted(cars, key=lambda c: c.modelo.lower())
        case "Alfabética (Z-A)":
            return sorted(cars, key=lambda c: c.modelo.lower(), reverse=True)
        case "Ano (crescente)":
            return sorted(cars, key=lambda c: c.ano)
        case "Ano (decrescente)":
            return sorted(cars, key=lambda c: c.ano, reverse=True)
        case "Adição (recentes primeiro)":
            return sorted(cars, key=lambda c: c.created_at or "", reverse=True)
        case "Adição (antigos primeiro)":
            return sorted(cars, key=lambda c: c.created_at or "")
        case "Modificação (recentes primeiro)":
            return sorted(cars, key=lambda c: c.updated_at or "", reverse=True)
        case "Modificação (antigos primeiro)":
            return sorted(cars, key=lambda c: c.updated_at or "")
    return cars


def _ativos(prefix: str) -> int:
    """Quantidade de filtros (além da busca) diferentes do padrão."""
    defaults = {"filtro_marca": "Todas", "filtro_serie": "Todas",
                "filtro_fabricante": "Todos", "filtro_ano": "Todos",
                "filtro_status": "Todos"}
    return sum(1 for k, d in defaults.items()
               if _um(st.session_state.get(_chave(k, prefix), d), d) != d)


def _um(sel, default="Todos"):
    """st.pills pode devolver str ou list — normaliza para um valor."""
    if isinstance(sel, list):
        return sel[0] if sel else default
    return sel or default


def list_toolbar(source: list, prefix: str, paginar=None,
                 visao_opcoes: tuple | None = None) -> tuple[list, int]:
    """Busca + filtros + ordenação compactos, em 2 linhas.

    Linha 1: busca (expande) | ordenar (fixo no fim). Linha 2: (opcional)
    seletor Lista|Grade | páginas (callback paginar) | contagem, filtros e
    reset à direita, com as mesmas larguras da toolbar antiga. Retorna
    (cars, página ativa) — a página é sempre 1 quando paginar não é informado."""
    n_exibidos = len(filter_cars(source,
                                  st.session_state.get(f"busca_{prefix}", ""),
                                  _um(st.session_state.get(_chave("filtro_marca", prefix), "Todas"), "Todas"),
                                  _um(st.session_state.get(_chave("filtro_serie", prefix), "Todas"), "Todas"),
                                  _um(st.session_state.get(_chave("filtro_status", prefix))),
                                  _um(st.session_state.get(_chave("filtro_fabricante", prefix), "Todos"), "Todos"),
                                  _um(st.session_state.get(_chave("filtro_ano", prefix), "Todos"), "Todos")))
    c_busca, c_ordem = st.columns([5.2, 1.8])
    with c_busca:
        busca = st.text_input("Buscar", placeholder="modelo, marca, fabricante, série ou ano...",
                              key=f"busca_{prefix}", label_visibility="collapsed")
    with c_ordem:
        ordem = st.selectbox("Ordenar por", ORDEM_OPTS, key=f"ordem_{prefix}",
                             label_visibility="collapsed")
    if visao_opcoes:
        c_visao, c_pag, c_cnt, c_filtro, c_res = st.columns([1.3, 3.0, 1.15, 1.15, 0.4])
        with c_visao:
            st.segmented_control("Visão", visao_opcoes, key=f"visao_{prefix}",
                                 default=visao_opcoes[0], required=True,
                                 label_visibility="collapsed")
    else:
        c_pag, c_cnt, c_filtro, c_res = st.columns([4.3, 1.15, 1.15, 0.4])
    with c_cnt:
        # caixa de 40px (altura da linha) com line-height igual: texto centrado
        # na vertical e alinhado à direita, encostado no botão de Filtros
        st.markdown(f"<div style='height:40px;line-height:40px;text-align:right;"
                    f"font-size:1.05rem;white-space:nowrap'>"
                    f"<b>{n_exibidos}</b> exibidos</div>",
                    unsafe_allow_html=True)
    with c_filtro:
        n = _ativos(prefix)
        rotulo = f":material/tune: Filtros ({n})" if n else ":material/tune: Filtros"
        with st.popover(rotulo, use_container_width=True):
            filtro_marca = st.selectbox("Marca", ["Todas"] + sorted(set(c.marca for c in source if c.marca)),
                                        key=_chave("filtro_marca", prefix))
            filtro_serie = st.selectbox("Série", ["Todas"] + sorted(set(c.serie_tipo for c in source if c.serie_tipo)),
                                        key=_chave("filtro_serie", prefix))
            filtro_fabricante = st.selectbox("Fabricante", ["Todos"] + sorted(set(c.fabricante for c in source if c.fabricante)),
                                             key=_chave("filtro_fabricante", prefix))
            filtro_ano = st.selectbox("Ano", ["Todos"] + sorted(set(c.ano for c in source if c.ano)),
                                      key=_chave("filtro_ano", prefix))
            # width fixo: sem ele o popover cresce para caber tudo em 1 linha;
            # ~330px divide os 6 status em 2 linhas (3+3) com pills no mínimo
            filtro_status = _um(st.pills("Status", STATUS_FILTRO_OPTS,
                                         key=_chave("filtro_status", prefix),
                                         selection_mode="single", width=330))
    with c_res:
        st.button("↺", help="Limpar busca e filtros", key=f"reset_filtros_{prefix}",
                  on_click=reset_filtros, args=(prefix,), width="stretch")
    with c_pag:
        pagina = paginar(n_exibidos) if paginar else 1

    cars = sort_cars(filter_cars(source, busca, filtro_marca, filtro_serie,
                                 filtro_status, filtro_fabricante, filtro_ano), ordem)
    return cars, pagina