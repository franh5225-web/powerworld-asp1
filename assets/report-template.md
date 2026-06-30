# Relatório de Aula Prática — ASP 1

## 1. Identificação

**Disciplina:** Análise de Sistemas de Potência 1  
**Professor:** Methodio Varejão de Godoy 
**Aluno:** Francisco Holanda de Melo  
**Estudo:** {{nome_estudo}}  
**Data:** {{data_execucao}}  

---

## 2. Objetivo

{{objetivo_do_estudo}}

---

## 3. Descrição do Caso Base

O caso base foi montado no PowerWorld a partir dos dados fornecidos na questão.

### Condição operativa inicial

{{descricao_caso_base}}

### Critérios adotados

| Grandeza | Critério |
|---|---|
| Tensão mínima | 0,95 pu |
| Tensão máxima | 1,05 pu |
| Carregamento máximo | 100% |
| Faixa de alerta de carregamento | ≥ 90% e ≤ 100% |

---

## 4. Dados Utilizados

### 4.1 Barras

| Barra | Nome | Tipo | Tensão nominal | V especificada | Ângulo |
|---|---|---|---|---|---|
{{tabela_barras}}

---

### 4.2 Geradores

| Gerador | Barra | Pg (MW) | Qg (MVAr) | V setpoint (pu) | Qmin | Qmax |
|---|---|---:|---:|---:|---:|---:|
{{tabela_geradores}}

---

### 4.3 Cargas

| Carga | Barra | P (MW) | Q (MVAr) | Modelo | Status |
|---|---|---:|---:|---|---|
{{tabela_cargas}}

---

### 4.4 Linhas de Transmissão

| Linha | De | Para | R (pu) | X (pu) | B (pu) | Limite (MVA) |
|---|---:|---:|---:|---:|---:|---:|
{{tabela_linhas}}

---

### 4.5 Transformadores

| Trafo | De | Para | R (pu) | X (pu) | Tap | Controle automático |
|---|---:|---:|---:|---:|---:|---|
{{tabela_transformadores}}

---

### 4.6 Equipamentos de Compensação / GD

| Equipamento | Tipo | Barra | P (MW) | Q (MVAr) | Status |
|---|---|---:|---:|---:|---|
{{tabela_equipamentos}}

---

## 5. Metodologia

A simulação foi realizada no PowerWorld por meio de estudos de fluxo de carga em regime permanente.

Inicialmente, foi montado o caso base com os dados da questão. Em seguida, foram executados os cenários solicitados, alterando parâmetros como carga ativa, carga reativa, modelo de carga, estado de capacitores/reatores, setpoint de tensão, tap de transformadores, compensador síncrono ou geração distribuída, conforme o comando da atividade.

Os resultados foram exportados pelo PowerWorld em arquivos CSV e processados em Python para organização das tabelas, identificação de tensões críticas, perdas, geração, carga e carregamento dos ramos.

---

## 6. Resultados do Caso Base

### 6.1 Tensões nas Barras

| Barra | V (pu) | Ângulo (graus) | Status |
|---|---:|---:|---|
{{tabela_tensoes_base}}

---

### 6.2 Fluxos e Carregamentos

| Ramo | De | Para | P (MW) | Q (MVAr) | Perdas MW | Perdas MVAr | Carregamento MVA (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
{{tabela_ramos_base}}

---

### 6.3 Observação do Caso Base

{{analise_caso_base}}

---

## 7. Cenários Simulados

{{descricao_cenarios}}

---

## 8. Tabela Comparativa

| Cenário | V mínima (pu) | Barra crítica | Linha mais carregada | Carregamento MVA (%) | Perdas MW | Perdas MVAr | Status operativo |
|---|---:|---|---|---:|---:|---:|---|
{{tabela_comparativa}}

---

## 9. Análise Física dos Resultados

{{analise_fisica}}

Ao analisar os resultados, deve-se separar a observação numérica da interpretação elétrica. Alterações na potência reativa, compensação shunt, tap de transformador, modelo de carga e geração distribuída afetam diretamente o perfil de tensão, as perdas e o carregamento dos ramos.

O carregamento apresentado neste relatório corresponde ao carregamento em MVA exportado pelo PowerWorld. Esse valor pode diferir do indicador visual de carregamento em corrente, mostrado na interface como percentual em Ampères.

---

## 10. Prints / Capturas Necessárias

Inserir no relatório as seguintes capturas, quando solicitadas pela questão:

- Tela principal do sistema no PowerWorld;
- Tensões em módulo e ângulo nas barras;
- Fluxos de potência ativa e reativa nos ramos;
- Carregamento das linhas e transformadores;
- Posição do tap, quando houver transformador;
- Status de capacitores, reatores, compensador síncrono ou GD;
- Relatório de fluxo de potência do PowerWorld.

---

## 11. Conclusão

{{conclusao_tecnica}}

---

## 12. Arquivos Gerados

| Arquivo | Descrição |
|---|---|
| entrada_estudo.yaml | Dados estruturados do estudo |
| resultados_barras.csv | Dados básicos das barras |
| all_barras.csv | Tensões e ângulos das barras |
| resultados_ramos.csv | Fluxos, perdas e carregamento MVA |
| resultados_geradores.csv | Potências geradas |
| resultados_cargas.csv | Potências consumidas |
| tabela_resultados.csv | Tabela final comparativa |
| resumo_tecnico.md | Resumo técnico da execução |
| relatorio_final.md | Relatório final gerado automaticamente |

---

## 13. Observações

{{observacoes_finais}}