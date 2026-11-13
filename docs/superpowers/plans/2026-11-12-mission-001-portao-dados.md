# Plano de Implementação — Mission 001: O Arquivo que Chega Quebrado

## 🎯 Objetivo
Construir um **Portão de Entrada de Dados (Data Quality Gate)** em Python (biblioteca padrão, zero dependências externas) que avalia arquivos CSV de extratos de pedidos enviados por um parceiro e decide de forma determinística se o arquivo pode ser ingerido pelo pipeline de carga.

## 📐 Estrutura de Arquivos
- `missions/001-arquivo-quebrado/portao.py`: Script executável e módulo central contendo as classes e funções de validação.
- `missions/001-arquivo-quebrado/test_portao.py`: Suíte de testes automatizados unitários e de integração (`unittest`).
- `missions/001-arquivo-quebrado/README.md`: Documentação completa atendendo a todas as 5 dimensões do `CRITERIOS.md`.
- `README.md` (na raiz): Guia rápido de navegação para quem clona o repositório.

## 📋 Detalhamento dos Casos de Validação
1. **Arquivo Vazio:**
   - Detectar arquivos de 0 bytes antes da leitura do CSV.
   - Erro bloqueante: `Arquivo vazio (0 bytes)`.
2. **Encoding UTF-8 Estrito:**
   - Leitura direta em bytes com decodificação `utf-8` estrita (`errors='strict'`).
   - Bloquear se houver caracteres incompatíveis (ex.: Latin-1/ISO-8859-1 com byte `0xe7`).
3. **Estrutura do Cabeçalho:**
   - Colunas esperadas exatamente: `['pedido_id', 'data_pedido', 'cliente_id', 'valor_total', 'status', 'cupom', 'itens', 'observacao']`.
   - Se faltar qualquer coluna ou houver colunas não acordadas: Erro bloqueante.
4. **Validações por Registro:**
   - `pedido_id`: Obrigatório, formato texto, chave única no arquivo (rastreamento de duplicidades com números de linha).
   - `data_pedido`: Obrigatório, formato `AAAA-MM-DD`, data de calendário válida.
   - `cliente_id`: Obrigatório, texto não vazio.
   - `valor_total`: Obrigatório, número decimal (`^\d+(\.\d+)?$`), sem moeda (`R$`), sem vírgulas ou separador de milhar.
   - `status`: Obrigatório, restrito ao conjunto `{'criado', 'pago', 'enviado', 'entregue', 'cancelado'}`.
   - `cupom`: Opcional.
   - `itens`: Obrigatório, número inteiro estritamente positivo (`int > 0`).
   - `observacao`: Opcional, texto livre em UTF-8.
5. **Formatação de Saída:**
   - Relatório claro e amigável para o plantonista às 6h da manhã.
   - Código de saída `0` para arquivo aprovado; código de saída `1` para arquivo barrado.

## 🛠️ Tarefas (TDD)
- [ ] **Tarefa 1: Suíte de Testes (RED)**
  - Criar `missions/001-arquivo-quebrado/test_portao.py` com testes para:
    - Validação de arquivo inexistente.
    - Validação de arquivo vazio.
    - Validação de encoding não-UTF8.
    - Validação de cabeçalho incompleto / incorreto.
    - Validação de tipos (`valor_total` inválido, `itens` inválido).
    - Validação de duplicidade de `pedido_id`.
    - Validação de arquivo 100% válido.
    - Teste de integração rodando a CLI contra os arquivos em `dados/`.
- [ ] **Tarefa 2: Implementação do Portão (GREEN)**
  - Criar `missions/001-arquivo-quebrado/portao.py`.
  - Implementar classes `ResultadoValidacao`, `ViolacaoRegra`, `ValidadorPedidos` e CLI com `argparse`.
- [ ] **Tarefa 3: Validação contra os dados reais**
  - Executar contra os 7 arquivos de `missions/001-arquivo-quebrado/dados/`.
  - Confirmar que apenas `pedidos_2026-08-01.csv` e `pedidos_2026-08-02.csv` passam, e os outros 5 são barrados pelos motivos corretos.
- [ ] **Tarefa 4: Documentação Técnica no README**
  - Redigir documentação cobrindo todas as dimensões de `CRITERIOS.md`.
