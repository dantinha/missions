#!/usr/bin/env python3
"""
Portão de Qualidade de Dados (Data Quality Gate) — Mission 001 (The Plumbers)
Valida extrato diário de pedidos enviado por parceiro contra o contrato em esquema.md.

Uso:
    python portao.py <caminho_do_arquivo.csv>
    python portao.py --dir <diretorio_com_arquivos>
"""

import argparse
import csv
import io
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Set, Dict


COLUNAS_ESPERADAS: List[str] = [
    "pedido_id",
    "data_pedido",
    "cliente_id",
    "valor_total",
    "status",
    "cupom",
    "itens",
    "observacao",
]

COLUNAS_OBRIGATORIAS: Set[str] = {
    "pedido_id",
    "data_pedido",
    "cliente_id",
    "valor_total",
    "status",
    "itens",
}

STATUS_PERMITIDOS: Set[str] = {
    "criado",
    "pago",
    "enviado",
    "entregue",
    "cancelado",
}

REGEX_VALOR_TOTAL = re.compile(r"^\d+(\.\d+)?$")


@dataclass
class ViolacaoRegra:
    linha: Optional[int]
    coluna: Optional[str]
    regra: str
    mensagem: str

    def formatar(self) -> str:
        pos = []
        if self.linha is not None:
            pos.append(f"Linha {self.linha}")
        if self.coluna is not None:
            pos.append(f"Coluna '{self.coluna}'")
        prefixo = f"[{' | '.join(pos)}] " if pos else ""
        return f"{prefixo}{self.regra}: {self.mensagem}"


@dataclass
class ResultadoValidacao:
    caminho: str
    valido: bool
    total_linhas: int = 0
    erros: List[str] = field(default_factory=list)
    violacoes: List[ViolacaoRegra] = field(default_factory=list)

    def adicionar_violacao(
        self,
        regra: str,
        mensagem: str,
        linha: Optional[int] = None,
        coluna: Optional[str] = None,
    ) -> None:
        v = ViolacaoRegra(linha=linha, coluna=coluna, regra=regra, mensagem=mensagem)
        self.violacoes.append(v)
        self.erros.append(v.formatar())
        self.valido = False


