# -*- coding: utf-8 -*-
# ==============================================================================
#  MEA v7.0.0 'Quantum Core' - MOTOR DO HUNTER-LOOP (DIAGNÓSTICO DE TELEMETRIA)
#  Copyright (c) 2026 Bruno Loureiro Desidera. All rights reserved.
# ==============================================================================
from __future__ import annotations

import os
import sys
import json
import shutil
import subprocess
import logging
import math
import uuid
import builtins
import random
import time
from typing import Any, Dict, List, Optional, Tuple
import asyncio
import inspect

builtins.Any = Any 

from mea.security import SovereignGate, LogosConstitution, AgentRegistry
from mea.cognition import CognitionEngine
from mea.memory import UnifiedMemoryManager
from mea.quantum_brain import QuantumBrain

logger = logging.getLogger("MEA.Reliability")
instance_key = f"MEA-AGIR-{uuid.uuid4()}"


class QuantumSREController:
    def __init__(self, brain: Optional[QuantumBrain] = None):
        self._brain = brain
        self._local_theta = math.pi / 2

    @property
    def theta(self) -> float:
        if self._brain is not None:
            return self._brain.theta
        return self._local_theta

    @theta.setter
    def theta(self, value: float):
        normalized_value = max(0.0, min(math.pi / 2, value))
        if self._brain is not None:
            self._brain.theta = normalized_value
        else:
            self._local_theta = normalized_value

    def rotate(self, success: bool, severity: float = 0.5):
        if self._brain is not None:
            self._brain.pulse(success, severity)
        else:
            if success:
                self.theta = min(math.pi / 2, self.theta + (0.25 * (1.0 - severity)))
            else:
                self.theta = max(0.0, self.theta - (0.45 * severity))
                
        logger.info(f"SRE-QUANTUM | Theta rotacionado para theta={self.theta:.4f} rad")
        print(f"[~] [QUANTUM-SRE] Theta rotacionado para {self.theta:.4f} rad (~{math.degrees(self.theta):.1f}°)")

    def collapse(self) -> str:
        prob_proceed = math.sin(self.theta) ** 2
        roll = random.random()
        decisao = "PROCEED" if roll <= prob_proceed else "ROLLBACK"
        logger.info(f"SRE-QUANTUM | Colapso SRE. ProbProceed={prob_proceed*100:.1f}%, Decisão: {decisao}")
        return decisao


orig_generate_patch = CognitionEngine.generate_patch

def patched_generate_patch(self, filepath, error_log, vaccines, instruction=None, context=None, *args, **kwargs):
    res = orig_generate_patch(self, filepath, error_log, vaccines, instruction, context=context)
    
    # ⚡ SE RETORNAR CORROTINA, RESOLVE ANTES DE ENTREGAR AO HUNTER-LOOP:
    if inspect.iscoroutine(res):
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    return pool.submit(asyncio.run, res).result()
            else:
                return loop.run_until_complete(res)
        except RuntimeError:
            return asyncio.run(res)
            
    return res

CognitionEngine.generate_patch = patched_generate_patch


def run_test_suite(test_command: str) -> Tuple[bool, str]:
    try:
        # No Windows, ferramentas Node.js e NPM precisam do '.cmd' se chamadas no shell
        # A forma mais segura é garantir que os comandos rodem com feedback claro.
        process = subprocess.Popen(
            test_command, 
            shell=True, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.STDOUT, # Garante que stderr e stdout venham juntos
            encoding="utf-8", 
            errors="ignore"
        )
        output, _ = process.communicate(timeout=60) # Força a captura completa da saída
        
        # O tsc emite "error TS", o rustc emite "error[", o python "Error"
        has_error_keyword = any(k in output.lower() for k in ["error", "exception", "failed", "não reconhecido", "not recognized"])
        
        # Se o comando falhou (exit code != 0) OU se tiver palavras proibidas de erro
        if process.returncode != 0 or has_error_keyword:
            return False, output
            
        return True, output
    except subprocess.TimeoutExpired:
        process.kill()
        return False, "TIMEOUT: O compilador demorou demais para responder."
    except Exception as e:
        return False, f"Falha catastrófica no oráculo de teste: {e}"


