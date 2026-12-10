"""Carga de DEMONSTRAÇÃO do MVP: usuários por perfil e solicitações FICTÍCIAS em várias fases.

Inclui o alerta de urgência: Congelações (sempre urgentes) e duas marcações manuais fictícias, com
justificativa e auditoria, em "Não retirados" e na Microscopia. O AGHU não informa urgência.

Usa as mesmas regras do sistema (controllers), então tudo fica com movimentação e auditoria.
Só roda fora de produção, com o AGHU SIMULADO e num banco sem solicitações.

Uso (na raiz do projeto, com o .env de desenvolvimento):
    python -m scripts.seed_mvp --confirm

Para recomeçar do zero, apague o banco local de desenvolvimento (data/app.db) e rode de novo.
Login de demonstração: os usuários abaixo, com a senha de MOCK_AUTH_PASSWORD, desde que
MOCK_AUTH_USERS contenha esses logins (ver .env.example).
"""
import argparse
import asyncio
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from alembic import command
from alembic.config import Config
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.config import settings
from fastapi import HTTPException

from src.controllers import fase_controller, laudo_controller, ocorrencia_controller, retirada_controller, solicitacao_controller
from src.models.authorized_user import AuthorizedUser
from src.providers.implementations.aghu_solicitacao_simulado_provider import AghuSolicitacaoSimuladoProvider
from src.providers.implementations.solicitacao_sqlite_provider import SolicitacaoSqliteProvider

from scripts import seed_textos as textos

#: Usuários de demonstração (login -> perfil).
USUARIOS = {
    "demo.recepcao": "RECEPCAO",
    "demo.residente": "RESIDENTE",
    "demo.patologista": "PRECEPTORIA",
    "demo.laboratorio": "LABORATORIO",
    "demo.chefia": "CHEFIA",
    # Mais residentes, para dividir os exames da Macroscopia (nomes fictícios).
    "demo.residente2": "RESIDENTE",
    "demo.residente3": "RESIDENTE",
}

#: Nomes de exibição fictícios (os demais ficam "Demonstração <perfil>").
NOMES = {
    "demo.residente": "Demonstração Residente",
    "demo.residente2": "Bruna Lacerda",
    "demo.residente3": "Davi Moura",
}
REC = {"username": "demo.recepcao", "role": "RECEPCAO"}
RES = {"username": "demo.residente", "role": "RESIDENTE"}
PAT = {"username": "demo.patologista", "role": "PRECEPTORIA"}
LAB = {"username": "demo.laboratorio", "role": "LABORATORIO"}


#: Ocorrências fictícias registradas em texto no Processamento Técnico.
OCORRENCIAS_TEXTO = [
    "DEMONSTRAÇÃO (fictício): bloco com fragmento muito pequeno; corte feito em níveis.",
    "DEMONSTRAÇÃO (fictício): processador reiniciado durante a noite; cassetes reprocessados.",
]


#: Marcações manuais de urgência da demonstração (justificativas fictícias, identificadas como tal).
MOTIVO_URGENCIA_RECEPCAO = "DEMONSTRAÇÃO (fictício): paciente com cirurgia oncológica agendada; solicitante pediu prioridade."
MOTIVO_URGENCIA_PATOLOGISTA = "DEMONSTRAÇÃO (fictício): suspeita de malignidade; definir conduta na reunião clínica."


def _argumentos() -> argparse.Namespace:
    """Lê os argumentos da linha de comando."""
    parser = argparse.ArgumentParser(description="Carga de demonstração do MVP (dados fictícios)")
    parser.add_argument("--confirm", action="store_true", help="Confirma a carga no banco local de desenvolvimento")
    return parser.parse_args()


async def _usuarios(session) -> None:
    """Cria (ou reativa) os usuários de demonstração no banco local."""
    for login, perfil in USUARIOS.items():
        existente = (await session.execute(select(AuthorizedUser).where(AuthorizedUser.username == login))).scalar_one_or_none()
        if existente:
            existente.role, existente.active = perfil, True
        else:
            session.add(AuthorizedUser(username=login, role=perfil, active=True,
                                       nome=NOMES.get(login, f"Demonstração {perfil.title()}")))
    await session.commit()


#: Devoluções fictícias (motivos do papel de não conformidade). As três primeiras voltam corrigidas;
#: a última fica aguardando o material, em "Não retirados".
DEVOLUCOES_REAPRESENTADAS = [
    ["IDENTIFICACAO_ILEGIVEL"],
    ["ACONDICIONAMENTO", "QUANTIDADE_DE_FRASCOS"],
    ["IDENTIFICACAO_ILEGIVEL"],
]
DEVOLUCAO_ABERTA = ["LATERALIDADE"]
OBSERVACAO_DEVOLUCAO = "DEMONSTRAÇÃO (fictício): lateralidade não informada na requisição."