class ValidadorPedidos:
    """Validador estrito contra o contrato estabelecido com o parceiro."""

    def __init__(self):
        self.colunas_esperadas = COLUNAS_ESPERADAS
        self.colunas_obrigatorias = COLUNAS_OBRIGATORIAS
        self.status_permitidos = STATUS_PERMITIDOS

    def validar_arquivo(self, caminho_arquivo: str) -> ResultadoValidacao:
        path = Path(caminho_arquivo)
        resultado = ResultadoValidacao(caminho=str(path), valido=True)

        # 1. Existência física
        if not path.exists():
            resultado.adicionar_violacao(
                regra="Arquivo Inexistente",
                mensagem=f"Arquivo não encontrado no caminho '{caminho_arquivo}'.",
            )
            return resultado

        if not path.is_file():
            resultado.adicionar_violacao(
                regra="Caminho Inválido",
                mensagem=f"O caminho '{caminho_arquivo}' não aponta para um arquivo regular.",
            )
            return resultado

        # 2. Arquivo vazio
        try:
            tamanho = path.stat().st_size
        except OSError as e:
            resultado.adicionar_violacao(
                regra="Erro de Sistema de Arquivos",
                mensagem=f"Não foi possível obter atributos do arquivo: {e}",
            )
            return resultado

        if tamanho == 0:
            resultado.adicionar_violacao(
                regra="Arquivo Vazio",
                mensagem="O arquivo possui 0 bytes. Não é permitido ingerir arquivos vazios.",
            )
            return resultado

        # 3. Leitura e Validação de Encoding (UTF-8 estrito)
        try:
            raw_bytes = path.read_bytes()
        except OSError as e:
            resultado.adicionar_violacao(
                regra="Erro de Leitura",
                mensagem=f"Falha ao ler os bytes do arquivo: {e}",
            )
            return resultado

        try:
            conteudo_texto = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as e:
            byte_hex = hex(raw_bytes[e.start]) if e.start < len(raw_bytes) else "N/A"
            resultado.adicionar_violacao(
                regra="Encoding Inválido",
                mensagem=(
                    f"O arquivo não está em UTF-8 válido. Falha no byte {e.start} ({byte_hex}): {e.reason}. "
                    "Verifique se o parceiro exportou em ISO-8859-1/Latin-1 ou Windows-1252."
                ),
            )
            return resultado

        # 4. Parsing de CSV e Cabeçalho
        f_stream = io.StringIO(conteudo_texto, newline="")
        reader = csv.reader(f_stream, delimiter=",")

        try:
            cabecalho = next(reader, None)
        except csv.Error as e:
            resultado.adicionar_violacao(
                regra="Erro de Sintaxe CSV",
                mensagem=f"Não foi possível interpretar o CSV: {e}",
            )
            return resultado

        if cabecalho is None:
            resultado.adicionar_violacao(
                regra="Arquivo Sem Conteúdo",
                mensagem="Arquivo não contém linhas de cabeçalho.",
            )
            return resultado

        # Verificação do cabeçalho
        if cabecalho != self.colunas_esperadas:
            faltantes = [c for c in self.colunas_esperadas if c not in cabecalho]
            extras = [c for c in cabecalho if c not in self.colunas_esperadas]
            detalhes = []
            if faltantes:
                detalhes.append(f"colunas faltantes: {faltantes}")
            if extras:
                detalhes.append(f"colunas não combinadas/extras: {extras}")
            if not faltantes and not extras:
                detalhes.append("ordem das colunas difere da esperada no contrato")

            resultado.adicionar_violacao(
                regra="Cabeçalho Fora do Contrato",
                mensagem=(
                    f"Esperado: {self.colunas_esperadas}. "
                    f"Recebido: {cabecalho}. Detalhes: {'; '.join(detalhes)}."
                ),
                linha=1,
            )
            # Se o cabeçalho estiver quebrado, continuar validando linhas pode gerar falso positivos
            return resultado

        # 5. Validação Linha por Linha
        chaves_vistas: Dict[str, int] = {}
        idx_colunas = {nome: idx for idx, nome in enumerate(cabecalho)}
        num_linhas = 0

        for num_linha, linha in enumerate(reader, start=2):
            num_linhas += 1

            # Checa quantidade de campos
            if len(linha) != len(cabecalho):
                resultado.adicionar_violacao(
                    regra="Quantidade de Colunas Inconsistente",
                    mensagem=f"Esperadas {len(cabecalho)} colunas, encontradas {len(linha)}.",
                    linha=num_linha,
                )
                continue

            registro = {nome: linha[idx_colunas[nome]].strip() for nome in cabecalho}

            # 5.1. Chave primária: pedido_id
            pedido_id = registro["pedido_id"]
            if not pedido_id:
                resultado.adicionar_violacao(
                    regra="Chave Vazia",
                    mensagem="A coluna 'pedido_id' é obrigatória e não pode estar vazia.",
                    linha=num_linha,
                    coluna="pedido_id",
                )
            elif pedido_id in chaves_vistas:
                linha_anterior = chaves_vistas[pedido_id]
                resultado.adicionar_violacao(
                    regra="Chave Duplicada",
                    mensagem=(
                        f"O 'pedido_id' '{pedido_id}' já apareceu anteriormente na linha {linha_anterior}. "
                        "A chave primária deve ser estritamente única no arquivo."
                    ),
                    linha=num_linha,
                    coluna="pedido_id",
                )
            else:
                chaves_vistas[pedido_id] = num_linha

            # 5.2. data_pedido
            data_str = registro["data_pedido"]
            if not data_str:
                resultado.adicionar_violacao(
                    regra="Campo Obrigatório Vazio",
                    mensagem="A coluna 'data_pedido' é obrigatória.",
                    linha=num_linha,
                    coluna="data_pedido",
                )
            else:
                try:
                    datetime.strptime(data_str, "%Y-%m-%d")
                except ValueError:
                    resultado.adicionar_violacao(
                        regra="Formato de Data Inválido",
                        mensagem=(
                            f"Esperado formato 'AAAA-MM-DD' (ex: 2026-08-01), encontrado '{data_str}'."
                        ),
                        linha=num_linha,
                        coluna="data_pedido",
                    )

            # 5.3. cliente_id
            cliente_id = registro["cliente_id"]
            if not cliente_id:
                resultado.adicionar_violacao(
                    regra="Campo Obrigatório Vazio",
                    mensagem="A coluna 'cliente_id' é obrigatória.",
                    linha=num_linha,
                    coluna="cliente_id",
                )

            # 5.4. valor_total
            valor_total_str = registro["valor_total"]
            if not valor_total_str:
                resultado.adicionar_violacao(
                    regra="Campo Obrigatório Vazio",
                    mensagem="A coluna 'valor_total' é obrigatória.",
                    linha=num_linha,
                    coluna="valor_total",
                )
            elif not REGEX_VALOR_TOTAL.match(valor_total_str):
                resultado.adicionar_violacao(
                    regra="Tipo ou Formato Numérico Inválido",
                    mensagem=(
                        f"Esperado número decimal com ponto (ex: 150.00), sem moeda nem vírgula. "
                        f"Encontrado: '{valor_total_str}'."
                    ),
                    linha=num_linha,
                    coluna="valor_total",
                )

            # 5.5. status
            status_str = registro["status"]
            if not status_str:
                resultado.adicionar_violacao(
                    regra="Campo Obrigatório Vazio",
                    mensagem="A coluna 'status' é obrigatória.",
                    linha=num_linha,
                    coluna="status",
                )
            elif status_str not in self.status_permitidos:
                permitidos = sorted(list(self.status_permitidos))
                resultado.adicionar_violacao(
                    regra="Status Inválido",
                    mensagem=(
                        f"Status '{status_str}' não permitido. Permitidos: {permitidos}."
                    ),
                    linha=num_linha,
                    coluna="status",
                )

            # 5.6. itens
            itens_str = registro["itens"]
            if not itens_str:
                resultado.adicionar_violacao(
                    regra="Campo Obrigatório Vazio",
                    mensagem="A coluna 'itens' é obrigatória.",
                    linha=num_linha,
                    coluna="itens",
                )
            else:
                try:
                    val_int = int(itens_str)
                    if val_int <= 0:
                        resultado.adicionar_violacao(
                            regra="Quantidade Menor ou Igual a Zero",
                            mensagem=(
                                f"A coluna 'itens' deve ser um inteiro positivo maior que zero. "
                                f"Encontrado: '{itens_str}'."
                            ),
                            linha=num_linha,
                            coluna="itens",
                        )
                except ValueError:
                    resultado.adicionar_violacao(
                        regra="Tipo Não Inteiro",
                        mensagem=(
                            f"Esperado número inteiro positivo (ex: 3), encontrado '{itens_str}'."
                        ),
                        linha=num_linha,
                        coluna="itens",
                    )

        resultado.total_linhas = num_linhas
        return resultado


