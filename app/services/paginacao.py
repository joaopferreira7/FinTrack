"""Formato padrão das respostas paginadas da API."""


def pagina(paginacao) -> dict:
    """`{data: [...], meta: {page, per_page, total, pages}}` de um Pagination do Flask-SQLAlchemy."""
    return {
        "data": [item.to_dict() for item in paginacao.items],
        "meta": {
            "page":     paginacao.page,
            "per_page": paginacao.per_page,
            "total":    paginacao.total,
            "pages":    paginacao.pages,
        },
    }
