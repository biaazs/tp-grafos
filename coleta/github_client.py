"""Cliente simples da API REST do GitHub (só biblioteca padrão).

O que ele resolve:
- Autenticação com token (lido de token.txt ou da variável GITHUB_TOKEN).
- Paginação: segue o cabeçalho "Link: <...>; rel=next" até a última página.
- Limite de requisições: se acabar a cota, espera até o horário de reset.
- Erros temporários (5xx, falha de rede, limite secundário): tenta de novo
  com espera crescente.
- 404/410 (item apagado): devolve None em vez de quebrar.
- CACHE: toda resposta é salva em data/raw/. Se o programa for interrompido
  e rodado de novo, ele reaproveita o que já baixou e continua de onde parou.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request

API = "https://api.github.com"


def ler_token(caminho: str = "token.txt") -> str:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token and os.path.exists(caminho):
        with open(caminho, encoding="utf-8-sig") as f:
            token = f.read().strip()
    if not token:
        raise SystemExit(
            "Token não encontrado. Crie o arquivo token.txt na pasta do projeto "
            "com o seu token do GitHub (ghp_...)."
        )
    return token


class GitHubClient:
    def __init__(self, token: str, pasta_cache: str = os.path.join("data", "raw"),
                 max_tentativas: int = 6):
        self.token = token
        self.pasta_cache = pasta_cache
        self.max_tentativas = max_tentativas
        self.requisicoes_feitas = 0
        os.makedirs(pasta_cache, exist_ok=True)

    # ------------------------------------------------------------------
    def _arquivo_cache(self, url: str) -> str:
        nome = hashlib.sha1(url.encode("utf-8")).hexdigest() + ".json"
        return os.path.join(self.pasta_cache, nome)

    def _requisitar(self, url: str):
        """Faz UMA requisição HTTP. Devolve (dados, url_proxima_pagina)."""
        req = urllib.request.Request(url, headers={
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "tp-grafos-pucminas",
        })
        espera = 5
        for tentativa in range(1, self.max_tentativas + 1):
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    self.requisicoes_feitas += 1
                    corpo = json.loads(resp.read().decode("utf-8"))
                    self._respeitar_limite(resp.headers)
                    return corpo, proxima_pagina(resp.headers.get("Link"))
            except urllib.error.HTTPError as e:
                if e.code in (404, 410):
                    return None, None  # item apagado/inexistente
                if e.code == 401:
                    raise SystemExit("Token inválido ou expirado (erro 401). Gere um novo token.")
                if e.code in (403, 429):
                    restante = e.headers.get("X-RateLimit-Remaining")
                    if restante == "0":
                        self._esperar_reset(e.headers)
                        continue
                    retry = e.headers.get("Retry-After")
                    pausa = int(retry) if retry and retry.isdigit() else 60
                    print(f"  Limite secundário do GitHub. Esperando {pausa}s...")
                    time.sleep(pausa)
                    continue
                if 500 <= e.code < 600:
                    print(f"  Erro {e.code} do servidor. Nova tentativa em {espera}s...")
                    time.sleep(espera)
                    espera *= 2
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                print(f"  Falha de rede ({e}). Nova tentativa em {espera}s...")
                time.sleep(espera)
                espera *= 2
        raise RuntimeError(f"Não foi possível acessar {url} após {self.max_tentativas} tentativas")

    def _respeitar_limite(self, headers) -> None:
        if headers.get("X-RateLimit-Remaining") == "0":
            self._esperar_reset(headers)

    @staticmethod
    def _esperar_reset(headers) -> None:
        reset = int(headers.get("X-RateLimit-Reset", time.time() + 60))
        pausa = max(reset - int(time.time()), 0) + 5
        print(f"  Cota de requisições esgotada. Esperando {pausa // 60} min {pausa % 60}s...")
        time.sleep(pausa)

    # ------------------------------------------------------------------
    def get(self, caminho_ou_url: str):
        """GET de um único recurso (com cache)."""
        url = caminho_ou_url if caminho_ou_url.startswith("http") else API + caminho_ou_url
        arq = self._arquivo_cache(url)
        if os.path.exists(arq):
            with open(arq, encoding="utf-8") as f:
                return json.load(f)["dados"]
        dados, _ = self._requisitar(url)
        self._salvar(arq, url, dados, None)
        return dados

    def get_paginado(self, caminho_ou_url: str) -> list:
        """GET que percorre todas as páginas e junta os resultados (com cache
        página a página, para poder retomar se interromper)."""
        url = caminho_ou_url if caminho_ou_url.startswith("http") else API + caminho_ou_url
        todos = []
        while url:
            arq = self._arquivo_cache(url)
            if os.path.exists(arq):
                with open(arq, encoding="utf-8") as f:
                    salvo = json.load(f)
                dados, proxima = salvo["dados"], salvo["proxima"]
            else:
                dados, proxima = self._requisitar(url)
                self._salvar(arq, url, dados, proxima)
            if dados:
                todos.extend(dados)
            url = proxima
        return todos

    @staticmethod
    def _salvar(arq, url, dados, proxima) -> None:
        tmp = arq + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"url": url, "proxima": proxima, "dados": dados}, f)
        os.replace(tmp, arq)  # grava de forma atômica


def proxima_pagina(link_header: str | None) -> str | None:
    """Extrai a URL rel="next" do cabeçalho Link do GitHub."""
    if not link_header:
        return None
    for parte in link_header.split(","):
        m = re.search(r'<([^>]+)>\s*;\s*rel="next"', parte)
        if m:
            return m.group(1)
    return None
