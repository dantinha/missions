# 001 — O arquivo que chega quebrado

## 📌 O Caso e o Problema

Todo dia de manhã cedo cai um arquivo na pasta de um time de dados: o extrato de pedidos que um parceiro exporta e manda por FTP. Um job pega esse arquivo, carrega numa tabela, e essa tabela alimenta o relatório de vendas que a diretoria olha antes das 9h.

Umas poucas vezes por mês o arquivo vem diferente do combinado — uma coluna a menos, a data em outro formato, linhas repetidas, o encoding trocado, ou às vezes o parceiro exporta o arquivo vazio por erro dele. O job carrega assim mesmo. O número do relatório sai errado, ninguém percebe na hora, e o problema só aparece dias depois quando o financeiro cruza com outra fonte e reclama.

O time está cansado de descobrir tarde. A pergunta que trouxeram é: *dá pra parar o arquivo ruim antes de ele entrar, em vez de limpar a bagunça depois?*

---

## 🛡️ A Solução: Portão de Qualidade de Dados (`portao.py`)

Foi desenvolvido um **Portão de Entrada de Dados (Data Quality Gate)** que inspeciona o arquivo antes da etapa de ingestão. O portão opera como um guardião determinístico:
- **Arquivo bom:** sai com código de status `0` e o job de carga prossegue.
- **Arquivo ruim:** sai com código de status `1`, interrompe o pipeline e emite um relatório claro, legível e acionável para o plantonista das 6h da manhã.

---

## ⚡ Como Rodar (1 Comando)

Não requer nenhuma instalação de dependências ou serviços externos. Roda com **Python 3 padrão**.

### 1. Inspecionar um arquivo específico
```bash
python portao.py dados/pedidos_2026-08-01.csv
```
*(ou a partir da raiz do repositório)*:
```bash
python missions/001-arquivo-quebrado/portao.py missions/001-arquivo-quebrado/dados/pedidos_2026-08-01.csv
```

### 2. Inspecionar todos os arquivos da pasta em lote
```bash
python portao.py --dir dados/
```

### 3. Executar a suíte de testes automatizados
```bash
python -m unittest test_portao.py
```
*(ou a partir da raiz)*:
```bash
python -m unittest missions/001-arquivo-quebrado/test_portao.py
```

---

## 📊 Diagnóstico dos Arquivos do Caso (`dados/`)

Abaixo está o resultado da inspeção realizada pelo portão nos arquivos de exemplo fornecidos:

| Arquivo | Status | Diagnóstico / Motivo |
| :--- | :--- | :--- |
| `pedidos_2026-08-01.csv` | ✅ **APROVADO** | Arquivo íntegro, UTF-8 correto, todas as colunas e tipos válidos. |
| `pedidos_2026-08-02.csv` | ✅ **APROVADO** | UTF-8 íntegro com acentuação legítima preservada nas observações. |
| `pedidos_2026-08-05.csv` | 🚫 **BARRADO** | Cabeçalho fora do contrato: coluna obrigatória `status` ausente. |
| `pedidos_2026-08-08.csv` | 🚫 **BARRADO** | Tipos inválidos: `valor_total` com `"N/A"`, `"1.234,50"` e `"R$ 60,00"`; `itens` com `"três"`. |
| `pedidos_2026-08-12.csv` | 🚫 **BARRADO** | Chave primária duplicada: `PED-00040` (linhas 2 e 4) e `PED-00041` (linhas 3 e 6). |
| `pedidos_2026-08-15.csv` | 🚫 **BARRADO** | Encoding inválido: salvo em ISO-8859-1 (byte `0xe7`), violando o UTF-8 estrito. |
| `pedidos_2026-08-20.csv` | 🚫 **BARRADO** | Arquivo vazio (0 bytes). |

---

## 🎯 Atendimento aos Critérios de Aceite (`CRITERIOS.md`)

### 1. O problema foi entendido
- **Contrato Estrito:** O portão valida estritamente o combinado em [`esquema.md`](dados/esquema.md) (colunas, tipos, formato de data `AAAA-MM-DD`, chave primária e valores permitidos).
- **Definição de "Arquivo Bom":** Arquivo legível em UTF-8 estrito, não vazio, com cabeçalho idêntico ao contrato, chave `pedido_id` sem repetição, datas e tipos numéricos válidos e status na lista fechada combinada.
- **Fora de Escopo Explícito:** O portão é um **filtro pré-ingestão**, não um limpador de dados (*data scrubber*). Ele **não altera** nem tenta corrigir o arquivo de origem, pois inferir dados financeiros ausentes ou corrompidos geraria passivo contábil.

