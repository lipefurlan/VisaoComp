# VisãoComp — instruções para o Claude Code

Plataforma web do TCC "Sistema de Visão Computacional": coleta → rotulagem → treino YOLO11 (Ultralytics 8.3.168, RTX 3060 6 GB) → avaliação → inspeção ao vivo com contagem por peça + gestão (dashboard, regras de saída, licença).

## Fonte da verdade
- **`PLANO.md`** é o plano completo (22 seções). Implemente fase a fase (§14: F0 → F7), respeitando o escopo M/S/F (§3) e a ordem de corte. Não invente arquitetura nova: §5, §7, §8, §10, §11 e §12 já definem componentes, modelo de dados, API, worker de treino, inferência e árvore do repositório.
- Antes de cada fase, releia a seção correspondente e os riscos (§19). Ao terminar, marque no `PLANO.md` os critérios de aceite cumpridos.

## Ambiente (Windows 11, sem Docker)
- Backend Python 3.11 em `backend/.venv`; torch **cu126** (ver §13 e o go/no-go); frontend React + Vite + TS + Tailwind em `frontend/`.
- Nunca use `--reload` com treino ativo; treino/avaliação/export rodam em subprocesso (§10) e só a API escreve no SQLite.
- Segredos só em `.env`. Nunca copie nada de `C:\projetos\DETEKTA_PY\core\cloud.py`.

## Legado (somente leitura)
- App antigo: `C:\projetos\DETEKTA_PY` · dataset de tubos: `C:\projetos\Modelo_Tubos\data` · fotos brutas: `C:\projetos\Fotos_Tubos_2`.
- `DETEKTA_PY/modelo_ia/train3` e `my_model.pt` são de OUTRO projeto (géis, 6 classes); só `my_model_tubos.pt` é de tubos, e sem métricas registradas.

## Convenções
- Idioma de UI, domínio e docs: pt-BR. Identificadores de domínio em pt-BR, infraestrutura em inglês.
- Commits pequenos por passo do roteiro; cada PR referencia a seção do plano.
