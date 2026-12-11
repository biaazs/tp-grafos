"""Testes da coleta: interpretação e transformação dos dados da API.

Não acessam a internet: usam respostas de exemplo no formato da API REST
do GitHub e um cliente falso.
"""

import contextlib
import io
import os
import tempfile
import unittest

from coleta.github_client import GitHubClient, proxima_pagina
from coleta.parser import (
    GHOST,
    aplicar_detalhe_issue,
    aplicar_detalhe_pr,
    deduplicar,
    no_periodo,
    numero_do_item,
    parse_comentario,
    parse_item,
    parse_review,
    parse_usuario,
)
from coletar import coletar

INI, FIM = "2026-06-01T00:00:00Z", "2026-11-30T23:59:59Z"


def u(login, tipo="User"):
    return {"login": login, "type": tipo}


class TestParser(unittest.TestCase):

    def test_usuario_normal_bot_e_excluido(self):
        self.assertEqual(parse_usuario(u("bia")), ("bia", False))
        self.assertEqual(parse_usuario(u("dependabot[bot]", "Bot")), ("dependabot[bot]", True))
        self.assertEqual(parse_usuario(u("pre-commit-ci[bot]")), ("pre-commit-ci[bot]", True))
        self.assertEqual(parse_usuario(None), (GHOST, False))

    def test_periodo(self):
        self.assertTrue(no_periodo("2026-06-01T00:00:00Z", INI, FIM))
        self.assertTrue(no_periodo("2026-11-30T23:59:59Z", INI, FIM))
        self.assertFalse(no_periodo("2026-05-31T23:59:59Z", INI, FIM))
        self.assertFalse(no_periodo("2026-12-01T00:00:00Z", INI, FIM))
        self.assertFalse(no_periodo(None, INI, FIM))

    def test_numero_do_item(self):
        self.assertEqual(numero_do_item("https://api.github.com/repos/a/b/issues/123"), 123)
        self.assertEqual(numero_do_item("https://api.github.com/repos/a/b/pulls/7"), 7)
        self.assertIsNone(numero_do_item(None))
        self.assertIsNone(numero_do_item("https://x/abc"))

    def test_item_issue_e_pr(self):
        issue = parse_item({"number": 1, "user": u("ana"), "created_at": INI, "state": "open"})
        pr = parse_item({"number": 2, "user": u("bia"), "created_at": INI, "state": "open",
                         "pull_request": {"url": "..."}})
        self.assertFalse(issue["is_pr"])
        self.assertTrue(pr["is_pr"])
        self.assertEqual(issue["author"], "ana")

    def test_quem_fechou(self):
        item = parse_item({"number": 1, "user": u("ana"), "created_at": INI, "state": "closed"})
        aplicar_detalhe_issue(item, {"closed_by": u("carlos")})
        self.assertEqual(item["closed_by"], "carlos")
        item2 = parse_item({"number": 2, "user": u("ana"), "created_at": INI, "state": "closed"})
        aplicar_detalhe_issue(item2, {"closed_by": None})
        self.assertEqual(item2["closed_by"], GHOST)

    def test_merge(self):
        pr = parse_item({"number": 3, "user": u("ana"), "created_at": INI, "state": "closed",
                         "pull_request": {}})
        aplicar_detalhe_pr(pr, {"merged": True, "merged_by": u("dani"), "merged_at": INI})
        self.assertTrue(pr["merged"])
        self.assertEqual(pr["merged_by"], "dani")
        pr2 = parse_item({"number": 4, "user": u("ana"), "created_at": INI, "state": "closed",
                          "pull_request": {}})
        aplicar_detalhe_pr(pr2, {"merged": False, "merged_by": None})
        self.assertFalse(pr2["merged"])
        self.assertIsNone(pr2["merged_by"])

    def test_comentarios(self):
        c = parse_comentario({"id": 9, "user": u("bia"), "created_at": INI,
                              "issue_url": "https://api.github.com/repos/a/b/issues/5"},
                             "issue_comment")
        self.assertEqual((c["item_number"], c["author"], c["kind"]), (5, "bia", "issue_comment"))
        rc = parse_comentario({"id": 10, "user": None, "created_at": INI,
                               "pull_request_url": "https://api.github.com/repos/a/b/pulls/6"},
                              "review_comment")
        self.assertEqual((rc["item_number"], rc["author"]), (6, GHOST))

    def test_reviews(self):
        r = parse_review({"id": 1, "user": u("eva"), "state": "APPROVED", "submitted_at": INI}, 3)
        self.assertEqual((r["author"], r["state"], r["pr_number"]), ("eva", "APPROVED", 3))
        self.assertIsNone(parse_review({"id": 2, "user": u("eva"), "state": "PENDING"}, 3))

    def test_deduplicar(self):
        regs = [{"id": 1, "kind": "issue_comment"}, {"id": 1, "kind": "issue_comment"},
                {"id": 1, "kind": "review_comment"}]
        self.assertEqual(len(deduplicar(regs)), 2)

    def test_link_header(self):
        h = ('<https://api.github.com/x?page=2>; rel="next", '
             '<https://api.github.com/x?page=9>; rel="last"')
        self.assertEqual(proxima_pagina(h), "https://api.github.com/x?page=2")
        self.assertIsNone(proxima_pagina('<https://api.github.com/x?page=1>; rel="prev"'))
        self.assertIsNone(proxima_pagina(None))