def formatar_relatorio(resultado: ResultadoValidacao) -> str:
    linhas = []
    linhas.append("=" * 72)
    linhas.append(" 🛡️  PORTÃO DE QUALIDADE DE DADOS — RELATÓRIO DE INSPEÇÃO")
    linhas.append("=" * 72)
    linhas.append(f" Arquivo analisado : {resultado.caminho}")

    if resultado.valido:
        linhas.append(f" Registros lidos   : {resultado.total_linhas}")
        linhas.append(" Status final      : ✅ APROVADO (Pode entrar no pipeline)")
        linhas.append("=" * 72)
        linhas.append(" O arquivo está 100% aderente ao contrato estabelecido em esquema.md.")
        linhas.append(" O job de ingestão pode prosseguir com segurança.")
        linhas.append("=" * 72)
    else:
        total_violacoes = len(resultado.violacoes)
        linhas.append(f" Total de violações: ❌ {total_violacoes} regra(s) quebrada(s)")
        linhas.append(" Status final      : 🚫 BARRADO (Bloqueado antes da ingestão)")
        linhas.append("=" * 72)
        linhas.append(" Detalhamento das não-conformidades encontradas:")
        for idx, violacao in enumerate(resultado.violacoes, start=1):
            linhas.append(f"   {idx:02d}. {violacao.formatar()}")
        linhas.append("=" * 72)
        linhas.append(" AÇÃO REQUERIDA (Plantão / On-Call):")
        linhas.append(" - O arquivo NÃO foi carregado nas tabelas analíticas.")
        linhas.append(" - Notificar o parceiro comercial com a lista de violações acima.")
        linhas.append(" - Solicitar reenvio do arquivo corrigido.")
        linhas.append("=" * 72)

    return "\n".join(linhas)


def main():
    parser = argparse.ArgumentParser(
        description="Portão de validação de dados para extrato diário de pedidos.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Exemplos:\n  python portao.py dados/pedidos_2026-08-01.csv\n  python portao.py --dir dados/",
    )
    parser.add_argument(
        "arquivo",
        nargs="?",
        help="Caminho do arquivo CSV a ser inspecionado.",
    )
    parser.add_argument(
        "--dir",
        dest="diretorio",
        help="Caminho de um diretório contendo arquivos .csv para validação em lote.",
    )

    args = parser.parse_args()

    if not args.arquivo and not args.diretorio:
        parser.print_help()
        sys.exit(2)

    validador = ValidadorPedidos()

    if args.diretorio:
        dir_path = Path(args.diretorio)
        if not dir_path.is_dir():
            print(f"[ERRO OPERACIONAL] O caminho '{args.diretorio}' não é um diretório válido.", file=sys.stderr)
            sys.exit(2)

        arquivos = sorted(list(dir_path.glob("*.csv")))
        if not arquivos:
            print(f"[AVISO] Nenhum arquivo .csv encontrado em '{args.diretorio}'.")
            sys.exit(0)

        total = len(arquivos)
        aprovados = 0
        barrados = 0

        print(f"\nIniciando validação em lote de {total} arquivo(s) em '{args.diretorio}'...\n")

        for arq in arquivos:
            res = validador.validar_arquivo(str(arq))
            print(formatar_relatorio(res))
            print("\n")
            if res.valido:
                aprovados += 1
            else:
                barrados += 1

        print("=" * 72)
        print(f" RESUMO DO PROCESSAMENTO EM LOTE: {total} arquivo(s)")
        print(f"   - ✅ Aprovados : {aprovados}")
        print(f"   - 🚫 Barrados  : {barrados}")
        print("=" * 72)

        # Se pelo menos um arquivo no lote for barrado, retorna código 1
        sys.exit(0 if barrados == 0 else 1)

    # Modo arquivo único
    res = validador.validar_arquivo(args.arquivo)
    print(formatar_relatorio(res))
    sys.exit(0 if res.valido else 1)


if __name__ == "__main__":
    main()
