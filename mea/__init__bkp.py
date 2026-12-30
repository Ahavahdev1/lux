# -*- coding: utf-8 -*-
# ==============================================================================
#  MEA v14.5 — SOVEREIGN CORE ENGINE (PEP 562 CANONICAL LAZY LOADER)
#  Elimina o Cold-Start de 36s. Submódulos só são carregados sob demanda real.
#  Copyright (c) 2026 Bruno Loureiro Desidera. All rights reserved.
# ==============================================================================
import importlib

__version__ = "14.5.0"

# Mapeamento sob demanda: "NomeDaClasse": ".nome_do_arquivo"
_LAZY_REGISTRY = {
    # Orquestração, Agentes e Fábrica de Ferramentas
    "AGIEngine": ".agi",
    "ArchitectAgent": ".agents",
    "CoderAgent": ".agents",
    "QAAgent": ".agents",
    "TestArchitectAgent": ".agents",
    "SwarmOrchestrator": ".colmeia",
    "CognitionEngine": ".cognition",
    "LogicProver": ".logic",
    "EvolutionaryPatcher": ".evolution",
    "DirectScriptTools": ".script_tools",
    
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
    
    # 📐 Laboratório de Pesquisa Matemática e Teoria dos Grafos
    "RamseyGraphResearchLab": ".math_research",
}


def __getattr__(name: str):
    """Carrega o módulo sob demanda apenas quando for explicitamente acessado."""
    if name in _LAZY_REGISTRY:
        modulo_relativo = _LAZY_REGISTRY[name]
        modulo = importlib.import_module(modulo_relativo, __name__)
        objeto = getattr(modulo, name)
        globals()[name] = objeto  # Salva em cache para chamadas futuras
        return objeto
    raise AttributeError(f"Módulo ou classe '{name}' não encontrada no Kernel MEA.")


def __dir__():
    return list(globals().keys()) + list(_LAZY_REGISTRY.keys())