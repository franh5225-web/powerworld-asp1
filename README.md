# PowerWorld ASP 1

Ferramenta em **Python puro** para apoiar estudos de **Análise de Sistemas de Potência 1 (ASP 1)**
com o PowerWorld Simulator.

Você descreve o sistema elétrico (barras, geradores, cargas, linhas, transformadores,
shunts) em um arquivo **YAML** e a ferramenta:

- **valida** os dados de entrada;
- calcula a **matriz Ybus** em Python;
- gera o **arquivo AUX** para importar no PowerWorld;
- gera um **AUX de exportação** para o PowerWorld salvar os resultados em CSV;
- **processa** os CSVs exportados e gera um **relatório final** em Markdown.

> Não usa nenhuma IA/LLM e não depende de serviços externos. É só Python rodando na sua
> máquina + o PowerWorld para resolver o fluxo de carga. A única dependência é o `pyyaml`.

O fluxo de carga é resolvido **manualmente** dentro do PowerWorld (a versão estudante não
inclui automação). A ferramenta cuida da entrada (gerar o AUX) e da saída (processar os
CSVs e montar o relatório).

---

## Pré-requisitos

| Requisito | Versão | Observação |
|---|---|---|
| Python | 3.9+ | Testado no Windows 11 |
| PyYAML | qualquer | instalada via `requirements.txt` |
| PowerWorld Simulator | Qualquer (estudante serve) | só Windows; fluxo resolvido manualmente |

A parte em Python (validar, gerar AUX, calcular Ybus, processar resultados) funciona
**sem o PowerWorld instalado**. O PowerWorld só é necessário para resolver o fluxo de carga.

---

## Instalação

```powershell
# Clonar o repositório
git clone https://github.com/<seu-usuario>/powerworld-asp1.git
cd powerworld-asp1

# Criar o ambiente virtual e instalar a dependência
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

No Linux/macOS use `source .venv/bin/activate` (a etapa do PowerWorld continua só no Windows).

---

## Início rápido (com o exemplo incluído)

```powershell
# 1) Validar a entrada de exemplo
python scripts\validate_input.py --input cases\sistema6barras.yaml --pretty

# 2) Gerar o AUX + a matriz Ybus a partir do YAML
python scripts\build_powerworld_case.py --input cases\sistema6barras.yaml --pretty
```

O segundo comando imprime a pasta criada em `logs/...`, contendo:

- `input/powerworld_case.aux` — pronto para importar no PowerWorld;
- `input/ybus.csv` — matriz Ybus em pu (calculada em Python);
- `report/build_summary.md` — resumo do build.

---

## O atalho `asp.py` (menos comandos para digitar)

Em vez de chamar cada script com caminhos e parâmetros longos, o `asp.py` orquestra o
fluxo com comandos curtos:

```powershell
python asp.py <comando> <aula> [cenário]
```

| Comando | O que faz |
| --- | --- |
| `aux` | Gera o AUX de exportação manual e mostra os caminhos |
| `proc` | Processa os CSVs exportados do PowerWorld |
| `rel` | Gera o relatório final em Markdown |
| `finish` | Roda `proc` + `rel` em sequência |
| `show` | Só mostra os caminhos da pasta da aula |

O argumento `<aula>` aceita `5`, `05`, `ap5` ou `aula_pratica_05` (todos equivalem à pasta
`aula_pratica_05`). O `<cenário>` é opcional e aponta para uma subpasta da questão:

```powershell
python asp.py aux 06 q1_caso_base
python asp.py finish 06 q1_caso_base
```

Use `--year` para mudar o ano da pasta (padrão `2026`).

---

## Fluxo completo (o que eu fazia no período)

1. **Gerar o AUX de exportação** com o atalho:
   ```powershell
   python asp.py aux 06 q1_caso_base
   ```
2. **No PowerWorld:** abra o caso, **Window → Load Auxiliary** e carregue o
   `manual_run_export.aux` gerado.
3. **Resolva o fluxo de carga** (**Tools → Solve Power Flow**, ou tecla **F5**). O AUX faz
   o PowerWorld exportar os CSVs de barras, ramos, geradores e cargas para a pasta `output/`.
4. **Gerar o relatório** com:
   ```powershell
   python asp.py finish 06 q1_caso_base
   ```
   Isso processa os CSVs e cria o `report/relatorio_final.md` e o `report/resumo_tecnico.md`.

> Como alternativa ao passo 1, você pode descrever o sistema em YAML e gerar o caso com
> `python scripts\build_powerworld_case.py --input meu_estudo.yaml --pretty`, importando o
> `powerworld_case.aux` resultante no PowerWorld.

---

## O que cada script faz

| Script | Função |
| --- | --- |
| `asp.py` | Atalho que orquestra todo o fluxo com comandos curtos |
| `scripts/validate_input.py` | Valida o YAML (barra Slack única, tipos, referências, modelo ZIP, LTC…) |
| `scripts/build_powerworld_case.py` | Gera o AUX, a matriz Ybus (modelo pi) e o resumo do build |
| `scripts/build_manual_aux.py` | Gera o AUX que faz o PowerWorld exportar os resultados em CSV |
| `scripts/process_results.py` | Lê os CSVs exportados e gera a tabela e o resumo técnico |
| `scripts/report_generator.py` | Preenche o template e gera `relatorio_final.md` |
| `scripts/utils.py` | Funções auxiliares usadas pelos demais scripts |

**Cálculo da Ybus:** modelo pi para linhas (tap = 1) e modelo pi com tap off-nominal para
transformadores; shunts entram na diagonal; ramos com status `aberto` são ignorados. Cada
célula do CSV fica no formato `+G+Bj` (pu).

---

## Estrutura de pastas

```
powerworld-asp1/
├── asp.py                      ← Atalho principal (comandos curtos)
├── requirements.txt
├── README.md
│
├── scripts/
│   ├── validate_input.py
│   ├── build_powerworld_case.py
│   ├── build_manual_aux.py
│   ├── process_results.py
│   ├── report_generator.py
│   └── utils.py
│
├── assets/
│   ├── input-template.yaml     ← Template completo do estudo
│   └── report-template.md
│
├── references/
│   ├── asp1-data-schema.md     ← Descrição de todos os campos do YAML
│   └── manual-aux-workflow.md  ← O fluxo manual no PowerWorld em detalhe
│
├── cases/
│   └── sistema6barras.yaml     ← Exemplo de entrada pronto para usar
│
└── logs/                       ← Criada em execução (não versionada)
    └── <ano>/<aula>/<cenário>/
        ├── input/   ← AUX e Ybus gerados
        ├── output/  ← CSVs exportados do PowerWorld
        └── report/  ← Relatório final e resumo técnico
```

---

## Formato do arquivo de entrada (YAML)

Todos os valores elétricos são em **por unidade (pu)** referenciados à `base_mva`. O
arquivo descreve `estudo`, `caso_base`, `barras`, `geradores`, `cargas`, `ramos`,
`transformadores`, `shunts` e `cenarios`. Veja:

- [`assets/input-template.yaml`](assets/input-template.yaml) — template comentado;
- [`references/asp1-data-schema.md`](references/asp1-data-schema.md) — referência de cada campo.

---

Desenvolvido por **Francisco Holanda de Melo** — Engenharia Elétrica, UFPE.
