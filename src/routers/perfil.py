"""
Perfil do próprio usuário: cada pessoa vê seus dados e troca o próprio nome de exibição no SAP.
Login e senha são os da rede do hospital (AD) e não são alterados aqui.
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from ..auth.auth import auth_handler
from ..controllers import usuario_controller
from ..dependencies import get_usuario_provider
from ..providers.interfaces.usuario_provider_interface import UsuarioProviderInterface

router = APIRouter(prefix="/api/perfil", tags=["Perfil"], dependencies=[Depends(auth_handler.decode_token)])


class PerfilSaida(BaseModel):
    """Dados do usuário logado."""
    login: str
    nome: Optional[str] = None
    perfil: str


class TrocaNome(BaseModel):
    """Novo nome de exibição (critérios em usuario_controller.validar_nome)."""
    nome: str = Field(..., max_length=200)


@router.get("", response_model=PerfilSaida)
async def obter_meu_perfil(
    provider: UsuarioProviderInterface = Depends(get_usuario_provider),
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
) -> Dict[str, Any]:
    """Login, nome de exibição e perfil de quem está logado."""
    return await usuario_controller.meu_perfil(provider, usuario)


@router.patch("/nome", response_model=PerfilSaida)
async def alterar_meu_nome(
    dados: TrocaNome,
    request: Request,
    provider: UsuarioProviderInterface = Depends(get_usuario_provider),
    usuario: Dict[str, Any] = Depends(auth_handler.decode_token),
) -> Dict[str, Any]:
    """Troca o nome de exibição do próprio usuário, com auditoria."""
    ip = request.client.host if request.client else None
    return await usuario_controller.alterar_proprio_nome(provider, usuario, dados.nome, ip)
