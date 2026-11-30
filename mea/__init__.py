# -*- coding: utf-8 -*-
# ==============================================================================
#  MEA v14.5.1 — SOVEREIGN CORE ENGINE (PEP 562 FEDERATED LAZY LOADER)
#  Multi-Path Discovery + Submodule Direct Loading + Zero Cold-Start
#  Copyright (c) 2026 Bruno Loureiro Desidera. All rights reserved.
# ==============================================================================
import importlib
import logging
import os
import sys
from pathlib import Path

__version__ = "14.5.1"
logger = logging.getLogger("MEA.Core")

# ==============================================================================
# 1. AUTO-FEDERAÇÃO DE DIRETÓRIOS (Une MEA_Web_Qrag com Mea_bot_git_Qauntum100%)
# ==============================================================================
_CANDIDATOS_FEDERADOS = [
    r"C:\Mea_bot_git_Qauntum100%\mea",
    str(Path(__file__).resolve().parent),
]

for _dir in _CANDIDATOS_FEDERADOS:
    if os.path.isdir(_dir) and _dir not in __path__:
        __path__.append(_dir)
    # Garante no sys.path para resolução de imports internos absolutos
    if os.path.isdir(_dir) and _dir not in sys.path:
        sys.path.insert(0, _dir)

# ==============================================================================
# 2. REGISTRO DE SÍMBOLOS PÚBLICOS E SUBMÓDULOS LAZY
# ==============================================================================
_LAZY_REGISTRY = {
    # Orquestração, Agentes e Fábrica de Ferramentas
    "AGIEngine": ".agi",
    "ArchitectAgent": ".agents",
    "CoderAgent": ".agents",
    "AgenteTradutorMEA": ".agente_tradutor",
    "QAAgent": ".agents",
    "TestArchitectAgent": ".agents",
    "SwarmOrchestrator": ".colmeia",
    "CognitionEngine": ".cognition",
    "LogicProver": ".logic",
    "EvolutionaryPatcher": ".evolution",
    "DirectScriptTools": ".script_tools",

    # Inteligência de Código, Auditoria e Sandbox (MEA_Web_Qrag)
    "code_intel": ".code_intel",
    "analisar_projeto": ".code_intel",
    "auditar_codigo_resposta": ".code_intel",
    "listar_arquivos_filtrados": ".code_intel",
    "QASandbox": ".qa_sandbox",
    "L7Guardian": ".l7_guardian",

    # Auto-Reparo v4, Destilador AST e Memória Episódica (Zero-LLM + Híbrido)
    "EpisodicQRAG": ".episodic_qrag",
    "DestiladorAST": ".distiller",
    "OllamaTeacher": ".distiller",
    "DreamTrainer": ".dream_trainer",
    "extrair_features_universais": ".dream_trainer",
    "BIN_SWAPS": ".repair_rules_v4",
    "DISPATCH_V4": ".repair_rules_v4",
    "gerar_mutacoes_estruturais_v4": ".repair_rules_v4",

    # Física Quântica e Otimização
    "QuantumBrain": ".quantum_brain",
    "VectorizedCliffordEngine": ".quantum_brain",
    "MEAAnnealerSolver": ".mea_annealer_engine",
    "otimizar_rota_2opt": ".mea_annealer_engine",
    "QuantumFractalMemory": ".qrag",
    "QuantumFractalMemory1M": ".qrag_1m",
    "FractalQuantumCompressor": ".fractal",
    "SchurQuantumCore": ".schur_core",
    "MEASynthesizer": ".mea_synthesizer",
    "MEACodeArchitect": ".ast_coder",
    "MEABugSurgeon": ".ast_coder",
    "get_mea_coder": ".ast_coder",
    "get_mea_reparador": ".ast_coder",

    # Segurança, Guardião e Criptografia
    "LogosConstitution": ".security",
    "GeometricAnomalyHarness": ".security",
    "SovereignGate": ".security",
    "GuardianEngine": ".guardian",
    "SecurityViolationError": ".guardian",
    "SovereignGuardianProxy": ".guardian_proxy",
    "MEAPostQuantumKyberCore": ".pqc",
    "Scriptografia": ".scriptografia",
    "aplicar_scriptografia": ".scriptografia",

    # Finanças, Trading e Memória
    "ConsensoSoberano": ".Mt5_8",
    "UnifiedMemoryManager": ".memory",
    "HolographicQuantumMemory": ".memory",
    "MEAPricingEngine": ".mea_pricing_engine",
    "MEACBDCLiquidationEngine": ".cbdc_engine",
    "GitOpsManager": ".git",
    "QuantumSREController": ".reliability",

    # Laboratório Matemático
    "RamseyGraphResearchLab": ".math_research",
}


def __getattr__(name: str):
    """
    Carrega sob demanda (PEP 562).
    Suporta tanto classes registradas (ex: mea.EvolutionaryPatcher)
    quanto acesso direto ao submódulo (ex: mea.evolution).
    """
    # 1. Se for uma classe ou função registrada explicitamente
    if name in _LAZY_REGISTRY:
        modulo_relativo = _LAZY_REGISTRY[name]
        try:
            modulo = importlib.import_module(modulo_relativo, __name__)
            # Se o alvo registrado for o próprio submódulo (ex: code_intel)
            if modulo_relativo == f".{name}":
                globals()[name] = modulo
                return modulo
            objeto = getattr(modulo, name)
            globals()[name] = objeto
            return objeto
        except Exception as e:
            logger.error(f"❌ [MEA.LAZY] Falha ao importar '{name}' de '{modulo_relativo}': {e}")
            raise AttributeError(f"Erro ao instanciar '{name}' do Kernel MEA: {e}") from e

    # 2. Fallback: tenta importar como submódulo direto (ex: import mea; mea.evolution)
    try:
        submod = importlib.import_module(f".{name}", __name__)
        globals()[name] = submod
        return submod
    except (ImportError, ModuleNotFoundError):
        pass

    raise AttributeError(f"Módulo ou classe '{name}' não encontrada no Kernel MEA federado.")


def __dir__():
    return sorted(set(list(globals().keys()) + list(_LAZY_REGISTRY.keys())))
