Auditoria de Vazamento de Imports: descobre se o MEA_Soberano_Clean está puxando código escondido lá de C:\Mea_bot_git_Qauntum100%\mea.
Auditoria Anti-Trapaça (Data Leakage + CRASH): checa se o cache _mea_qrag_repair_cache_v3 tem algum nome do QuixBugs e mostra as linhas exatas do runner onde CRASH vira ✅.
Teste de Isolamento Estrito + Raio-X dos Operadores AST: força o Python em memória a usar apenas a pasta Clean e lista o catálogo real de mutações em repair_rules_v4.

=== 1. __path__ DO PACOTE MEA ===
  [0] C:\MEA_Soberano_Clean\mea
  [1] C:\Mea_bot_git_Qauntum100%\mea

=== 2. ORIGEM REAL DOS SIMBOLOS DO _LAZY_REGISTRY ===
C:\MEA_Soberano_Clean\mea\l7_guardian.py:2: DeprecationWarning: invalid escape sequence '\M'
  """Extraido automaticamente de C:\MEA_Web_security\server.py."""
2026-12-03 07:15:30,158 | ERROR | ❌ [MEA.LAZY] Falha ao importar 'L7Guardian' de '.l7_guardian': module 'mea.l7_guardian' has no attribute 'L7Guardian'
2026-12-03 07:15:30,449 | ERROR | ❌ [MEA.LAZY] Falha ao importar 'QASandbox' de '.qa_sandbox': module 'mea.qa_sandbox' has no attribute 'QASandbox'
2026-12-03 07:15:30,456 | ERROR | ❌ [MEA.LAZY] Falha ao importar 'SovereignGuardianProxy' de '.guardian_proxy': No module named 'mea.guardian_proxy'
Locais (Clean): 23 | Externos (outra pasta): 29 | Erros: 3
  [EXTERNO] AGIEngine                    -> C:\Mea_bot_git_Qauntum100%\mea\agi.py
  [EXTERNO] ArchitectAgent               -> C:\Mea_bot_git_Qauntum100%\mea\agents.py
  [EXTERNO] BIN_SWAPS                    -> built-in/desconhecido
  [EXTERNO] CoderAgent                   -> C:\Mea_bot_git_Qauntum100%\mea\agents.py
  [EXTERNO] CognitionEngine              -> C:\Mea_bot_git_Qauntum100%\mea\cognition.py
  [EXTERNO] ConsensoSoberano             -> C:\Mea_bot_git_Qauntum100%\mea\Mt5_8.py
  [EXTERNO] DISPATCH_V4                  -> built-in/desconhecido
  [EXTERNO] DirectScriptTools            -> C:\Mea_bot_git_Qauntum100%\mea\script_tools.py
  [EXTERNO] GeometricAnomalyHarness      -> C:\Mea_bot_git_Qauntum100%\mea\security.py
  [EXTERNO] GitOpsManager                -> C:\Mea_bot_git_Qauntum100%\mea\git.py
  [EXTERNO] GuardianEngine               -> C:\Mea_bot_git_Qauntum100%\mea\guardian.py
  [EXTERNO] HolographicQuantumMemory     -> C:\Mea_bot_git_Qauntum100%\mea\memory.py
  [EXTERNO] LogicProver                  -> C:\Mea_bot_git_Qauntum100%\mea\logic.py
  [EXTERNO] LogosConstitution            -> C:\Mea_bot_git_Qauntum100%\mea\security.py
  [EXTERNO] MEAAnnealerSolver            -> C:\Mea_bot_git_Qauntum100%\mea\mea_annealer_engine.py
  [EXTERNO] MEACBDCLiquidationEngine     -> C:\Mea_bot_git_Qauntum100%\mea\cbdc_engine.py
  [EXTERNO] MEAPostQuantumKyberCore      -> C:\Mea_bot_git_Qauntum100%\mea\pqc.py
  [EXTERNO] MEAPricingEngine             -> C:\Mea_bot_git_Qauntum100%\mea\mea_pricing_engine.py
  [EXTERNO] QAAgent                      -> C:\Mea_bot_git_Qauntum100%\mea\agents.py
  [EXTERNO] RamseyGraphResearchLab       -> C:\Mea_bot_git_Qauntum100%\mea\math_research.py
  [EXTERNO] SchurQuantumCore             -> C:\Mea_bot_git_Qauntum100%\mea\schur_core.py
  [EXTERNO] Scriptografia                -> C:\Mea_bot_git_Qauntum100%\mea\scriptografia.py
  [EXTERNO] SecurityViolationError       -> C:\Mea_bot_git_Qauntum100%\mea\guardian.py
  [EXTERNO] SovereignGate                -> C:\Mea_bot_git_Qauntum100%\mea\security.py
  [EXTERNO] SwarmOrchestrator            -> C:\Mea_bot_git_Qauntum100%\mea\colmeia.py
  [EXTERNO] TestArchitectAgent           -> C:\Mea_bot_git_Qauntum100%\mea\agents.py
  [EXTERNO] UnifiedMemoryManager         -> C:\Mea_bot_git_Qauntum100%\mea\memory.py
  [EXTERNO] aplicar_scriptografia        -> C:\Mea_bot_git_Qauntum100%\mea\scriptografia.py
  [EXTERNO] otimizar_rota_2opt           -> C:\Mea_bot_git_Qauntum100%\mea\mea_annealer_engine.py
  [ERRO   ] L7Guardian                   -> Erro ao instanciar 'L7Guardian' do Kernel MEA: module 'mea.l7_guardian' has no attribute 'L7Guardian'
  [ERRO   ] QASandbox                    -> Erro ao instanciar 'QASandbox' do Kernel MEA: module 'mea.qa_sandbox' has no attribute 'QASandbox'
  [ERRO   ] SovereignGuardianProxy       -> Erro ao instanciar 'SovereignGuardianProxy' do Kernel MEA: No module named 'mea.guardian_proxy'
