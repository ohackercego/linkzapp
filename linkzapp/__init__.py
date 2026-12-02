# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Juan Mathews Rebello Santos
# Derivado do TeleZapp (GPL-3.0-or-later) de Fábio Scheffer Moraes
"""LinkZapp: cliente não oficial do LinkedIn para Windows, feito para
leitores de tela. Interface e acessibilidade herdadas do TeleZapp."""

import re

NOME = "LinkZapp"
# ano.mes.dia.digito: o ultimo numero sobe quando sai mais de uma versao no
# mesmo dia (herdado do TeleZapp)
VERSAO = "2026.12.2.0"
SITE = "https://github.com/ohackercego/linkzapp"
# a pagina do projeto (pasta site/, no GitHub Pages)
PAGINA_DO_PROJETO = "https://ohackercego.github.io/linkzapp/"

def versao_numerica(v):
    """'2026.12.2.0' -> (2026, 12, 2, 0), para comparar versões."""
    return tuple(int(x) for x in re.findall(r"\d+", v)[:4])
