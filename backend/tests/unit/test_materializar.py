"""§17: materializacao com hardlink e fallback de copia; hash estavel."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
import yaml

from app.services.materializar import (
    ItemDataset,
    calcular_hash,
    conferir_hash,
    materializar,
)
from app.services.split import Particao

NOMES = {0: "Tubo Com Defeito", 1: "Tubo Normal"}


@pytest.fixture
def origem(tmp_path: Path) -> Path:
    pasta = tmp_path / "images"
    pasta.mkdir()
    return pasta


def item(
    origem: Path,
    numero: int,
    particao: Particao = Particao.train,
    *,
    conteudo: bytes = b"\xff\xd8jpeg-falso",
    label: str = "0 0.500000 0.500000 0.200000 0.200000\n",
) -> ItemDataset:
    arquivo = origem / f"foto{numero}.jpg"
    arquivo.write_bytes(conteudo)
    return ItemDataset(
        imagem_id=numero,
        particao=particao,
        caminho_imagem=arquivo,
        sha256=f"sha{numero}",
        nome_arquivo=arquivo.name,
        conteudo_label=label,
    )


class TestArvore:
    def test_cria_images_e_labels_por_particao(self, origem, tmp_path):
        itens = [item(origem, 1), item(origem, 2, Particao.val)]

        r = materializar(itens, destino=tmp_path / "v1", nomes_classes=NOMES)

        assert (r.pasta / "images" / "train" / "foto1.jpg").is_file()
        assert (r.pasta / "labels" / "train" / "foto1.txt").is_file()
        assert (r.pasta / "images" / "val" / "foto2.jpg").is_file()
        assert r.por_particao == {"train": 1, "val": 1}

    def test_label_e_copia_com_o_conteudo_do_momento(self, origem, tmp_path):
        itens = [item(origem, 1, label="1 0.100000 0.100000 0.300000 0.300000\n")]

        r = materializar(itens, destino=tmp_path / "v1", nomes_classes=NOMES)

        texto = (r.pasta / "labels" / "train" / "foto1.txt").read_text(encoding="utf-8")
        assert texto == "1 0.100000 0.100000 0.300000 0.300000\n"

    def test_imagem_entra_como_hardlink(self, origem, tmp_path):
        """Mesmo inode: nao duplica os ~400 MB do dataset."""
        itens = [item(origem, 1)]

        r = materializar(itens, destino=tmp_path / "v1", nomes_classes=NOMES)

        materializada = r.pasta / "images" / "train" / "foto1.jpg"
        assert r.hardlinks == 1
        assert r.copias == 0
        assert os.stat(materializada).st_ino == os.stat(itens[0].caminho_imagem).st_ino

    def test_cai_para_copia_quando_o_hardlink_falha(self, origem, tmp_path, monkeypatch):
        """Volume diferente ou FAT32: copia resolve, so ocupa espaco."""
        monkeypatch.setattr(os, "link", lambda *_: (_ for _ in ()).throw(OSError("cross-device")))
        itens = [item(origem, 1)]

        r = materializar(itens, destino=tmp_path / "v1", nomes_classes=NOMES)

        assert (r.hardlinks, r.copias) == (0, 1)
        assert (r.pasta / "images" / "train" / "foto1.jpg").read_bytes() == b"\xff\xd8jpeg-falso"

    def test_refazer_a_versao_limpa_a_pasta(self, origem, tmp_path):
        destino = tmp_path / "v1"
        materializar(
            [item(origem, 1), item(origem, 9, Particao.val)], destino=destino, nomes_classes=NOMES
        )

        materializar(
            [item(origem, 2), item(origem, 3, Particao.val)], destino=destino, nomes_classes=NOMES
        )

        restantes = {p.name for p in (destino / "images" / "train").iterdir()}
        assert restantes == {"foto2.jpg"}

    def test_dataset_vazio_e_erro(self, tmp_path):
        with pytest.raises(ValueError, match="sem imagens"):
            materializar([], destino=tmp_path / "v1", nomes_classes=NOMES)


class TestDataYaml:
    def test_formato_esperado_pelo_ultralytics(self, origem, tmp_path):
        itens = [item(origem, 1), item(origem, 2, Particao.val)]

        r = materializar(itens, destino=tmp_path / "v3", nomes_classes=NOMES)
        dados = yaml.safe_load(r.data_yaml.read_text(encoding="utf-8"))

        assert dados["path"] == str(tmp_path / "v3").replace("\\", "/")
        assert dados["train"] == "images/train"
        assert dados["val"] == "images/val"
        assert dados["nc"] == 2
        # `names` como dict com chave int - nao lista.
        assert dados["names"] == {0: "Tubo Com Defeito", 1: "Tubo Normal"}

    def test_test_so_aparece_quando_existe(self, origem, tmp_path):
        sem_teste = materializar(
            [item(origem, 1), item(origem, 2, Particao.val)],
            destino=tmp_path / "a",
            nomes_classes=NOMES,
        )
        com_teste = materializar(
            [item(origem, 3), item(origem, 4, Particao.val), item(origem, 5, Particao.test)],
            destino=tmp_path / "b",
            nomes_classes=NOMES,
        )

        assert "test" not in yaml.safe_load(sem_teste.data_yaml.read_text(encoding="utf-8"))
        assert (
            yaml.safe_load(com_teste.data_yaml.read_text(encoding="utf-8"))["test"] == "images/test"
        )

    def test_acento_nao_vira_escape(self, origem, tmp_path):
        """`allow_unicode=True`: "Válvula" no yaml, nao "V\\xE1lvula"."""
        r = materializar(
            [item(origem, 1), item(origem, 2, Particao.val)],
            destino=tmp_path / "v1",
            nomes_classes={0: "Válvula", 1: "Tubo Normal"},
        )

        assert "Válvula" in r.data_yaml.read_text(encoding="utf-8")


class TestHash:
    def test_independe_da_ordem_de_entrada(self, origem):
        itens = [item(origem, 1), item(origem, 2, Particao.val), item(origem, 3)]

        assert calcular_hash(itens) == calcular_hash(list(reversed(itens)))

    def test_muda_quando_uma_caixa_muda(self, origem):
        """O ponto todo: editar um rotulo depois de versionar tem de ser detectavel."""
        antes = [item(origem, 1, label="0 0.500000 0.500000 0.200000 0.200000\n")]
        depois = [item(origem, 1, label="0 0.510000 0.500000 0.200000 0.200000\n")]

        assert calcular_hash(antes) != calcular_hash(depois)

    def test_muda_quando_a_particao_muda(self, origem):
        assert calcular_hash([item(origem, 1, Particao.train)]) != calcular_hash(
            [item(origem, 1, Particao.val)]
        )

    def test_muda_quando_entra_imagem(self, origem):
        um = [item(origem, 1)]
        dois = [item(origem, 1), item(origem, 2)]

        assert calcular_hash(um) != calcular_hash(dois)

    def test_conferir_hash(self, origem):
        itens = [item(origem, 1)]
        esperado = calcular_hash(itens)

        assert conferir_hash(itens, esperado)
        assert not conferir_hash(itens + [item(origem, 2)], esperado)
