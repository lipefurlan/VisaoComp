"""A corrida entre cancelar um treino `na_fila` e o scheduler lanca-lo (§10).

Os dois lados escrevem `treinos.status` de threads e sessoes diferentes. Antes do
UPDATE condicional, o ultimo commit vencia:

- se o cancelamento chegasse depois, a linha virava `cancelado` com o worker
  vivo. O tick so acompanha `executando`, entao aquele processo nunca mais era
  observado e a fila lancava o proximo por cima - dois processos CUDA nos 6 GB;
- se chegasse antes, o lancamento sobrescrevia com `executando` e o treino que o
  usuario cancelou rodava ate o fim.

Aqui a corrida e encenada na ordem, sem threads: o estado intermediario e
exatamente o que a outra thread teria deixado.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from app.models import Projeto, StatusTreino, Treino
from app.services.training_scheduler import TrainingScheduler


@pytest.fixture
def treino_na_fila(sessao: Session, empresa, tmp_path) -> Treino:
    projeto = Projeto(empresa_id=empresa.id, nome="Tubos", slug="tubos")
    sessao.add(projeto)
    sessao.flush()
    treino = Treino(
        projeto_id=projeto.id,
        nome="t1",
        status=StatusTreino.na_fila,
        # tmp_path, nao caminho relativo: `_lancar` faz mkdir de verdade e
        # escreve params.json antes do Popen - isso sujaria o repositorio.
        pasta=str(tmp_path / "run"),
        epochs=1,
    )
    sessao.add(treino)
    sessao.commit()
    return treino


class TestCancelamento:
    def _cancelar(self, cliente, cabecalho, projeto_id: int, treino_id: int):
        return cliente.post(
            f"/api/projetos/{projeto_id}/treinos/{treino_id}/cancelar", headers=cabecalho
        )

    def test_cancela_o_que_ainda_esta_na_fila(self, cliente, autenticado, sessao, treino_na_fila):
        cabecalho = autenticado()

        r = self._cancelar(cliente, cabecalho, treino_na_fila.projeto_id, treino_na_fila.id)

        assert r.status_code == 200
        sessao.refresh(treino_na_fila)
        assert treino_na_fila.status is StatusTreino.cancelado

    def test_nao_sobrescreve_um_treino_que_o_scheduler_ja_lancou(
        self, cliente, autenticado, sessao, treino_na_fila
    ):
        """O caso que criava o processo orfao.

        O scheduler ja reivindicou a linha (`executando`) enquanto o pedido de
        cancelamento estava em voo. O UPDATE condicional nao encontra mais
        `na_fila`, entao o handler cai no caminho de cancelamento suave em vez de
        escrever `cancelado` por cima e abandonar o worker.
        """
        cabecalho = autenticado()
        treino_na_fila.status = StatusTreino.executando
        treino_na_fila.pid = 999999  # processo que nao existe
        sessao.commit()

        r = self._cancelar(cliente, cabecalho, treino_na_fila.projeto_id, treino_na_fila.id)

        assert r.status_code == 200
        sessao.refresh(treino_na_fila)
        # Continua `executando`: quem encerra e o scheduler, ao ver o done.json.
        assert treino_na_fila.status is StatusTreino.executando

    def test_treino_ja_encerrado_devolve_409(self, cliente, autenticado, sessao, treino_na_fila):
        cabecalho = autenticado()
        treino_na_fila.status = StatusTreino.concluido
        sessao.commit()

        r = self._cancelar(cliente, cabecalho, treino_na_fila.projeto_id, treino_na_fila.id)

        assert r.status_code == 409

    def test_operador_nao_cancela(self, cliente, autenticado, treino_na_fila):
        from app.models import Perfil

        r = self._cancelar(
            cliente,
            autenticado(Perfil.operador),
            treino_na_fila.projeto_id,
            treino_na_fila.id,
        )

        assert r.status_code == 403


class TestLancamento:
    def test_nao_lanca_um_treino_cancelado_no_meio(self, sessao, treino_na_fila, monkeypatch):
        """O outro lado da corrida: o usuario cancelou entre o SELECT e o lancamento.

        Sem a reivindicacao condicional, `_lancar` sobrescrevia `cancelado` com
        `executando` e o treino rodava ate o fim.
        """
        scheduler = TrainingScheduler()
        chamou_popen = False

        def _popen_proibido(*_args, **_kwargs):
            nonlocal chamou_popen
            chamou_popen = True
            raise AssertionError("nao deveria ter lancado o worker")

        monkeypatch.setattr("subprocess.Popen", _popen_proibido)

        # Estado que a outra thread deixou depois do SELECT do scheduler.
        treino_na_fila.status = StatusTreino.cancelado
        treino_na_fila.finalizado_em = datetime.now(UTC)
        sessao.commit()

        scheduler._lancar(sessao, treino_na_fila)

        assert chamou_popen is False
        sessao.refresh(treino_na_fila)
        assert treino_na_fila.status is StatusTreino.cancelado

    def test_reivindica_antes_de_qualquer_trabalho(self, sessao, treino_na_fila, monkeypatch):
        """Ao reivindicar, a linha ja vai para `executando` - antes do Popen.

        E o que impede o cancelamento concorrente de achar `na_fila` e escrever
        por cima depois que o processo ja existe.
        """
        scheduler = TrainingScheduler()
        estado_no_popen = {}

        def _popen_espiao(*_args, **_kwargs):
            with_sessao = sessao.get(Treino, treino_na_fila.id)
            sessao.refresh(with_sessao)
            estado_no_popen["status"] = with_sessao.status
            raise OSError("worker nao lancado de proposito")

        monkeypatch.setattr("subprocess.Popen", _popen_espiao)

        scheduler._lancar(sessao, treino_na_fila)

        assert estado_no_popen["status"] is StatusTreino.executando
        sessao.refresh(treino_na_fila)
        # Popen falhou: o treino termina como `falhou`, nao preso em `executando`.
        assert treino_na_fila.status is StatusTreino.falhou


def test_orfaos_sao_reconciliados_no_start(sessao, treino_na_fila):
    """API reiniciada com um treino `executando`: sem isto a fila trava para sempre."""
    treino_na_fila.status = StatusTreino.executando
    treino_na_fila.pid = 999999  # nao existe
    treino_na_fila.pid_create_time = 1.0
    sessao.commit()

    scheduler = TrainingScheduler()
    orfaos = scheduler.orfaos(sessao)

    assert [t.id for t in orfaos] == [treino_na_fila.id]
