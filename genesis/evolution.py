"""EVOLUTION — autoaperfeiçoamento SEGURO.

Regra inegociável (Fase 1): o sistema NUNCA altera código de produção sozinho.
Ele apenas:
1. registra erros e experiências,
2. avalia a qualidade das respostas,
3. cria PROPOSTAS com status 'pending' no SQLite,
4. aguarda aprovação humana.

Aplicação em ambiente isolado + testes + reversão: Fase 2.
"""
from __future__ import annotations

from .memory import Memory


class Evolution:
    def __init__(self, memory: Memory):
        self.memory = memory

    def record_failure(self, detail: str, before: str = "") -> int:
        """Registra a falha e cria uma proposta de investigação."""
        self.memory.log_experience("failure", detail)
        return self.memory.create_proposal(
            title=f"Investigar falha: {detail[:80]}",
            description=(
                "Falha registrada automaticamente pelo Genesis Core.\n"
                f"Detalhe: {detail}\n\n"
                "Próximo passo (humano ou Fase 2): reproduzir, identificar a causa, "
                "propor correção em ambiente isolado e rodar `pytest -q` antes de aprovar."
            ),
            before=before,
        )

    def propose(self, title: str, description: str, before: str = "", after: str = "") -> int:
        return self.memory.create_proposal(title, description, before=before, after=after)

    def approve(self, proposal_id: int) -> bool:
        """Aprovar NÃO aplica. Aplicação é um passo separado, humano, na Fase 1."""
        return self.memory.set_proposal_status(proposal_id, "approved")

    def reject(self, proposal_id: int) -> bool:
        return self.memory.set_proposal_status(proposal_id, "rejected")

    def history(self) -> dict:
        return {"proposals": self.memory.list_proposals()}