def execute_hunter_loop(target_filepath: str, test_cmd: str, master_key: str, instrucao_dev: Optional[str] = None):
    target_filepath = os.path.abspath(target_filepath)
    
    memory_manager = UnifiedMemoryManager()
    brain = QuantumBrain()  # Instancia o cérebro regente primeiro
    gate = SovereignGate(master_key)
    sre = QuantumSREController(brain=brain)
    cognition = CognitionEngine()

    # 🌀 [COLAPSO QUÂNTICO DO ORÁCULO DE TESTE VIA QUANTUM BRAIN]
    # Se o comando for vazio ou genérico, o cérebro colapsa a ferramenta ideal baseada na fase e extensão
    if not test_cmd or test_cmd in ["pytest", "unittest", f'"{sys.executable}" -m unittest', f"'{sys.executable}' -m unittest"]:
        test_cmd = brain.colapsar_test_runner(target_filepath)
        logger.info(f"SRE-QUANTUM | Oráculo colapsado pelo QuantumBrain para '{target_filepath}': {test_cmd}")

    if not gate.check_vitality():
        sys.exit(1)

    workspace_name = os.path.basename(os.getcwd())
    soul_file = f"../soul_transfer_{workspace_name}.json"
    agent_state = {"generation": 1, "success_count": 0, "last_theta": math.pi/2}
    
    if os.path.exists(soul_file):
        try:
            with open(soul_file, "r", encoding="utf-8") as f:
                payload = json.load(f)
                if gate.verify_soul(payload["state"], payload["signature"]):
                    agent_state = payload["state"]
                    brain.theta = agent_state.get("last_theta", math.pi/2)
        except Exception: pass

    AgentRegistry.register_boot(instance_key, agent_state["generation"], "production", brain.theta)

    attempt = 0
    passed = False
    
    last_patch_code = ""
    last_failure_log = ""
    
    while attempt < 6:
        attempt += 1
        print(f"\n🔄 [MEA-ITERATION] Ciclo {attempt}/6...")

        # 1. Prova de Estabilidade
        passed, test_output = run_test_suite(test_cmd)
        
        # 2. Pulsar do Cérebro
        sre.rotate(success=passed, severity=0.8 if not passed else 0.2)
        
        if passed:
            print("[+] [HUNTER-LOOP] SUCESSO! Sistema estável sob consenso.")
            if last_patch_code and last_failure_log:
                print("🧬 [GIBBERLINK] Imunizando o sistema: registrando anticorpo na memória de longo prazo...")
                try:
                    memory_manager.long_term.publish_insight(last_failure_log, last_patch_code)
                except Exception as e:
                    logger.error(f"SRE | Falha ao publicar vacina de código: {e}")
            break
            
        # ⚡ EXIBE O ERRO DO TESTE NO CONSOLE
        print("\n--- [TELEMETRIA: ERRO CAPTURADO NO TESTE] ---")
        print(test_output.strip())
        print("-" * 50 + "\n")
            
        last_failure_log = test_output
        
        # 3. Consulta à Matriz de Memória (Gibberlink)
        # 🛡️ TRAVA SRE: Não usar vacinas prontas para erros de Infraestrutura ou Timeout
        if "TIMEOUT" in test_output or "Falha catastrófica" in test_output:
            logger.warning("SRE | Bypass bloqueado: Erro de infraestrutura não deve usar vacinas prévias.")
            direct_vaccine = None
            contexto = "AVISO DE SRE: O oráculo de teste falhou na execução (Timeout ou Crash de Compilador). O erro pode ser de ambiente."
            vaccines = {}
        else:
            contexto = memory_manager.get_full_context(current_error=test_output, theta=brain.theta)
            vaccines = memory_manager.long_term.fetch_vaccines(test_output, theta=brain.theta)
            
            direct_vaccine = None
            if isinstance(vaccines, dict) and vaccines:
                for key, data in vaccines.items():
                    potencial_patch = data.get("vaccine", "") if isinstance(data, dict) else data
                    # Proteção: Garante que a vacina tem corpo de código real
                    if isinstance(potencial_patch, str) and ("def " in potencial_patch or "{" in potencial_patch or "\n" in potencial_patch):
                        direct_vaccine = potencial_patch
                        break

        # APLICAÇÃO OU SÍNTESE
        if direct_vaccine:
            t_inicio_by = time.perf_counter_ns()
            print("⚡ [GIBBERLINK IMMUNITY] Vacina de código encontrada na RAM! Aplicando patch (Bypass de LLM)...")
            proposed_code = direct_vaccine
            latencia_us = (time.perf_counter_ns() - t_inicio_by) / 1e3
            print(f"⏱️ [GIBBERLINK-BYPASS] Latência: {latencia_us:.2f} μs")
        else:
            print("🧠 [COGNITION] Nenhuma vacina em RAM. Solicitando síntese à IA...")
            proposed_code = cognition.generate_patch(
                target_filepath, 
                test_output, 
                vaccines, 
                instrucao_dev, 
                context=contexto
            )
        
        last_patch_code = proposed_code

        # ⚡ EXIBE O CÓDIGO GERADO PELA IA
        print("\n--- [TELEMETRIA: CÓDIGO PROPOSTO PELA IA] ---")
        print(proposed_code)
        print("-" * 50 + "\n")

        #4
        if LogosConstitution.verify_action(target_filepath, proposed_code):
            with open(target_filepath, "w", encoding="utf-8") as f: 
                f.write(proposed_code)
            memory_manager.record_attempt(attempt, proposed_code, test_output, failed=True)
            print(f"[✅] Patch aplicado em: '{os.path.basename(target_filepath)}'")
        else:
            print("❌ [CONSTITUTION] Patch rejeitado pela análise estática AST.")
            continue

    if passed:
        agent_state["generation"] += 1
        agent_state["success_count"] = agent_state.get("success_count", 0) + 1
        print(f"\n[👑] [SOUL-EVOLUTION] Ascensão para Geração {agent_state['generation']}!")

    agent_state["last_theta"] = brain.theta
    soul_signature = gate.sign_soul(agent_state)
    try:
        with open(soul_file, "w", encoding="utf-8") as f: 
            json.dump({"state": agent_state, "signature": soul_signature}, f, indent=4)
    except Exception as e:
        logger.error(f"SRE | Erro ao salvar soul_transfer: {e}")

    memory_manager.shutdown_persistence()

    AgentRegistry.register_shutdown(instance_key, "SUCCESS" if passed else "FAILED", brain.theta)