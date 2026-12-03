"""Exceções da biblioteca de grafos.

Todas herdam de GraphError, então quem usa a biblioteca pode capturar
qualquer erro dela com um único `except GraphError`.
"""


class GraphError(Exception):
    """Erro base da biblioteca."""


class InvalidVertexError(GraphError, IndexError):
    """Índice de vértice fora do intervalo 0..numVertices-1 (ou não inteiro)."""


class SelfLoopError(GraphError, ValueError):
    """Tentativa de criar um laço (u, u), proibido em grafos simples."""


class EdgeNotFoundError(GraphError, LookupError):
    """Operação sobre uma aresta que não existe (ex.: consultar seu peso)."""