async def _abrir_todas(provider: SolicitacaoSqliteProvider, aghu: AghuSolicitacaoSimuladoProvider) -> List[Dict[str, Any]]:
    """Abre todas as solicitações fictícias (recebidas), como a Recepção faria."""
    return [
        await solicitacao_controller.abrir_solicitacao(numero, REC, "127.0.0.1", provider, aghu)
        for numero in aghu.listar_numeros()
    ]


async def _devolucoes_corrigidas(provider: SolicitacaoSqliteProvider, solicitacoes: List[Dict[str, Any]]) -> None:
    """Três devoluções na Recepção, já reapresentadas: ficam no histórico e nas métricas do painel."""
    for solicitacao, motivos in zip(solicitacoes, DEVOLUCOES_REAPRESENTADAS):
        painel = await ocorrencia_controller.devolver(solicitacao["id"], motivos, None, None, REC, "127.0.0.1", provider)
        await ocorrencia_controller.reapresentar(
            solicitacao["id"], painel["acoes"]["devolucao_aberta_id"], "Material corrigido pelo setor de origem",
            REC, "127.0.0.1", provider,
        )


async def _devolucao_aberta(provider: SolicitacaoSqliteProvider) -> None:
    """Uma HP ainda não retirada devolvida para correção, aguardando o material."""
    pagina = await retirada_controller.listar_solicitacoes("NAO_RETIRADO", {"tipo_exame": "HP"}, 1, 100, provider)
    alvo = next((s for s in pagina["items"] if not s["urgente"]), None)
    if alvo:
        await ocorrencia_controller.devolver(
            alvo["id"], DEVOLUCAO_ABERTA, None, OBSERVACAO_DEVOLUCAO, REC, "127.0.0.1", provider,
        )


async def _datas_de_abertura(session, solicitacoes: List[Dict[str, Any]]) -> None:
    """Espalha a abertura no SAP (marco de abertura) pelos últimos 4 dias, para a ordem das filas ficar realista."""
    inicio = datetime.now(timezone.utc) - timedelta(days=4)
    passo = timedelta(days=4) / max(len(solicitacoes), 1)
    for i, solicitacao in enumerate(solicitacoes):
        quando = (inicio + passo * i).isoformat()
        await session.execute(text("UPDATE solicitacoes_exame SET criado_em = :q WHERE id = :id"), {"q": quando, "id": solicitacao["id"]})
        await session.execute(
            text("UPDATE solicitacao_movimentacoes SET criado_em = :q WHERE solicitacao_id = :id AND tipo = 'ABERTURA'"),
            {"q": quando, "id": solicitacao["id"]},
        )
    await session.commit()