PS C:\MEA_Soberano_Clean> 

> '@ | python -
=== 1. ISOLAMENTO ESTRITO (BLOQUEANDO PASTA EXTERNA) ===
  [OK  ] mea_repair_engine        <- C:\MEA_Soberano_Clean\mea_repair_engine.py
  [OK  ] mea.repair_rules_v4      <- C:\MEA_Soberano_Clean\mea\repair_rules_v4.py
  [OK  ] mea.ast_coder            <- C:\MEA_Soberano_Clean\mea\ast_coder.py
  [OK  ] mea.quantum_brain        <- C:\MEA_Soberano_Clean\mea\quantum_brain.py
  [OK  ] mea.qrag_1m              <- C:\MEA_Soberano_Clean\mea\qrag_1m.py
  [OK  ] mea.episodic_qrag        <- C:\MEA_Soberano_Clean\mea\episodic_qrag.py

=== 2. CATALOGO DE REGRAS (repair_rules_v4) ===
  DISPATCH_V4 (2 chaves): [<class 'ast.BinOp'>, <class 'ast.AugAssign'>]
  BIN_SWAPS: {<class 'ast.Add'>: [(<class 'ast.Sub'>, '+ -> -')], <class 'ast.Sub'>: [(<class 'ast.Add'>, '- -> +'), (<class 'ast.Mod'>, '- -> %'), (<class 'ast.FloorDiv'>, '- -> //')], <class 'ast.Div'>: [(<class 'ast.FloorDiv'>, '/ -> //'), (<class 'ast.Mult'>, '/ -> *')], <class 'ast.FloorDiv'>: [(<class 'ast.Div'>, '// -> /'), (<class 'ast.Mult'>, '// -> *')], <class 'ast.Mult'>: [(<class 'ast.FloorDiv'>, '* -> //'), (<class 'ast.Div'>, '* -> /'), (<class 'ast.Pow'>, '* -> **')], <class 'ast.Mod'>: [(<class 'ast.FloorDiv'>, '% -> //'), (<class 'ast.Sub'>, '% -> -')], <class 'ast.Pow'>: [(<class 'ast.Mult'>, '** -> *')], <class 'ast.BitXor'>: [(<class 'ast.BitAnd'>, '^ -> &'), (<class 'ast.BitOr'>, '^ -> |')], <class 'ast.BitAnd'>: [(<class 'ast.BitXor'>, '& -> ^'), (<class 'ast.BitOr'>, '& -> |')], <class 'ast.BitOr'>: [(<class 'ast.BitAnd'>, '| -> &'), (<class 'ast.BitXor'>, '| -> ^')]}
  Funcoes locais: ['_mut_bin_ou_aug_v4', '_swap_operands', 'gerar_mutacoes_estruturais_v4']
PS C:\MEA_Soberano_Clean> 

