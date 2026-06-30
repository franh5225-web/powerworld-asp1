# ASP1 Data Schema

## Objetivo

Padronizar como questões de Análise de Sistemas de Potência 1 são convertidas em dados estruturados antes de gerar arquivos para o PowerWorld, executar simulações e organizar resultados.

Este schema foi pensado para tarefas típicas envolvendo:

- caso base;
- fluxo de carga;
- variação de carga ativa;
- variação de carga reativa;
- tensão em barras;
- ângulo de tensão;
- perdas em linhas;
- carregamento de linhas;
- capacitores;
- reatores;
- compensador síncrono;
- transformadores;
- tap offline;
- CDC/LTC;
- modelos de carga;
- geração distribuída;
- comparação entre cenários.

---

## Estrutura principal

```yaml
estudo:
  nome:
  disciplina: ASP 1
  professor:
  tipo:
  base_mva:
  sistema_unidades:
  descricao:
  observacoes:

caso_base:
  nome:
  descricao:
  objetivo:
  condicao_operativa:
  observacoes:

barras:
  - numero:
    nome:
    tipo:
    tensao_nominal_kv:
    v_pu:
    angulo_graus:
    area:
    zona:
    observacoes:

geradores:
  - id:
    barra:
    nome:
    status:
    pg_mw:
    qg_mvar:
    pmin_mw:
    pmax_mw:
    qmin_mvar:
    qmax_mvar:
    v_setpoint_pu:
    barra_regulada:
    tipo_fonte:
    observacoes:

cargas:
  - id:
    barra:
    nome:
    status:
    pl_mw:
    ql_mvar:
    fator_potencia:
    tipo_fp:
    modelo_carga:
      tipo:
      p_constante_percent:
      p_corrente_percent:
      p_impedancia_percent:
      q_constante_percent:
      q_corrente_percent:
      q_impedancia_percent:
    observacoes:

ramos:
  - id:
    nome:
    tipo:
    de:
    para:
    circuito:
    status:
    r_pu:
    x_pu:
    b_pu:
    g_pu:
    limite_mva:
    observacoes:

transformadores:
  - id:
    nome:
    de:
    para:
    circuito:
    status:
    tensao_de_kv:
    tensao_para_kv:
    r_pu:
    x_pu:
    b_pu:
    g_pu:
    limite_mva:
    tap:
    defasagem_graus:
    controle_automatico:
    barra_controlada:
    v_alvo_pu:
    v_min_pu:
    v_max_pu:
    observacoes:

shunts:
  - id:
    nome:
    barra:
    tipo:
    status:
    q_mvar:
    g_mw:
    observacoes:

compensadores_sincronos:
  - id:
    barra:
    nome:
    status:
    pg_mw:
    qg_mvar:
    qmin_mvar:
    qmax_mvar:
    v_setpoint_pu:
    barra_regulada:
    observacoes:

geracao_distribuida:
  - id:
    barra:
    nome:
    status:
    pg_mw:
    qg_mvar:
    fator_potencia:
    tipo_fonte:
    despachavel:
    observacoes:

cenarios:
  - nome:
    descricao:
    objetivo:
    alteracoes:
      cargas:
      geradores:
      shunts:
      transformadores:
      compensadores_sincronos:
      geracao_distribuida:
      modelo_carga:
    saidas:
      - tensoes_barras
      - angulos_barras
      - fluxos_linhas
      - perdas
      - carregamento_linhas
      - geracao
      - resumo_tecnico

saidas_desejadas:
  - tensoes_barras
  - angulos_barras
  - fluxos_linhas
  - perdas
  - carregamento_linhas
  - geracao
  - tabela_comparativa
  - resumo_tecnico
  - conclusao_relatorio