async def _avancar(provider: SolicitacaoSqliteProvider, solicitacoes: List[Dict[str, Any]]) -> None:
    """Leva as solicitações pelas fases com conteúdo fictício e variado em cada fase já percorrida.

    Cada tipo fica com exames em todos os pontos do caminho (pendente, rascunho, concluído,
    aguardando liberação, liberado e arquivado), e todo exame já passado por uma fase tem o
    formulário dela preenchido. A macro é feita ora pelo residente, ora pelo técnico.
    """
    por_tipo: Dict[str, List[Dict[str, Any]]] = {}
    for solicitacao in solicitacoes:
        por_tipo.setdefault(solicitacao["tipo_exame"], []).append(solicitacao)

    async def retirar(solicitacao):
        await retirada_controller.marcar_retirado(solicitacao["id"], REC, "127.0.0.1", provider)

    async def concluir(etapa, solicitacao, usuario, dados):
        await fase_controller.concluir_fase(etapa, solicitacao["id"], dados, usuario, "127.0.0.1", provider)

    async def salvar(etapa, solicitacao, usuario, dados):
        await fase_controller.salvar_fase(etapa, solicitacao["id"], dados, usuario, "127.0.0.1", provider)

    async def liberar(solicitacao, arquivar):
        """Liberação fictícia do laudo (e arquivamento), só onde a demonstração permite."""
        try:
            await laudo_controller.simular_liberacao(solicitacao["id"], PAT, "127.0.0.1", provider)
            if arquivar:
                await laudo_controller.arquivar_solicitacao(solicitacao["id"], PAT, "127.0.0.1", provider)
        except HTTPException:
            pass  # fora do modo de demonstração: fica aguardando a liberação

    async def processamento_hp(solicitacao, concluido):
        form = await fase_controller.obter_fase("PROCESSAMENTO", solicitacao["id"], LAB, provider)
        laminas = list(form["dados"]["laminas"] or [])
        especiais = textos.coloracoes_especiais(solicitacao)
        for cassete in form["cassetes_macro"][:2]:  # "Gerar nova lâmina" nos primeiros cassetes
            laminas += [{"cassete": cassete["identificacao"], "coloracao": c} for c in especiais]
        dados = {"laminas": laminas}
        await (concluir if concluido else salvar)("PROCESSAMENTO", solicitacao, LAB, dados)

    # HP: 5 ficam em "Não retirados"; as demais percorrem o caminho até o arquivo.
    hp = por_tipo.get("HP", [])
    for i, solicitacao in enumerate(hp[5:]):
        await retirar(solicitacao)
        estado = i % 9
        quem_faz_macro = LAB if i % 2 else RES
        if estado == 0:
            continue  # Macroscopia pendente, sem nada salvo
        if estado == 1:
            await salvar("MACROSCOPIA", solicitacao, quem_faz_macro, textos.macroscopia(solicitacao, completa=False))
            continue  # Macroscopia com rascunho (só a primeira amostra)
        await concluir("MACROSCOPIA", solicitacao, quem_faz_macro, textos.macroscopia(solicitacao))
        if estado == 2:
            continue  # Processamento pendente
        await processamento_hp(solicitacao, concluido=estado != 3)
        if estado == 3:
            continue  # Processamento com rascunho
        micro = textos.microscopia(solicitacao)
        if estado == 4:
            continue  # Microscopia pendente
        if estado == 5:
            await salvar("MICROSCOPIA", solicitacao, RES, {"pre_laudo": micro["pre_laudo"]})
            continue  # pré-laudo salvo, aguardando o patologista
        await salvar("MICROSCOPIA", solicitacao, RES, {"pre_laudo": micro["pre_laudo"]})
        await concluir("MICROSCOPIA", solicitacao, PAT, micro)
        if estado == 6:
            continue  # aguardando a liberação do laudo
        await liberar(solicitacao, arquivar=estado == 8)

    # IHQ pedida na Microscopia (corre em paralelo): uma em andamento, outra já com resultado.
    micro_pendentes = [c for c in hp[5:] if (await provider.buscar_por_id(c["id"]))["etapa_atual"] == "MICROSCOPIA"]
    for n, solicitacao in enumerate(micro_pendentes[:2]):
        await solicitacao_controller.encaminhar_solicitacao(
            solicitacao["id"], "IHQ", "Painel imuno-histoquímico para definição diagnóstica", PAT, "127.0.0.1", provider,
        )
        painel = {**solicitacao, "amostras": [{"descricao": "receptores hormonais mama"}]}
        await (concluir if n else salvar)("IHQ", solicitacao, PAT, textos.ihq(painel, completa=bool(n)))

    # Congelação: 1 em "Não retirados" (urgente); as demais pendente, em análise, concluída e arquivada.
    for i, solicitacao in enumerate(por_tipo.get("CO", [])[1:]):
        await retirar(solicitacao)
        estado = i % 5
        if estado == 0:
            continue
        if estado == 1:
            await salvar("CONGELACAO", solicitacao, RES, textos.congelacao(solicitacao, completa=False))
            continue
        await concluir("CONGELACAO", solicitacao, PAT, textos.congelacao(solicitacao))
        if estado >= 3:
            await liberar(solicitacao, arquivar=estado == 4)

    # Citologia: 1 de cada em "Não retirados"; as demais do processamento ao arquivo.
    for tipo in ("CG", "CCV"):
        for i, solicitacao in enumerate(por_tipo.get(tipo, [])[1:]):
            await retirar(solicitacao)
            estado = i % 5
            if estado == 0:
                continue  # Processamento pendente
            await concluir("PROCESSAMENTO", solicitacao, LAB, textos.processamento_cito(solicitacao))
            micro = textos.microscopia(solicitacao)
            if estado == 1:
                continue  # Microscopia pendente
            await salvar("MICROSCOPIA", solicitacao, RES, {"pre_laudo": micro["pre_laudo"]})
            if estado == 2:
                continue  # aguardando o patologista
            await concluir("MICROSCOPIA", solicitacao, PAT, micro)
            if estado == 4:
                await liberar(solicitacao, arquivar=True)

    # IHQ direta: pendente, em andamento e concluída.
    for i, solicitacao in enumerate(por_tipo.get("IHQ", [])[1:]):
        await retirar(solicitacao)
        if i % 3 == 1:
            await salvar("IHQ", solicitacao, RES, textos.ihq(solicitacao, completa=False))
        elif i % 3 == 2:
            await concluir("IHQ", solicitacao, PAT, textos.ihq(solicitacao))

    # Revisão de lâmina: pendente, com pré-laudo, concluída e arquivada.
    for i, solicitacao in enumerate(por_tipo.get("RL", [])[1:]):
        await retirar(solicitacao)
        estado = i % 4
        dados = textos.revisao(solicitacao)
        if estado == 0:
            continue
        await salvar("REVISAO", solicitacao, RES, {"qtd_laminas": dados["qtd_laminas"], "pre_laudo": dados["pre_laudo"]})
        if estado == 1:
            continue
        await concluir("REVISAO", solicitacao, PAT, dados)
        if estado == 3:
            await liberar(solicitacao, arquivar=True)

    # Ocorrências em texto (depois de alguma fase registrar informação, não cabe não conformidade).
    em_processamento = [c for c in hp[5:] if (await provider.buscar_por_id(c["id"]))["etapa_atual"] == "PROCESSAMENTO"]
    for solicitacao, texto in zip(em_processamento, OCORRENCIAS_TEXTO):
        await ocorrencia_controller.registrar(solicitacao["id"], False, [], None, texto, False, LAB, "127.0.0.1", provider)

    # A Macroscopia dividida igualmente entre residentes e técnicos.
    await fase_controller.distribuir_igualmente("MACROSCOPIA", None, RES, "127.0.0.1", provider)