class ClienteFalso(GitHubClient):
    """Responde com dados fixos, sem internet. Simula paginação em 2 páginas."""

    def __init__(self, respostas, pasta):
        super().__init__("token-falso", pasta_cache=pasta)
        self.respostas = respostas
        self.chamadas = 0

    def _requisitar(self, url):
        self.chamadas += 1
        rota = url.split("api.github.com/repos/o/r", 1)[1]
        if "&pagina2" in rota:
            return self.respostas["/issues-p2"], None
        for prefixo, dados in self.respostas.items():
            if rota.startswith(prefixo):
                if prefixo == "/issues?":
                    return dados, url + "&pagina2"
                return dados, None
        return None, None  # 404


def respostas_exemplo():
    pr = {"url": "..."}
    return {
        "/issues?": [
            {"number": 1, "user": u("ana"), "created_at": "2026-07-01T10:00:00Z", "state": "closed"},
            {"number": 2, "user": u("bia"), "created_at": "2026-07-02T10:00:00Z", "state": "closed",
             "pull_request": pr},
        ],
        "/issues-p2": [
            # criada antes do período: deve ser ignorada
            {"number": 3, "user": u("ana"), "created_at": "2026-01-01T10:00:00Z", "state": "open"},
            {"number": 4, "user": u("dependabot[bot]", "Bot"), "created_at": "2026-08-01T10:00:00Z",
             "state": "open", "pull_request": pr},
        ],
        "/issues/1": {"closed_by": u("carlos")},
        "/pulls/2/reviews": [
            {"id": 100, "user": u("carlos"), "state": "APPROVED", "submitted_at": "2026-07-03T10:00:00Z"},
            {"id": 101, "user": u("dani"), "state": "PENDING", "submitted_at": None},
        ],
        "/pulls/4/reviews": [],
        "/pulls/2": {"merged": True, "merged_by": u("carlos"), "merged_at": "2026-07-04T10:00:00Z"},
        "/issues/comments": [
            {"id": 200, "user": u("bia"), "created_at": "2026-07-01T12:00:00Z",
             "issue_url": "https://api.github.com/repos/o/r/issues/1"},
            {"id": 200, "user": u("bia"), "created_at": "2026-07-01T12:00:00Z",   # repetido
             "issue_url": "https://api.github.com/repos/o/r/issues/1"},
            {"id": 201, "user": u("ana"), "created_at": "2026-07-01T12:00:00Z",   # item fora do conjunto
             "issue_url": "https://api.github.com/repos/o/r/issues/3"},
            {"id": 202, "user": None, "created_at": "2026-07-02T12:00:00Z",       # conta excluída
             "issue_url": "https://api.github.com/repos/o/r/issues/2"},
        ],
        "/pulls/comments": [
            {"id": 300, "user": u("dani"), "created_at": "2026-12-05T12:00:00Z",  # depois do fim
             "pull_request_url": "https://api.github.com/repos/o/r/pulls/2"},
        ],
    }


class TestColetaCompleta(unittest.TestCase):

    def test_pipeline_e_cache(self):
        with tempfile.TemporaryDirectory() as pasta:
            cliente = ClienteFalso(respostas_exemplo(), pasta)
            with contextlib.redirect_stdout(io.StringIO()):
                ds = coletar(cliente, "o/r", "2026-06-01", "2026-11-30")

            self.assertEqual([i["number"] for i in ds["items"]], [1, 2, 4])
            itens = {i["number"]: i for i in ds["items"]}
            self.assertEqual(itens[1]["closed_by"], "carlos")
            self.assertTrue(itens[2]["merged"])
            self.assertEqual(itens[2]["merged_by"], "carlos")
            self.assertTrue(itens[4]["author_is_bot"])

            self.assertEqual(len(ds["reviews"]), 1)  # PENDING descartada
            self.assertEqual(ds["reviews"][0]["author"], "carlos")

            ids = sorted(c["id"] for c in ds["comments"])
            self.assertEqual(ids, [200, 202])  # sem duplicata, sem item de fora, sem data fora
            ghost = [c for c in ds["comments"] if c["id"] == 202][0]
            self.assertEqual(ghost["author"], GHOST)

            # segunda execução: tudo vem do cache, nenhuma requisição nova
            chamadas_antes = cliente.chamadas
            with contextlib.redirect_stdout(io.StringIO()):
                ds2 = coletar(cliente, "o/r", "2026-06-01", "2026-11-30")
            self.assertEqual(cliente.chamadas, chamadas_antes)
            self.assertEqual(ds2["items"], ds["items"])
            self.assertTrue(len(os.listdir(pasta)) > 0)


if __name__ == "__main__":
    unittest.main()