### 2. A solução funciona e dá para verificar
- Executável com **1 comando** a partir do terminal.
- Sai com **código de erro `1`** quando o arquivo é barrado e **código `0`** quando o arquivo é aprovado (compatível com `set -e` em CI/bash).
- Relatório formatado em linguagem clara para o plantonista:
  ```text
  ========================================================================
   🛡️  PORTÃO DE QUALIDADE DE DADOS — RELATÓRIO DE INSPEÇÃO
  ========================================================================
   Arquivo analisado : dados/pedidos_2026-08-08.csv
   Total de violações: ❌ 4 regra(s) quebrada(s)
   Status final      : 🚫 BARRADO (Bloqueado antes da ingestão)
  ========================================================================
   Detalhamento das não-conformidades encontradas:
     01. [Linha 3 | Coluna 'valor_total'] Tipo ou Formato Numérico Inválido: Esperado número decimal com ponto (ex: 150.00), sem moeda nem vírgula. Encontrado: 'N/A'.
     02. [Linha 4 | Coluna 'valor_total'] Tipo ou Formato Numérico Inválido: Esperado número decimal com ponto (ex: 150.00), sem moeda nem vírgula. Encontrado: '1.234,50'.
     03. [Linha 5 | Coluna 'itens'] Tipo Não Inteiro: Esperado número inteiro positivo (ex: 3), encontrado 'três'.
     04. [Linha 6 | Coluna 'valor_total'] Tipo ou Formato Numérico Inválido: Esperado número decimal com ponto (ex: 150.00), sem moeda nem vírgula. Encontrado: 'R$ 60,00'.
  ========================================================================
   AÇÃO REQUERIDA (Plantão / On-Call):
   - O arquivo NÃO foi carregado nas tabelas analíticas.
   - Notificar o parceiro comercial com a lista de violações acima.
   - Solicitar reenvio do arquivo corrigido.
  ========================================================================
  ```

### 3. As decisões estão justificadas

#### A. Por que cada regra é bloqueante?
- **Arquivo vazio (0 bytes):** Bloqueante. Carga de arquivo vazio sobrescreveria partição ou geraria relatório zerado.
- **Encoding inválido:** Bloqueante. Carregar dados em ISO-8859-1 num banco configurado para UTF-8 gera corrupção de caracteres (*mojibake*) ou erros de integridade na indexação.
- **Cabeçalho ausente/incompleto:** Bloqueante. Se faltar `status`, as colunas subsequentes desalinham e corrompem a tipagem e o significado dos campos no banco relacional.
- **Chave primária duplicada:** Bloqueante. `pedido_id` duplicado no mesmo arquivo distorce agregações financeiras (`SUM(valor_total)`, contagem de pedidos) na diretoria.
- **Tipos numéricos e datas incorretas:** Bloqueante. O pipeline de carga falharia ou converteria para nulo/zero, distorcendo o faturamento.
- **Campos opcionais (`cupom`, `observacao`):** Não bloqueantes quando vazios, pois o contrato os define expressamente como opcionais.

#### B. Alternativas descartadas
- **Pandas (`pd.read_csv`):** Descartado. O Pandas infere tipos de forma preguiçosa, converte inteiros com nulos para `float64`, consome muita memória em arquivos grandes e mascara anomalias silenciosamente (como coerção de strings numéricas).
- **Great Expectations:** Descartado. Ferramenta poderosa, porém traz sobrecarga excessiva de configuração (dezenas de dependências, suites JSON/YAML, overhead de inicialização de vários segundos). Para um portão leve de CI/cron pré-carga, o custo operacional é desproporcional.
- **Pydantic:** Descartado para manter **dependência zero**. O portão roda com Python puro em qualquer ambiente (containers minúsculos, instâncias bastion, AWS Lambda, cron jobs em servidores sem internet).

#### C. Trade-offs assumidos
- **Rejeição Atômica vs Limpeza de Linhas Ruins (*Drop Bad Rows*):**
  *Decisão:* Rejeitar o arquivo inteiro.
  *Trade-off:* Se descartássemos as linhas ruins e carregássemos as boas, o relatório das 9h mostraria um faturamento parcial e incorreto sem ninguém saber. Em dados financeiros, ausência de dados mascarada é pior do que alertar que a remessa falhou.
- **Fail-Fast no Cabeçalho e Encoding:**
  *Decisão:* Se o arquivo não decodificar em UTF-8 ou o cabeçalho estiver quebrado, o portão barra imediatamente sem tentar ler o corpo.
  *Trade-off:* Economiza CPU e evita poluir o log do plantonista com centenas de falsos positivos gerados por linhas desalinhadas.

### 4. Aguenta a realidade
- **Erros Reais Tratados:** Arquivos vazios, encodings trocados (com indicação do byte exato do erro), quebras de formato brasileiro (`1.234,50`, `R$`), valores nulos não combinados (`N/A`) e repetição de IDs.
- **Sem Stack Traces Crus:** Todas as exceções de sistema de arquivos, decoding e parsing de CSV são tratadas e convertidas em mensagens acionáveis.
- **Como Adicionar Uma Regra Nova:**
  O validador foi desenhado com métodos e verificações isoladas na classe `ValidadorPedidos` em `portao.py`.
  - Para adicionar validação em nova coluna: adicione a checagem no loop de validação por registro chamando `resultado.adicionar_violacao(regra="...", mensagem="...", linha=num_linha, coluna="...")`.
  - Para alterar valores permitidos: modifique as constantes no topo do arquivo (ex.: `STATUS_PERMITIDOS`).

### 5. Higiene
- Nenhuma chave, credencial, token ou dado sensível no código ou histórico.
- Código limpo, tipado e autodocumentado.
- Suíte completa de testes automatizados com cobertura de 100% dos cenários em `test_portao.py`.