async def _urgencias_manuais(provider: SolicitacaoSqliteProvider, solicitacoes: List[Dict[str, Any]]) -> None:
    """Marca manualmente duas urgências fictícias, pelas regras do sistema (perfil, justificativa e auditoria).

    Na Recepção, a HP não retirada com o pedido mais recente: sobe para o bloco das urgentes e mostra
    que, dentro dele, a ordem segue a data da solicitação. Na Microscopia, uma HP aguardando o patologista.
    """
    atuais = [await provider.buscar_por_id(s["id"]) for s in solicitacoes]
    candidatas = {
        etapa: sorted(
            (s for s in atuais if s["tipo_exame"] == "HP" and s["etapa_atual"] == etapa and not s["urgente"]),
            key=lambda s: (s.get("pedido_aghu_em") or s["criado_em"], s["id"]),
        )
        for etapa in ("RECEPCAO", "MICROSCOPIA")
    }
    if candidatas["RECEPCAO"]:
        await solicitacao_controller.alterar_urgencia(
            candidatas["RECEPCAO"][-1]["id"], True, MOTIVO_URGENCIA_RECEPCAO, REC, "127.0.0.1", provider,
        )
    if candidatas["MICROSCOPIA"]:
        await solicitacao_controller.alterar_urgencia(
            candidatas["MICROSCOPIA"][0]["id"], True, MOTIVO_URGENCIA_PATOLOGISTA, PAT, "127.0.0.1", provider,
        )


def main() -> None:
    """Valida o ambiente, aplica as migrações e executa a carga de demonstração."""
    args = _argumentos()
    if not args.confirm:
        raise SystemExit("Nada foi feito. Rode com --confirm para carregar os dados fictícios.")
    if settings.ENV == "production":
        raise SystemExit("A carga de demonstração não roda em produção.")
    if settings.AGHU_PROVIDER_TYPE != "SIMULADO":
        raise SystemExit("A carga de demonstração exige AGHU_PROVIDER_TYPE=SIMULADO.")
    os.makedirs("data", exist_ok=True)
    command.upgrade(Config("alembic.ini"), "head")  # fora do loop assíncrono (o env.py do Alembic usa asyncio.run)
    asyncio.run(_carga(os.getenv("SQLITE_DSN") or settings.APP_DB_URL))


async def _carga(dsn: str) -> None:
    """Cria usuários, abre as solicitações fictícias e as distribui pelas fases."""
    engine = create_async_engine(dsn)
    fabrica = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with fabrica() as session:
            await _usuarios(session)  # mesmo num banco já carregado: cria os usuários de demonstração que faltam
            total = (await session.execute(text("SELECT COUNT(*) FROM solicitacoes_exame"))).scalar()
            if total:
                print("Usuários de demonstração atualizados. O banco já tem solicitações, então os exames "
                      "fictícios não foram recarregados (para isso, renomeie data/app.db e rode de novo).")
                return
            provider = SolicitacaoSqliteProvider(session)
            aghu = AghuSolicitacaoSimuladoProvider(settings.AGHU_SIMULADO_PATH)
            solicitacoes = await _abrir_todas(provider, aghu)
            await _datas_de_abertura(session, solicitacoes)
            await _devolucoes_corrigidas(provider, solicitacoes)
            await _avancar(provider, solicitacoes)
            await _urgencias_manuais(provider, solicitacoes)
            await _devolucao_aberta(provider)
        print(f"Carga concluída: {len(solicitacoes)} solicitações fictícias e {len(USUARIOS)} usuários de demonstração.")
        print("Usuários: " + ", ".join(f"{u} ({p})" for u, p in USUARIOS.items()))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    main()
