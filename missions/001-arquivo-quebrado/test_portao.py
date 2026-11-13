"""
Suíte de testes para o Portão de Entrada de Pedidos (Mission 001).
Utiliza a biblioteca padrão unittest para garantir portabilidade total.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# Adiciona o diretório da missão ao path para importar portao
sys.path.insert(0, str(Path(__file__).parent))

try:
    from portao import ValidadorPedidos, ResultadoValidacao
except ImportError:
    ValidadorPedidos = None
    ResultadoValidacao = None


class TestValidadorPedidosUnit(unittest.TestCase):
    def setUp(self):
        if ValidadorPedidos is None:
            self.fail("Módulo portao.py ainda não implementado (Fase RED do TDD)")
        self.validador = ValidadorPedidos()

    def test_arquivo_inexistente(self):
        resultado = self.validador.validar_arquivo("caminho_inexistente_12345.csv")
        self.assertFalse(resultado.valido)
        self.assertTrue(any("não encontrado" in erro.lower() for erro in resultado.erros))

    def test_arquivo_vazio(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as f:
            caminho = f.name
        try:
            resultado = self.validador.validar_arquivo(caminho)
            self.assertFalse(resultado.valido)
            self.assertTrue(any("vazio" in erro.lower() for erro in resultado.erros))
        finally:
            os.remove(caminho)

    def test_encoding_invalido_latin1(self):
        with tempfile.NamedTemporaryFile("wb", delete=False) as f:
            caminho = f.name
            # Escreve byte 0xe7 ('ç' em ISO-8859-1) que é inválido em UTF-8 estrito
            f.write("pedido_id,data_pedido,cliente_id,valor_total,status,cupom,itens,observacao\n".encode("utf-8"))
            f.write(b"PED-00001,2026-08-01,CLI-1,10.00,pago,,1,Observa\xe7\xe3o\n")
        try:
            resultado = self.validador.validar_arquivo(caminho)
            self.assertFalse(resultado.valido)
            self.assertTrue(any("encoding" in erro.lower() or "utf-8" in erro.lower() for erro in resultado.erros))
        finally:
            os.remove(caminho)

    def test_cabecalho_coluna_faltando(self):
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as f:
            caminho = f.name
            # Falta coluna 'status'
            f.write("pedido_id,data_pedido,cliente_id,valor_total,cupom,itens,observacao\n")
            f.write("PED-00001,2026-08-01,CLI-1,10.00,,1,ok\n")
        try:
            resultado = self.validador.validar_arquivo(caminho)
            self.assertFalse(resultado.valido)
            self.assertTrue(any("cabeçalho" in erro.lower() or "status" in erro.lower() for erro in resultado.erros))
        finally:
            os.remove(caminho)

    def test_valor_total_invalido(self):
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as f:
            caminho = f.name
            f.write("pedido_id,data_pedido,cliente_id,valor_total,status,cupom,itens,observacao\n")
            f.write("PED-00001,2026-08-01,CLI-1,N/A,pago,,1,ok\n")
            f.write("PED-00002,2026-08-01,CLI-2,\"1.234,50\",pago,,1,ok\n")
            f.write("PED-00003,2026-08-01,CLI-3,\"R$ 50.00\",pago,,1,ok\n")
        try:
            resultado = self.validador.validar_arquivo(caminho)
            self.assertFalse(resultado.valido)
            self.assertTrue(any("valor_total" in erro for erro in resultado.erros))
            # Deve conter pelo menos 3 erros de valor_total
            erros_valor = [e for e in resultado.erros if "valor_total" in e]
            self.assertEqual(len(erros_valor), 3)
        finally:
            os.remove(caminho)

    def test_itens_invalido(self):
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as f:
            caminho = f.name
            f.write("pedido_id,data_pedido,cliente_id,valor_total,status,cupom,itens,observacao\n")
            f.write("PED-00001,2026-08-01,CLI-1,10.00,pago,,três,ok\n")
            f.write("PED-00002,2026-08-01,CLI-2,10.00,pago,,0,zero itens não é positivo\n")
            f.write("PED-00003,2026-08-01,CLI-3,10.00,pago,,-5,negativo\n")
        try:
            resultado = self.validador.validar_arquivo(caminho)
            self.assertFalse(resultado.valido)
            erros_itens = [e for e in resultado.erros if "itens" in e]
            self.assertEqual(len(erros_itens), 3)
        finally:
            os.remove(caminho)

    def test_status_invalido(self):
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as f:
            caminho = f.name
            f.write("pedido_id,data_pedido,cliente_id,valor_total,status,cupom,itens,observacao\n")
            f.write("PED-00001,2026-08-01,CLI-1,10.00,pendente,,1,status inválido\n")
        try:
            resultado = self.validador.validar_arquivo(caminho)
            self.assertFalse(resultado.valido)
            self.assertTrue(any("status" in erro for erro in resultado.erros))
        finally:
            os.remove(caminho)

    def test_data_invalida(self):
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as f:
            caminho = f.name
            f.write("pedido_id,data_pedido,cliente_id,valor_total,status,cupom,itens,observacao\n")
            f.write("PED-00001,01/08/2026,CLI-1,10.00,pago,,1,formato br\n")
            f.write("PED-00002,2026-02-31,CLI-2,10.00,pago,,1,dia inexistente\n")
        try:
            resultado = self.validador.validar_arquivo(caminho)
            self.assertFalse(resultado.valido)
            erros_data = [e for e in resultado.erros if "data_pedido" in e]
            self.assertEqual(len(erros_data), 2)
        finally:
            os.remove(caminho)

    def test_pedido_id_duplicado(self):
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as f:
            caminho = f.name
            f.write("pedido_id,data_pedido,cliente_id,valor_total,status,cupom,itens,observacao\n")
            f.write("PED-00001,2026-08-01,CLI-1,10.00,pago,,1,primeiro\n")
            f.write("PED-00001,2026-08-01,CLI-2,20.00,criado,,2,duplicado\n")
        try:
            resultado = self.validador.validar_arquivo(caminho)
            self.assertFalse(resultado.valido)
            self.assertTrue(any("duplicad" in erro.lower() and "PED-00001" in erro for erro in resultado.erros))
        finally:
            os.remove(caminho)

    def test_arquivo_valido(self):
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8") as f:
            caminho = f.name
            f.write("pedido_id,data_pedido,cliente_id,valor_total,status,cupom,itens,observacao\n")
            f.write("PED-00001,2026-08-01,CLI-1,150.00,pago,,2,Sem cupom\n")
            f.write("PED-00002,2026-08-01,CLI-2,89.90,enviado,PROMO10,1,Com cupom e observação\n")
        try:
            resultado = self.validador.validar_arquivo(caminho)
            self.assertTrue(resultado.valido)
            self.assertEqual(len(resultado.erros), 0)
            self.assertEqual(resultado.total_linhas, 2)
        finally:
            os.remove(caminho)


class TestIntegracaoDadosReais(unittest.TestCase):
    """Testa os 7 arquivos de exemplo que acompanham a missão."""

    def setUp(self):
        self.dados_dir = Path(__file__).parent / "dados"
        self.script_portao = Path(__file__).parent / "portao.py"

    def rodar_cli(self, arquivo_nome: str) -> subprocess.CompletedProcess:
        caminho_arquivo = str(self.dados_dir / arquivo_nome)
        cmd = [sys.executable, str(self.script_portao), caminho_arquivo]
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")

    def test_pedidos_2026_08_01_deve_passar(self):
        proc = self.rodar_cli("pedidos_2026-08-01.csv")
        self.assertEqual(proc.returncode, 0, f"Deveria passar com código 0. Saída:\n{proc.stdout}\n{proc.stderr}")
        self.assertIn("APROVADO", proc.stdout)

    def test_pedidos_2026_08_02_deve_passar(self):
        proc = self.rodar_cli("pedidos_2026-08-02.csv")
        self.assertEqual(proc.returncode, 0, f"Deveria passar com código 0. Saída:\n{proc.stdout}\n{proc.stderr}")
        self.assertIn("APROVADO", proc.stdout)

    def test_pedidos_2026_08_05_coluna_faltando_deve_barrar(self):
        proc = self.rodar_cli("pedidos_2026-08-05.csv")
        self.assertNotEqual(proc.returncode, 0, "Deveria barrar com código != 0")
        self.assertIn("BARRADO", proc.stdout)
        self.assertTrue("status" in proc.stdout.lower() or "cabeçalho" in proc.stdout.lower())

    def test_pedidos_2026_08_08_tipos_invalidos_deve_barrar(self):
        proc = self.rodar_cli("pedidos_2026-08-08.csv")
        self.assertNotEqual(proc.returncode, 0, "Deveria barrar com código != 0")
        self.assertIn("BARRADO", proc.stdout)
        self.assertIn("valor_total", proc.stdout)
        self.assertIn("itens", proc.stdout)

    def test_pedidos_2026_08_12_chaves_duplicadas_deve_barrar(self):
        proc = self.rodar_cli("pedidos_2026-08-12.csv")
        self.assertNotEqual(proc.returncode, 0, "Deveria barrar com código != 0")
        self.assertIn("BARRADO", proc.stdout)
        self.assertTrue("duplicad" in proc.stdout.lower())

    def test_pedidos_2026_08_15_encoding_invalido_deve_barrar(self):
        proc = self.rodar_cli("pedidos_2026-08-15.csv")
        self.assertNotEqual(proc.returncode, 0, "Deveria barrar com código != 0")
        self.assertIn("BARRADO", proc.stdout)
        self.assertTrue("encoding" in proc.stdout.lower() or "utf-8" in proc.stdout.lower())

    def test_pedidos_2026_08_20_arquivo_vazio_deve_barrar(self):
        proc = self.rodar_cli("pedidos_2026-08-20.csv")
        self.assertNotEqual(proc.returncode, 0, "Deveria barrar com código != 0")
        self.assertIn("BARRADO", proc.stdout)
        self.assertTrue("vazio" in proc.stdout.lower())


if __name__ == "__main__":
    unittest.main()
