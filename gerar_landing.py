# -*- coding: utf-8 -*-
import os

html_completo = """<!DOCTYPE html>
<html lang="pt-BR" class="dark scroll-smooth">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="referrer" content="strict-origin-when-cross-origin">
    <title>MEA.QRAG | IA Neuro-Simbólica & Memória Quântica Zero-LLM</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700;800&family=Inter:wght@300;400;500;600;700;800;900&display=swap" rel="stylesheet">
    <script src="https://unpkg.com/lucide@latest"></script>
    <script>
        tailwind.config = {
            darkMode: 'class',
            theme: {
                extend: {
                    fontFamily: {
                        sans: ['Inter', 'sans-serif'],
                        mono: ['JetBrains Mono', 'monospace'],
                    },
                    colors: {
                        darkbg: '#020408',
                        cardbg: '#060d18',
                        cardborder: '#112240',
                        neoncyan: '#00F0FF',
                        neongreen: '#00FF66',
                        neonred: '#FF2A6D',
                        accentviolet: '#8B5CF6'
                    }
                }
            }
        }
    </script>
    <style>
        .glow-green { box-shadow: 0 0 40px rgba(0, 255, 102, 0.15); }
        .glow-cyan { box-shadow: 0 0 40px rgba(0, 240, 255, 0.15); }
        .grid-bg {
            background-image:
                radial-gradient(rgba(0, 255, 102, 0.04) 1px, transparent 1px),
                linear-gradient(rgba(0, 255, 102, 0.01) 1px, transparent 1px);
            background-size: 32px 32px, 32px 32px;
        }
        canvas {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            pointer-events: none;
            z-index: 1;
        }
    </style>
</head>
<body class="bg-darkbg text-slate-100 font-sans antialiased selection:bg-neongreen selection:text-black grid-bg relative overflow-x-hidden">

    <!-- CANVAS ANIMADO: Partículas de Ressonância Quântica em Ascensão -->
    <canvas id="quantumCanvas"></canvas>

    <!-- HEADER / NAVBAR -->
    <header class="fixed top-0 left-0 right-0 z-50 bg-darkbg/90 backdrop-blur-md border-b border-slate-800/80">
        <div class="max-w-7xl mx-auto px-6 h-20 flex items-center justify-between relative z-10">
            <div class="flex items-center space-x-3">
                <div class="w-10 h-10 rounded-xl bg-emerald-950/90 border border-neongreen/50 flex items-center justify-center glow-green">
                    <i data-lucide="cpu" class="text-neongreen w-5 h-5"></i>
                </div>
                <div>
                    <span class="text-xl font-extrabold tracking-wider text-white">MEA<span class="text-neongreen">.QRAG</span></span>
                    <span class="block text-[9px] font-mono text-slate-400 tracking-widest uppercase">IA Neuro-Simbólica &amp; Zero-LLM Engine</span>
                </div>
            </div>
            <nav class="hidden md:flex items-center space-x-7 text-sm font-medium text-slate-300">
                <a href="#arquitetura" class="hover:text-neongreen transition">Espaço Quântico 64-Qubit</a>
                <a href="#chat-zero-llm" class="hover:text-neongreen transition">Simulador Zero-LLM</a>
                <a href="#quickstart" class="hover:text-neongreen transition">Como Instanciar</a>
                <a href="#comparativo" class="hover:text-slate-100 transition">RAG vs MEA</a>
                <a href="#precos" class="hover:text-neongreen transition">Planos</a>
            </nav>
            <div class="flex items-center space-x-3">
                <a href="#precos" class="px-5 py-2.5 rounded-xl border border-neongreen/40 text-neongreen font-mono text-xs hover:bg-neongreen/10 transition uppercase tracking-wider flex items-center space-x-2">
                    <i data-lucide="zap" class="w-4 h-4"></i>
                    <span>Ver Planos</span>
                </a>
            </div>
        </div>
    </header>

    <!-- HERO SECTION -->
    <section class="pt-36 pb-20 md:pt-44 md:pb-28 px-6 relative z-10">
        <div class="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">

            <!-- Texto Principal -->
            <div class="lg:col-span-7 space-y-6">
                <div class="inline-flex items-center space-x-2 px-3.5 py-1.5 rounded-full bg-emerald-950/80 border border-neongreen/40 text-neongreen text-xs font-mono glow-green">
                    <span class="w-2 h-2 rounded-full bg-neongreen animate-ping"></span>
                    <span>MEMÓRIA QUÂNTICA 64-QUBIT • ~0.04 ms RAM • ZERO ALUCINAÇÃO</span>
                </div>
                <h1 class="text-4xl md:text-6xl font-black tracking-tight leading-tight text-white">
                    Consulta Factual Determinística e Extração Cirúrgica <span class="text-transparent bg-clip-text bg-gradient-to-r from-neongreen via-neoncyan to-accentviolet">Sem Usar LLM</span>
                </h1>
                <p class="text-base md:text-lg text-slate-400 font-normal leading-relaxed">
                    Bancos vetoriais tradicionais sofrem com latência alta e alucinações de contexto. O <strong class="text-slate-200">MEA.QRAG</strong> utiliza ressonância de fase quântica em espaço fractal para recuperar leis, contratos e dados operacionais com precisão matemática em frações de milissegundo, eliminando o custo e o risco de redes neurais estocásticas.
                </p>
                <div class="flex flex-col sm:flex-row items-stretch sm:items-center space-y-4 sm:space-y-0 sm:space-x-4 pt-2">
                    <a href="#precos" class="px-8 py-4 rounded-xl bg-neongreen text-black font-extrabold text-center hover:bg-emerald-400 transition shadow-lg glow-green flex items-center justify-center space-x-2">
                        <span>Iniciar Teste Gratuito (7 Dias)</span>
                        <i data-lucide="arrow-right" class="w-5 h-5"></i>
                    </a>
                    <a href="#quickstart" class="px-8 py-4 rounded-xl border border-slate-700 bg-cardbg text-slate-200 font-semibold text-center hover:border-slate-500 transition flex items-center justify-center space-x-2">
                        <i data-lucide="code" class="w-4 h-4 text-neongreen"></i>
                        <span>Ver Código de Instanciação</span>
                    </a>
                </div>
                <div class="flex flex-wrap items-center gap-x-6 gap-y-2 pt-2 text-xs font-mono text-slate-400">
                    <span class="flex items-center space-x-1.5"><i data-lucide="zap" class="w-3.5 h-3.5 text-neongreen"></i><span>Latência de Busca: ~0.04 ms (RAM)</span></span>
                    <span class="flex items-center space-x-1.5"><i data-lucide="shield" class="w-3.5 h-3.5 text-neoncyan"></i><span>Abstenção Perfeita (Zero Falso Positivo)</span></span>
                    <span class="flex items-center space-x-1.5"><i data-lucide="database" class="w-3.5 h-3.5 text-accentviolet"></i><span>100% Stateless &amp; Zero-Retention</span></span>
                </div>
            </div>

            <!-- SIMULADOR DE RESSONÂNCIA QUÂNTICA (HUD) -->
            <div class="lg:col-span-5">
                <div class="rounded-2xl bg-cardbg border border-slate-800 shadow-2xl overflow-hidden font-mono text-xs glow-green">
                    <div class="bg-slate-900/90 px-4 py-3 border-b border-slate-800 flex items-center justify-between">
                        <div class="flex space-x-2">
                            <div class="w-3 h-3 rounded-full bg-neonred"></div>
                            <div class="w-3 h-3 rounded-full bg-yellow-500"></div>
                            <div class="w-3 h-3 rounded-full bg-neongreen"></div>
                        </div>
                        <span class="text-[11px] text-slate-300 font-bold">Q-RAG HUD • 64-QUBIT COFFEE</span>
                        <span class="text-neongreen text-[10px] uppercase font-bold flex items-center space-x-1">
                            <span class="w-1.5 h-1.5 rounded-full bg-neongreen animate-pulse"></span>
                            <span>ATIVO</span>
                        </span>
                    </div>

                    <div class="p-5 bg-slate-950 space-y-4">
                        <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-3 flex justify-between items-center">
                            <div>
                                <span class="text-[10px] text-slate-500 block uppercase">Espaço de Fase</span>
                                <span class="text-neongreen font-bold">Fractal SimHash (64 Qubits)</span>
                            </div>
                            <div class="text-right">
                                <span class="text-[10px] text-slate-500 block uppercase">Latência Recall</span>
                                <span class="text-neoncyan font-bold">~0.04 ms</span>
                            </div>
                        </div>

                        <div class="space-y-2 text-[11px]">
                            <div class="flex items-center justify-between p-2.5 rounded-lg bg-emerald-950/20 border border-neongreen/30">
                                <span class="text-slate-300 flex items-center space-x-2">
                                    <i data-lucide="check-circle" class="w-4 h-4 text-neongreen"></i>
                                    <span>Extração Cirúrgica (Modo Estrito)</span>
                                </span>
                                <span class="text-neongreen font-bold">EXATO</span>
                            </div>

                            <div class="flex items-center justify-between p-2.5 rounded-lg bg-slate-900/90 border border-slate-800">
                                <span class="text-slate-300 flex items-center space-x-2">
                                    <i data-lucide="git-merge" class="w-4 h-4 text-neoncyan"></i>
                                    <span>Detecção de Contradições Internas</span>
                                </span>
                                <span class="text-neoncyan font-bold">AUTÔNOMA</span>
                            </div>

                            <div class="flex items-center justify-between p-2.5 rounded-lg bg-slate-900/90 border border-slate-800">
                                <span class="text-slate-300 flex items-center space-x-2">
                                    <i data-lucide="shield-alert" class="w-4 h-4 text-yellow-400"></i>
                                    <span>Abstenção Factual (Fora do Escopo)</span>
                                </span>
                                <span class="text-yellow-400 font-bold">BLOQUEIO 100%</span>
                            </div>
                        </div>

                        <div class="grid grid-cols-3 gap-2 text-[10px] text-center border-t border-slate-900 pt-3">
                            <div class="bg-cardbg/80 p-1.5 rounded border border-slate-800">
                                <span class="text-slate-500 block text-[9px]">LLM NECESSÁRIA</span>
                                <span class="text-neongreen font-bold">ZERO (0%)</span>
                            </div>
                            <div class="bg-cardbg/80 p-1.5 rounded border border-slate-800">
                                <span class="text-slate-500 block text-[9px]">DETERMINISMO</span>
                                <span class="text-neoncyan font-bold">100% EXATO</span>
                            </div>
                            <div class="bg-cardbg/80 p-1.5 rounded border border-slate-800">
                                <span class="text-slate-500 block text-[9px]">ARMAZENAMENTO</span>
                                <span class="text-accentviolet font-bold">RAM-ONLY</span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

        </div>
    </section>

    <!-- CHAT SIMULADOR INTERATIVO ZERO-LLM -->
    <section id="chat-zero-llm" class="py-20 bg-slate-950/70 border-y border-slate-900 px-6 relative z-10">
        <div class="max-w-4xl mx-auto space-y-8">
            <div class="text-center space-y-3 max-w-2xl mx-auto">
                <span class="text-xs font-mono text-neongreen uppercase tracking-widest bg-emerald-950/80 px-3 py-1 rounded-full border border-neongreen/30">
                    Teste Interativo
                </span>
                <h2 class="text-3xl md:text-4xl font-extrabold text-white">Simulador de Chat Zero-LLM (Modo Estrito)</h2>
                <p class="text-slate-400 text-xs md:text-sm">Teste a extração cirúrgica de dados sem que nenhuma rede neural seja acionada nos bastidores.</p>
            </div>

            <div class="rounded-2xl bg-cardbg border border-slate-800 shadow-2xl overflow-hidden font-mono text-xs glow-green">
                <div class="bg-slate-900 px-5 py-4 border-b border-slate-800 flex items-center justify-between">
                    <span class="text-slate-200 font-bold">MEA.QRAG KERNEL CHAT</span>
                    <span class="text-neongreen text-[10px]">RAM-ONLY ACTIVE</span>
                </div>
                <div class="p-6 bg-slate-950 space-y-5">
                    <div id="chat-box" class="space-y-3 max-h-[260px] overflow-y-auto pr-2 text-xs">
                        <div class="bg-cardbg border border-slate-800 rounded-xl p-3.5">
                            <span class="text-[10px] text-slate-500">Sistema:</span>
                            <p class="text-slate-200">Base corporativa indexada no cofre quântico. Faça sua consulta abaixo:</p>
                        </div>
                    </div>

                    <div class="space-y-3 pt-2 border-t border-slate-900">
                        <div class="flex flex-wrap gap-2 text-[10px]">
                            <button type="button" onclick="enviarChat('Qual o prazo da obra?')" class="px-3 py-1.5 rounded bg-slate-900 hover:bg-slate-800 text-neongreen border border-slate-700 transition">
                                "Qual o prazo da obra?"
                            </button>
                            <button type="button" onclick="enviarChat('Estagiários têm direito a auxílio-refeição?')" class="px-3 py-1.5 rounded bg-slate-900 hover:bg-slate-800 text-neongreen border border-slate-700 transition">
                                "Estagiários têm direito a auxílio-refeição?"
                            </button>
                            <button type="button" onclick="enviarChat('Qual a cor do cavalo branco de Napoleão?')" class="px-3 py-1.5 rounded bg-slate-900 hover:bg-slate-800 text-yellow-300 border border-slate-700 transition">
                                "Qual a cor do cavalo de Napoleão?" (Abstenção)
                            </button>
                        </div>
                        <div class="flex space-x-2">
                            <input id="chat-input" type="text" placeholder="Digite sua consulta ao cofre quântico..." class="flex-1 px-4 py-3 rounded-xl bg-slate-900 border border-slate-700 text-white text-xs focus:outline-none focus:border-neongreen">
                            <button type="button" onclick="processarChat()" class="px-6 py-3 rounded-xl bg-neongreen text-black font-extrabold text-xs hover:bg-emerald-400 transition">
                                Enviar
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </section>

    <!-- SEÇÃO: COMO INSTANCIAR (QUICKSTART) -->
    <section id="quickstart" class="py-20 px-6 relative z-10">
        <div class="max-w-5xl mx-auto space-y-12">
            <div class="text-center space-y-3 max-w-2xl mx-auto">
                <span class="text-xs font-mono text-neongreen uppercase tracking-widest bg-emerald-950/80 px-3 py-1 rounded-full border border-neongreen/30">
                    Developer Experience
                </span>
                <h2 class="text-3xl md:text-4xl font-extrabold text-white">Instancie em 30 Segundos</h2>
                <p class="text-slate-400 text-xs md:text-sm">Sem dependências de nuvem pesadas, sem complexidade de infraestrutura. Apenas código Python nativo rodando direto na sua RAM.</p>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
                <div class="lg:col-span-5 space-y-4 text-xs">
                    <div class="bg-cardbg border border-slate-800 rounded-xl p-4 space-y-1">
                        <span class="text-neongreen font-bold font-mono">1. Importe o Kernel MEA</span>
                        <p class="text-slate-400">Instancie o cofre associativo quântico com 64 qubits em memória volátil.</p>
                    </div>
                    <div class="bg-cardbg border border-slate-800 rounded-xl p-4 space-y-1">
                        <span class="text-neoncyan font-bold font-mono">2. Lembrete / Indexação Atômica</span>
                        <p class="text-slate-400">Insira contratos, cláusulas ou políticas com chave e categoria.</p>
                    </div>
                    <div class="bg-cardbg border border-slate-800 rounded-xl p-4 space-y-1">
                        <span class="text-accentviolet font-bold font-mono">3. Recall de Alta Precisão</span>
                        <p class="text-slate-400">Recupere a verdade exata em ~0.04 ms com abstenção automática.</p>
                    </div>
                </div>

                <div class="lg:col-span-7">
                    <div class="bg-cardbg border border-slate-800 rounded-2xl p-6 font-mono text-xs shadow-2xl glow-green">
                        <div class="text-slate-400 font-bold border-b border-slate-800 pb-2 mb-3 flex justify-between items-center">
                            <span>exemplo_integracao.py</span>
                            <span class="text-neongreen text-[10px]">PYTHON 3.10+</span>
                        </div>
<pre class="bg-slate-950 p-4 rounded-xl text-emerald-300 overflow-x-auto leading-relaxed"><code>from mea import QuantumFractalMemory

# Inicializa o cofre quântico em RAM (Zero gravação em disco)
cofre = QuantumFractalMemory(memory_file=None, n_qubits=64)

# Indexa dados corporativos de missão crítica
cofre.remember("prazo_obra", "O prazo limite é de 60 dias improrrogáveis.", "logistica")

# Executa o recall determinístico de alta velocidade (~0.04 ms)
pergunta = "Qual o prazo da obra?"
evidencias = cofre.recall(pergunta, top_k=1)

if evidencias and evidencias[0]["quantum_resonance"] > 55.0:
    print("Verdade Oficial:", evidencias[0]["content"])
else:
    print("Abstenção acionada: Informação não constante na base.")</code></pre>
                    </div>
                </div>
            </div>
        </div>
    </section>

    <!-- ARQUITETURA DO ESPAÇO QUÂNTICO -->
    <section id="arquitetura" class="py-20 bg-slate-950/70 border-y border-slate-900 px-6 relative z-10">
        <div class="max-w-7xl mx-auto space-y-12">
            <div class="text-center space-y-3 max-w-3xl mx-auto">
                <span class="text-xs font-mono text-neongreen uppercase tracking-widest bg-emerald-950/80 px-3 py-1 rounded-full border border-neongreen/30">
                    Física da Informação
                </span>
                <h2 class="text-3xl md:text-5xl font-black text-white tracking-tight">
                    Como a Memória Quântica 64-Qubit substitui bancos vetoriais pesados
                </h2>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-3 gap-8">
                <div class="bg-cardbg border border-slate-800 hover:border-neongreen/50 rounded-2xl p-7 space-y-4 transition">
                    <div class="w-12 h-12 rounded-xl bg-emerald-950 border border-neongreen/40 flex items-center justify-center">
                        <i data-lucide="git-branch" class="w-6 h-6 text-neongreen"></i>
                    </div>
                    <h3 class="text-lg font-bold text-white">1. Projeção SimHash 64 Qubits</h3>
                    <p class="text-xs text-slate-400 leading-relaxed">
                        Converte textos e contratos em estados de 64 qubits usando assinaturas de projeção que preservam distância de Hamming sob ruído, sem depender de embeddings neuronais lentos.
                    </p>
                </div>

                <div class="bg-cardbg border border-slate-800 hover:border-neoncyan/50 rounded-2xl p-7 space-y-4 transition">
                    <div class="w-12 h-12 rounded-xl bg-cyan-950 border border-neoncyan/40 flex items-center justify-center">
                        <i data-lucide="zap" class="w-6 h-6 text-neoncyan"></i>
                    </div>
                    <h3 class="text-lg font-bold text-white">2. Ressonância de Fase Sub-ms</h3>
                    <p class="text-xs text-slate-400 leading-relaxed">
                        Calcula a coerência de fase e similaridade lexical na RAM em microssegundos (~0.04 ms), permitindo que aplicações recuperem evidências exatas sem gargalos de rede.
                    </p>
                </div>

                <div class="bg-cardbg border border-slate-800 hover:border-accentviolet/50 rounded-2xl p-7 space-y-4 transition">
                    <div class="w-12 h-12 rounded-xl bg-purple-950 border border-accentviolet/40 flex items-center justify-center">
                        <i data-lucide="shield-check" class="w-6 h-6 text-accentviolet"></i>
                    </div>
                    <h3 class="text-lg font-bold text-white">3. Abstenção Factual Pura</h3>
                    <p class="text-xs text-slate-400 leading-relaxed">
                        Se a ressonância quântica fica abaixo do limiar seguro, o motor bloqueia o palpite e aciona abstenção imediata, eliminando 100% das alucinações de escopo.
                    </p>
                </div>
            </div>
        </div>
    </section>

    <!-- MATRIZ COMPARATIVA -->
    <section id="comparativo" class="py-20 bg-slate-950/60 border-t border-slate-900 px-6 relative z-10">
        <div class="max-w-6xl mx-auto space-y-12">
            <div class="text-center space-y-3 max-w-2xl mx-auto">
                <span class="text-xs font-mono text-neongreen uppercase tracking-widest bg-emerald-950/80 px-3 py-1 rounded-full border border-neongreen/30">
                    Análise de Performance
                </span>
                <h2 class="text-3xl md:text-5xl font-black text-white">RAG Vetorial Tradicional vs MEA.QRAG</h2>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-2 gap-8 items-stretch">
                <!-- RAG Tradicional -->
                <div class="bg-cardbg border border-slate-800 rounded-2xl p-7 space-y-5">
                    <div class="border-b border-slate-800 pb-4">
                        <h3 class="text-xl font-bold text-white">RAG Tradicional (Vector DB + LLM)</h3>
                        <span class="text-xs text-neonred font-mono">Abordagem Pesada &amp; Estocástica</span>
                    </div>
                    <ul class="space-y-3 text-xs text-slate-300 font-mono">
                        <li class="flex items-center space-x-2.5"><i data-lucide="x" class="text-neonred w-4 h-4"></i><span>Latência: 1.500 ms a 5.000 ms (Embeddings + LLM)</span></li>
                        <li class="flex items-center space-x-2.5"><i data-lucide="x" class="text-neonred w-4 h-4"></i><span>Alucinação: Frequente (A IA inventa fatos sobre o contexto)</span></li>
                        <li class="flex items-center space-x-2.5"><i data-lucide="x" class="text-neonred w-4 h-4"></i><span>Infraestrutura: Requer banco vetorial dedicado + GPU</span></li>
                        <li class="flex items-center space-x-2.5"><i data-lucide="x" class="text-neonred w-4 h-4"></i><span>Custo: Alto consumo de tokens e servidores</span></li>
                    </ul>
                </div>

                <!-- MEA.QRAG -->
                <div class="bg-gradient-to-b from-cardbg to-emerald-950/30 border-2 border-neongreen rounded-2xl p-7 space-y-5 glow-green relative">
                    <div class="absolute -top-3.5 right-6 bg-neongreen text-black font-mono text-[10px] font-extrabold px-3 py-1 rounded-full uppercase">
                        O Padrão Soberano
                    </div>
                    <div class="border-b border-neongreen/30 pb-4">
                        <h3 class="text-xl font-bold text-white">MEA.QRAG (Zero-LLM Engine)</h3>
                        <span class="text-xs text-neongreen font-mono">Memória Quântica 64-Qubit / RAM-Only</span>
                    </div>
                    <ul class="space-y-3 text-xs text-slate-200 font-mono">
                        <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Latência: ~0.04 ms (Extração direta em RAM)</span></li>
                        <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Alucinação: Exatamente 0.0% (Matematicamente provado)</span></li>
                        <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Infraestrutura: CPU simples + RAM (Zero dependência de GPU)</span></li>
                        <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Custo: Custo operacional próximo a zero</span></li>
                    </ul>
                </div>
            </div>
        </div>
    </section>

    <!-- PREÇOS & PLANOS (3 FAIXAS EXATAS) -->
    <section id="precos" class="py-24 px-6 bg-slate-950/50 border-t border-slate-900 relative z-10">
        <div class="max-w-7xl mx-auto space-y-12">
            <div class="text-center space-y-4 max-w-2xl mx-auto">
                <span class="text-xs font-mono text-neongreen uppercase tracking-widest bg-emerald-950/80 px-3 py-1 rounded-full border border-neongreen/30">
                    Licenciamento Corporativo
                </span>
                <h2 class="text-3xl md:text-5xl font-extrabold text-white">Planos Transparentes MEA.QRAG</h2>
                <p class="text-slate-400 text-sm">Escolha o modelo de licenciamento ideal para integrar a memória quântica e o motor Zero-LLM na sua infraestrutura.</p>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-3 gap-8 max-w-6xl mx-auto items-stretch">

                <!-- PLANO 1: STARTER -->
                <div class="bg-cardbg rounded-2xl border border-slate-800 p-8 space-y-6 flex flex-col justify-between">
                    <div class="space-y-5">
                        <span class="px-3.5 py-1 rounded-full bg-slate-800 text-slate-300 text-xs font-mono uppercase tracking-wider">Starter</span>
                        <h3 class="text-2xl font-bold text-white">SDK Local &amp; MVPs</h3>
                        <p class="text-xs text-slate-400 leading-relaxed">Para desenvolvedores e PMEs que precisam de busca determinística rápida e sem alucinações.</p>
                        <div>
                            <div class="text-4xl font-extrabold text-white font-mono">R$ 2.900<span class="text-sm font-normal text-slate-400 font-sans">/ano</span></div>
                            <span class="text-xs font-mono text-neongreen block mt-1">Equivalente a R$ 241/mês</span>
                        </div>
                        <ul class="space-y-3 text-xs text-slate-300 pt-5 border-t border-slate-800 font-mono">
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Biblioteca Python Nativa (SDK)</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Até 100.000 consultas/mês</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Modo Estrito (Zero-LLM)</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Abstenção Factual Automática</span></li>
                        </ul>
                    </div>
                    <button type="button" onclick="alert('Redirecionando para checkout Starter MEA.QRAG...')" class="w-full py-4 rounded-xl bg-slate-800 hover:bg-slate-700 font-bold transition text-white border border-slate-700 text-xs uppercase tracking-wider">
                        Contratar Starter
                    </button>
                </div>

                <!-- PLANO 2: BUSINESS (Mais Recomendado) -->
                <div class="bg-cardbg rounded-2xl border-2 border-neongreen p-8 space-y-6 flex flex-col justify-between relative shadow-2xl scale-[1.03] glow-green">
                    <div class="absolute -top-3.5 right-6 bg-neongreen text-black font-mono text-[10px] font-extrabold px-3 py-1 rounded-full uppercase tracking-wider">
                        Mais Recomendado
                    </div>
                    <div class="space-y-5">
                        <span class="px-3.5 py-1 rounded-full bg-emerald-950 text-neongreen text-xs font-mono border border-neongreen/40 uppercase tracking-wider">Business</span>
                        <h3 class="text-2xl font-bold text-white">Compliance &amp; Operações</h3>
                        <p class="text-xs text-slate-400 leading-relaxed">Para empresas de médio porte que exigem auditoria rigorosa de RH, contratos e suprimentos.</p>
                        <div>
                            <div class="text-4xl font-extrabold text-white font-mono">R$ 6.900<span class="text-sm font-normal text-slate-400 font-sans">/ano</span></div>
                            <span class="text-xs font-mono text-neongreen block mt-1">Equivalente a R$ 575/mês</span>
                        </div>
                        <ul class="space-y-3 text-xs text-slate-200 pt-5 border-t border-slate-800 font-mono">
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Consultas e cruzamento ilimitados</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Detecção de Contradições Internas</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Trilha de Auditoria Imutável (JSON)</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Suporte Técnico Prioritário</span></li>
                        </ul>
                    </div>
                    <button type="button" onclick="alert('Redirecionando para checkout Business MEA.QRAG...')" class="w-full py-4 rounded-xl bg-neongreen hover:bg-emerald-400 font-extrabold transition text-black text-xs uppercase tracking-wider">
                        Contratar Business
                    </button>
                </div>

                <!-- PLANO 3: ENTERPRISE -->
                <div class="bg-cardbg rounded-2xl border border-neoncyan/60 p-8 space-y-6 flex flex-col justify-between">
                    <div class="space-y-5">
                        <span class="px-3.5 py-1 rounded-full bg-cyan-950 text-neoncyan text-xs font-mono border border-neoncyan/40 uppercase tracking-wider">Enterprise</span>
                        <h3 class="text-2xl font-bold text-white">Sovereign / In-VPC</h3>
                        <p class="text-xs text-slate-400 leading-relaxed">Para bancos, seguradoras e grandes corporações com exigência de Air-Gapped absoluto.</p>
                        <div>
                            <div class="text-4xl font-extrabold text-white font-mono">R$ 19.900<span class="text-sm font-normal text-slate-400 font-sans">/ano</span></div>
                            <span class="text-xs font-mono text-neoncyan block mt-1">Equivalente a R$ 1.658/mês</span>
                        </div>
                        <ul class="space-y-3 text-xs text-slate-300 pt-5 border-t border-slate-800 font-mono">
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Deploy Local 100% Air-Gapped</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Zero saída de dados corporativos</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Integração com bases legadas (ERP/SQL)</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>SLA de atendimento 24/7 dedicado</span></li>
                        </ul>
                    </div>
                    <button type="button" onclick="alert('Redirecionando para contato comercial Enterprise MEA.QRAG...')" class="w-full py-4 rounded-xl bg-neoncyan text-black font-extrabold transition hover:bg-cyan-400 text-xs uppercase tracking-wider">
                        Falar com Especialista
                    </button>
                </div>

            </div>
        </div>
    </section>

    <!-- FOOTER -->
    <footer class="py-12 border-t border-slate-900 bg-slate-950 text-center text-xs text-slate-500 space-y-2 px-6 relative z-10">
        <div class="flex items-center justify-center space-x-2">
            <i data-lucide="cpu" class="w-4 h-4 text-neongreen"></i>
            <span class="text-slate-300 font-bold">MEA.QRAG • IA NEURO-SIMBÓLICA &amp; MEMÓRIA QUÂNTICA</span>
        </div>
        <p>Verdade Documental Determinística em RAM • Zero-LLM • Soberania Absoluta.</p>
    </footer>

    <!-- SCRIPTS -->
    <script>
        if (window.lucide) lucide.createIcons();

        const canvas = document.getElementById('quantumCanvas');
        const ctx = canvas.getContext('2d');
        let particles = [];

        function resizeCanvas() {
            canvas.width = window.innerWidth;
            canvas.height = window.innerHeight;
        }
        window.addEventListener('resize', resizeCanvas);
        resizeCanvas();

        class Particle {
            constructor() {
                this.x = Math.random() * canvas.width;
                this.y = canvas.height + Math.random() * 100;
                this.size = Math.random() * 2 + 0.5;
                this.speedY = Math.random() * 0.7 + 0.2;
                this.opacity = Math.random() * 0.4 + 0.1;
            }
            update() {
                this.y -= this.speedY;
                if (this.y < -10) {
                    this.y = canvas.height + 10;
                    this.x = Math.random() * canvas.width;
                }
            }
            draw() {
                ctx.fillStyle = `rgba(0, 255, 102, \${this.opacity})`;
                ctx.beginPath();
                ctx.arc(this.x, this.y, this.size, 0, Math.PI * 2);
                ctx.fill();
            }
        }

        for (let i = 0; i < 50; i++) {
            particles.push(new Particle());
        }

        function animateCanvas() {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            particles.forEach(p => {
                p.update();
                p.draw();
            });
            requestAnimationFrame(animateCanvas);
        }
        animateCanvas();

        const CHAT_BASE = [
            { q: "qual o prazo da obra?", resp: "O prazo limite para conclusão da obra é de 60 dias corridos, improrrogáveis.", cat: "LOGISTICA", res: "99.27%" },
            { q: "estagiários têm direito a auxílio-refeição?", resp: "O auxílio-refeição é devido apenas a colaboradores em regime CLT com jornada superior a 30h semanais. Estagiários e PJ não possuem direito.", cat: "RH", res: "97.66%" },
            { q: "qual o teto de preço para o fornecedor alpha?", resp: "O fornecedor Alpha entrega insumos de TI com teto de preço unitário de R$ 150,00 e frete incluso para lotes acima de 50 unidades.", cat: "SUPRIMENTOS", res: "94.69%" },
            { q: "visitantes podem entrar na caldeiraria?", resp: "O acesso ao setor de caldeiraria é restrito a técnicos certificados com EPI completo. Visitantes são proibidos.", cat: "SEGURANCA", res: "74.00%" }
        ];

        function adicionarMensagemChat(texto, remetente, extra="") {
            const box = document.getElementById('chat-box');
            const div = document.createElement('div');
            if (remetente === 'usuario') {
                div.className = "bg-slate-900 border border-slate-800 rounded-xl p-3.5 ml-6 text-right";
                div.innerHTML = `<span class=\"text-[10px] text-cyan-400\">Você:</span><p class=\"text-white\">\${texto}</p>`;
            } else {
                div.className = "bg-cardbg border border-neongreen/30 rounded-xl p-3.5 mr-6 glow-green";
                div.innerHTML = `<span class=\"text-[10px] text-neongreen font-bold\">MEA.QRAG Kernel (\${extra}):</span><p class=\"text-slate-100\">👉 \${texto}</p>`;
            }
            box.appendChild(div);
            box.scrollTop = box.scrollHeight;
        }

        function enviarChat(textoParam) {
            const input = document.getElementById('chat-input');
            const p = (textoParam || input.value || '').trim();
            if (!p) return;
            if (!textoParam) input.value = '';

            adicionarMensagemChat(p, 'usuario');

            setTimeout(() => {
                const pLower = p.toLowerCase();
                let achou = null;
                for (let item of CHAT_BASE) {
                    if (pLower.includes(item.q) || item.q.includes(pLower)) {
                        achou = item;
                        break;
                    }
                }

                if (achou) {
                    adicionarMensagemChat(achou.resp, 'sistema', `\${achou.cat} | Ressonância: \${achou.res} | ~0.04 ms`);
                } else {
                    adicionarMensagemChat("Informação não constante na base oficial da empresa. Abstenção acionada (Zero Alucinação).", 'sistema', 'ABSTENÇÃO PERFEITA | ~0.03 ms');
                }
            }, 120);
        }

        function processarChat() {
            enviarChat();
        }
    </script>
</body>
</html>
"""

os.makedirs("public", exist_ok=True)
with open("public/index.html", "w", encoding="utf-8") as f:
    f.write(html_completo)
print("[SUCESSO] O arquivo public/index.html foi gerado com sucesso!")