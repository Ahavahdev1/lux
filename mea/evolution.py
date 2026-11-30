# -*- coding: utf-8 -*-
# ==============================================================================
#  MEA — Evolutionary Adaptation Module (v5.9.0 - ATÔMICO & HARDENED)
#  Responsável pela compatibilidade de Runtime e Blindagem Zero-Trust de Execução.
#  Copyright (c) 2026 Bruno Loureiro Desidera. All rights reserved.
# ==============================================================================
import os
import logging
import textwrap

logger = logging.getLogger("mea.Evolution")

class EvolutionaryPatcher:
    """
    O Módulo de Adaptação e Sandbox. 
    Injeta vacinas sintáticas em repositórios legados e blinda a execução 
    de códigos gerados por IA em tempo de execução (Runtime Hardening).
    """

    @staticmethod
    def get_patch_payload() -> str:
        """Retorna o código de injeção corrigindo Collections, AST e Warnings (Seguro para Python 3.11+)."""
        return (
            "\n# --- MEA EVOLUTIONARY PATCH (COLLECTIONS + AST + WARNINGS) ---\n"
            "import warnings\n"
            "warnings.filterwarnings('ignore')\n"
            "import collections, collections.abc\n"
            "for attr in ['Mapping','MutableMapping','Sequence','MutableSequence','Callable','Container','Iterable','Set','MutableSet']:\n"
            "    if not hasattr(collections, attr): setattr(collections, attr, getattr(collections.abc, attr))\n"
            "\n"
            "import ast, builtins\n"
            "class ASTConstantFixer(ast.NodeTransformer):\n"
            "    def visit_Name(self, node):\n"
            "        if node.id in ['True', 'False', 'None']:\n"
            "            # [💉] SRE ULTRA-FIX: Copia manualmente todas as 4 coordenadas para evitar range negativo no Python 3.11+\n"
            "            new_node = ast.Constant(value=eval(node.id))\n"
            "            for attr in ('lineno', 'col_offset', 'end_lineno', 'end_col_offset'):\n"
            "                if hasattr(node, attr):\n"
            "                    setattr(new_node, attr, getattr(node, attr))\n"
            "            return new_node\n"
            "        return node\n"
            "\n"
            "orig_compile = builtins.compile\n"
            "def patched_compile(source, filename, mode, flags=0, dont_inherit=False, optimize=-1, *args, **kwargs):\n"
            "    # [💉] SRE BYPASS: Aplica o fixer APENAS em strings dinâmicas geradas pelo SymPy (ex: '<string>'), \n"
            "    # impedindo interferência destrutiva na reescrita de asserções interna do Pytest.\n"
            "    if isinstance(source, ast.AST) and str(filename).startswith('<'):\n"
            "        ASTConstantFixer().visit(source)\n"
            "        ast.fix_missing_locations(source)\n"
            "    return orig_compile(source, filename, mode, flags, dont_inherit, optimize, *args, **kwargs)\n"
            "builtins.compile = patched_compile\n"
            "\n"
            "orig_import = builtins.__import__\n"
            "def patched_import(name, globals=None, locals=None, fromlist=(), level=0):\n"
            "    module = orig_import(name, globals, locals, fromlist, level)\n"
            "    if 'runtests' in name:\n"
            "        try:\n"
            "            import sys\n"
            "            rt_mod = sys.modules.get('sympy.utilities.runtests')\n"
            "            if rt_mod and hasattr(rt_mod, 'PyTestReporter'):\n"
            "                PR = getattr(rt_mod, 'PyTestReporter')\n"
            "                if not hasattr(PR, '_mea_patched'):\n"
            "                    PR._mea_patched = True\n"
            "                    orig_ex = PR.test_exception\n"
            "                    def dm(): pass\n"
            "                    def patched_ex(self, exc_info):\n"
            "                        if not hasattr(self, '_active_file'): self._active_file = 'unknown'\n"
            "                        if not hasattr(self, '_active_f'): self._active_f = dm\n"
            "                        return orig_ex(self, exc_info)\n"
            "                    PR.test_exception = patched_ex\n"
            "        except Exception: pass\n"
            "    return module\n"
            "builtins.__import__ = patched_import\n"
            "# --- END OF MEA PATCH ---\n"
        )

    @staticmethod
    def get_runtime_sandbox_payload() -> str:
        """
        [HARDENING ENTERPRISE STATE-OF-THE-ART] Payload de restricao estrita (Zero-Trust + Network Jail).
        Purga builtins perigosos, bloqueia modulos de rede/sistema e neutraliza sockets diretos.
        """
        return textwrap.dedent("""
        # --- MEA RUNTIME HARDENING SANDBOX (ZERO-TRUST & NETWORK JAIL) ---
        import sys, builtins
        _unsafe_builtins = {'eval', 'exec', 'compile', 'open'}
        for _b in _unsafe_builtins:
            if hasattr(builtins, _b):
                try: delattr(builtins, _b)
                except Exception: pass

        _orig_import_safe = __import__
        def _restricted_import(name, globals=None, locals=None, fromlist=(), level=0):
            # [HARDENING] Bloqueio total de infraestrutura, arquivos, sistema e redes
            _blacklisted_modules = {
                'os', 'sys', 'subprocess', 'shutil', 'socket', 'ctypes', 
                'http', 'urllib', 'requests', 'ftplib', 'smtplib', 'telnetlib', 'gc'
            }
            if name in _blacklisted_modules or any(name.startswith(b + '.') for b in _blacklisted_modules):
                raise ImportError(f'[MEA SANDBOX] Acesso negado em runtime ao modulo restrito: {name}')
            return _orig_import_safe(name, globals, locals, fromlist, level)
        
        builtins.__import__ = _restricted_import

        # [NETWORK JAIL] Neutraliza a criacao de sockets de baixo nivel caso o modulo venha de outra forma
        try:
            import socket
            socket.socket = None # Mata a capacidade de abrir conexoes TCP/UDP
        except Exception:
            pass
        # --- END OF MEA RUNTIME SANDBOX ---
        """)

    @staticmethod
    def get_test_harness_payload(codigo_teste: str) -> str:
        """Injeta um executor de testes atomico blindado com a Sandbox de Runtime."""
        sandbox_code = EvolutionaryPatcher.get_runtime_sandbox_payload()
        return (
            "\n# --- MEA TEST HARNESS ATOMICO BLINDADO ---\n"
            f"{sandbox_code}\n"
            "def __run_mea_test():\n"
            f"{textwrap.indent(codigo_teste, '    ')}\n"
            "if __name__ == '__main__':\n"
            "    try:\n"
            "        __run_mea_test()\n"
            "        print('SUCCESS_MEA_TEST')\n"
            "    except Exception as e:\n"
            "        print(f'FAIL_MEA_TEST: {e}')\n"
            "# --- END MEA HARNESS ---\n"
        )

    @classmethod
    def apply_to_package(cls, repo_path: str, package_name: str) -> bool:
        """Aplica o patch no __init__.py do projeto alvo de forma atômica e segura."""
        init_file = os.path.join(repo_path, package_name, "__init__.py")
        if not os.path.exists(init_file):
            return False

        with open(init_file, "r", encoding="utf-8") as f:
            content = f.read()

        # Força re-aplicação caso a versão anterior do patch estivesse desatualizada
        if "# --- END OF MEA PATCH ---" in content and "str(filename).startswith('<')" not in content:
            logger.info("EVOLUTION | Removendo patch desatualizado para aplicação da nova vacina com bypass do Pytest...")
            parts = content.split("\n# --- MEA EVOLUTIONARY PATCH (COLLECTIONS + AST + WARNINGS) ---")
            content = parts[0]

        if "# --- END OF MEA PATCH ---" in content:
            return True

        logger.info(f"EVOLUTION | Vacinando o repositório '{package_name}' para compatibilidade 3.11+...")
        
        lines = content.splitlines()
        insert_idx = 0
        for i, line in enumerate(lines):
            if "from __future__" in line:
                insert_idx = i + 1
        
        lines.insert(insert_idx, cls.get_patch_payload())
        
        # GRAVAÇÃO ATÔMICA PROTEGIDA (Evita corrupção de arquivos em caso de interrupção de processo)
        temp_file = init_file + ".tmp"
        try:
            with open(temp_file, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            
            # Substituição atômica no nível do Sistema Operacional (Thread-Safe & Process-Safe)
            os.replace(temp_file, init_file)
            logger.info(f"EVOLUTION | Vacina aplicada com sucesso de forma atômica em '{init_file}'.")
            return True
        except Exception as e:
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except Exception:
                    pass
            logger.error(f"EVOLUTION | Erro grave ao aplicar patch atômico: {e}")
            raise e