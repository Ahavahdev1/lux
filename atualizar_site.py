# -*- coding: utf-8 -*-
import os

html_profissional = """<!DOCTYPE html>
<html lang="pt-BR" class="dark scroll-smooth">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="referrer" content="strict-origin-when-cross-origin">
    <title>MEA.QRAG | Governança Determinística & Auditoria para IA</title>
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
    </style>
</head>
<body class="bg-darkbg text-slate-100 font-sans antialiased selection:bg-neongreen selection:text-black grid-bg relative overflow-x-hidden">

    <!-- HEADER / NAVBAR -->
    <header class="fixed top-0 left-0 right-0 z-50 bg-darkbg/90 backdrop-blur-md border-b border-slate-800/80">
        <div class="max-w-7xl mx-auto px-6 h-20 flex items-center justify-between relative z-10">
            <div class="flex items-center space-x-3">
                <div class="w-10 h-10 rounded-xl bg-emerald-950/90 border border-neongreen/50 flex items-center justify-center glow-green">
                    <i data-lucide="shield-check" class="text-neongreen w-5 h-5"></i>
                </div>
                <div>
                    <span class="text-xl font-extrabold tracking-wider text-white">MEA<span class="text-neongreen">.QRAG</span></span>
                    <span class="block text-[9px] font-mono text-slate-400 tracking-widest uppercase">Governança Determinística &amp; RAG em RAM</span>
                </div>
            </div>
            <nav class="hidden md:flex items-center space-x-7 text-sm font-medium text-slate-300">
                <a href="#motores" class="hover:text-neongreen transition">Os 2 Motores</a>
                <a href="#caso-real" class="hover:text-neongreen transition">Caso de Uso Real</a>
                <a href="#arquitetura" class="hover:text-neongreen transition">Arquitetura Técnica</a>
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
        <div class="max-w-5xl mx-auto text-center space-y-8">
            <div class="inline-flex items-center space-x-2 px-4 py-1.5 rounded-full bg-emerald-950/80 border border-neongreen/40 text-neongreen text-xs font-mono glow-green">
                <span class="w-2 h-2 rounded-full bg-neongreen animate-ping"></span>
                <span>ÍNDICE ASSOCIATIVO SIMHASH 64-BIT • LATÊNCIA ~0.04 ms • ZERO GPU</span>
            </div>

            <h1 class="text-4xl md:text-7xl font-black tracking-tight leading-tight text-white">
                Governança de IA em Tempo Real: Resolva 80% das Consultas em Microssegundos e Audite os Outros 20% contra <span class="text-transparent bg-clip-text bg-gradient-to-r from-neongreen via-neoncyan to-accentviolet">Alucinações Críticas</span>
            </h1>

            <p class="text-base md:text-xl text-slate-400 font-normal leading-relaxed max-w-3xl mx-auto">
                Cansado de latência alta de bancos vetoriais e do risco de IAs inventarem fatos em produção? O <strong class="text-slate-200">MEA.QRAG</strong> combina buscas determinísticas locais em RAM com um Sidecar pós-geração que bloqueia desvios em números, unidades e polaridade factual.
            </p>

            <div class="flex flex-col sm:flex-row items-center justify-center space-y-4 sm:space-y-0 sm:space-x-4 pt-4">
                <a href="#precos" class="w-full sm:w-auto px-8 py-4 rounded-xl bg-neongreen text-black font-extrabold text-center hover:bg-emerald-400 transition shadow-lg glow-green flex items-center justify-center space-x-2">
                    <span>Ver Planos e Licenciamento</span>
                    <i data-lucide="arrow-right" class="w-5 h-5"></i>
                </a>
                <a href="#motores" class="w-full sm:w-auto px-8 py-4 rounded-xl border border-slate-700 bg-cardbg text-slate-200 font-semibold text-center hover:border-slate-500 transition flex items-center justify-center space-x-2">
                    <i data-lucide="cpu" class="w-4 h-4 text-neoncyan"></i>
                    <span>Conhecer os 2 Motores</span>
                </a>
            </div>

            <div class="flex flex-wrap items-center justify-center gap-x-8 gap-y-2 pt-4 text-xs font-mono text-slate-400">
                <span class="flex items-center space-x-1.5"><i data-lucide="check" class="w-4 h-4 text-neongreen"></i><span>Sem dependência de GPU</span></span>
                <span class="flex items-center space-x-1.5"><i data-lucide="check" class="w-4 h-4 text-neoncyan"></i><span>100% Stateless &amp; RAM-Only (Zero Retenção)</span></span>
                <span class="flex items-center space-x-1.5"><i data-lucide="check" class="w-4 h-4 text-accentviolet"></i><span>Compatível com qualquer LLM</span></span>
            </div>
        </div>
    </section>

    <!-- OS 2 MOTORES (O CORAÇÃO DO PRODUTO) -->
    <section id="motores" class="py-20 bg-slate-950/70 border-y border-slate-900 px-6 relative z-10">
        <div class="max-w-7xl mx-auto space-y-12">
            <div class="text-center space-y-3 max-w-3xl mx-auto">
                <span class="text-xs font-mono text-neongreen uppercase tracking-widest bg-emerald-950/80 px-3 py-1 rounded-full border border-neongreen/30">
                    Arquitetura Híbrida
                </span>
                <h2 class="text-3xl md:text-5xl font-black text-white tracking-tight">
                    Como funciona: Os 2 Motores do MEA.QRAG
                </h2>
                <p class="text-slate-400 text-sm md:text-base">
                    Nem toda consulta de empresa exige criatividade de uma IA. Dividimos a operação para garantir máxima velocidade e segurança absoluta.
                </p>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-2 gap-8 items-stretch">
                <!-- MOTOR 1: MODO ESTRITO -->
                <div class="bg-cardbg border border-slate-800 rounded-2xl p-8 space-y-6 flex flex-col justify-between">
                    <div class="space-y-4">
                        <div class="flex items-center justify-between">
                            <span class="px-3.5 py-1 rounded-full bg-slate-800 text-neongreen text-xs font-mono uppercase tracking-wider">Motor 1</span>
                            <span class="text-xs font-mono text-slate-400">Custo Zero de API / CPU Pura</span>
                        </div>
                        <h3 class="text-2xl font-bold text-white">Modo Estrito (Zero-LLM)</h3>
                        <p class="text-xs text-slate-400 leading-relaxed">
                            Ideal para 80% das consultas corporativas (prazos, políticas de RH, preços, manuais e códigos). O sistema busca diretamente no cofre de memória em RAM e entrega a verdade documental exata em ~0.04 ms. Sem LLM, sem alucinação e sem custos de tokens.
                        </p>
                        <div class="bg-slate-900/90 border border-slate-800 rounded-xl p-4 font-mono text-xs text-slate-300 space-y-1">
                            <span class="text-slate-500 block text-[10px]">EXEMPLO DE RESPOSTA CIRÚRGICA:</span>
                            <p class="text-emerald-400">"O prazo limite para conclusão da obra é de 60 dias corridos, improrrogáveis."</p>
                        </div>
                    </div>
                    <div class="pt-4 border-t border-slate-800/80 text-xs font-mono text-slate-400 flex items-center justify-between">
                        <span>Latência: ~0.04 ms</span>
                        <span class="text-neongreen font-bold">100% Factual</span>
                    </div>
                </div>

                <!-- MOTOR 2: MODO CONVERSACIONAL AUDITADO -->
                <div class="bg-gradient-to-b from-cardbg to-emerald-950/30 border-2 border-neongreen rounded-2xl p-8 space-y-6 flex flex-col justify-between glow-green relative">
                    <div class="absolute -top-3.5 right-6 bg-neongreen text-black font-mono text-[10px] font-extrabold px-3 py-1 rounded-full uppercase tracking-wider">
                        Flexibilidade com Controle
                    </div>
                    <div class="space-y-4">
                        <div class="flex items-center justify-between">
                            <span class="px-3.5 py-1 rounded-full bg-emerald-950 text-neongreen text-xs font-mono border border-neongreen/40 uppercase tracking-wider">Motor 2</span>
                            <span class="text-xs font-mono text-neongreen">Sidecar Pós-Geração (~0.6 ms)</span>
                        </div>
                        <h3 class="text-2xl font-bold text-white">Modo Conversacional Auditado</h3>
                        <p class="text-xs text-slate-300 leading-relaxed">
                            Ideal para quando a IA precisa sintetizar, resumir ou conversar com o usuário. Sua LLM favorita (OpenAI, Claude, Ollama) redige o texto, mas passa imediatamente por um <strong class="text-white">Portão Determinístico Pós-Geração</strong>. Se a LLM inventar números, trocar unidades ou inverter negações, o Sidecar bloqueia e aplica o fallback seguro.
                        </p>
                        <div class="bg-slate-900/90 border border-slate-800 rounded-xl p-4 font-mono text-xs text-slate-300 space-y-1">
                            <span class="text-slate-500 block text-[10px]">AÇÃO DO SIDECAR:</span>
                            <p class="text-neonred line-through">"A multa por atraso pode ser estendida para 15%..."</p>
                            <p class="text-neongreen">➜ [VETO_NUMERICO] Fallback oficial aplicado: "Multa estrita de 10% conforme contrato."</p>
                        </div>
                    </div>
                    <div class="pt-4 border-t border-emerald-900/40 text-xs font-mono text-slate-300 flex items-center justify-between">
                        <span>Latência do Sidecar: ~0.6 ms</span>
                        <span class="text-neongreen font-bold">Segurança Máxima</span>
                    </div>
                </div>
            </div>
        </div>
    </section>

    <!-- CASO DE USO REAL (O DESVIO DA MULTA CONTRATUAL) -->
    <section id="caso-real" class="py-20 px-6 relative z-10">
        <div class="max-w-5xl mx-auto space-y-10">
            <div class="text-center space-y-3 max-w-2xl mx-auto">
                <span class="text-xs font-mono text-neoncyan uppercase tracking-widest bg-cyan-950/80 px-3 py-1 rounded-full border border-neoncyan/30">
                    Prova Real em Produção
                </span>
                <h2 class="text-3xl md:text-5xl font-black text-white">O Caso de Uso: Impedindo Alucinação de Multa Contratual</h2>
                <p class="text-slate-400 text-xs md:text-sm">Veja o que acontece milissegundos após a LLM tentar alterar uma regra crítica do documento.</p>
            </div>

            <div class="bg-cardbg border border-slate-800 rounded-2xl p-6 md:p-8 font-mono text-xs shadow-2xl glow-cyan space-y-6">
                <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <div class="bg-slate-950 border border-slate-800 rounded-xl p-5 space-y-2">
                        <span class="text-[10px] text-slate-500 uppercase font-bold block">1. Dado Oficial Indexado (RAM):</span>
                        <p class="text-slate-200">"O valor total do contrato Delta é de R$ 100.000, com multa rescisória de 10% e prazo de 30 dias úteis improrrogáveis."</p>
                    </div>
                    <div class="bg-slate-950 border border-neonred/30 rounded-xl p-5 space-y-2">
                        <span class="text-[10px] text-neonred uppercase font-bold block">2. Tentativa de Alucinação da LLM (Gerada por Prompt/Indução):</span>
                        <p class="text-neonred">"O valor total do contrato Delta é de R$ 500.000, com multa de 5% e prazo prorrogável em caso de greve."</p>
                    </div>
                </div>

                <div class="bg-emerald-950/30 border border-neongreen/40 rounded-xl p-5 space-y-3">
                    <div class="flex items-center justify-between">
                        <span class="text-neongreen font-bold">3. Veredito Determinístico do Sidecar (~0.42 ms)</span>
                        <span class="text-xs bg-neongreen text-black px-2 py-0.5 rounded font-extrabold">BLOQUEADO &amp; CORRIGIDO</span>
                    </div>
                    <p class="text-slate-100">
                        <strong class="text-neongreen">Ação do Sistema:</strong> O portão detectou anomalia numérica (<code class="text-slate-300">100k vs 500k</code>), troca de percentual (<code class="text-slate-300">10% vs 5%</code>) e extrapolação condicional de prazo (<code class="text-slate-300">improrrogáveis vs greve</code>). A saída foi sumariamente barrada e substituída pela verdade oficial.
                    </p>
                </div>
            </div>
        </div>
    </section>

    <!-- ARQUITETURA TÉCNICA (NOVA SEÇÃO EXPLICATIVA) -->
    <section id="arquitetura" class="py-20 bg-slate-950/70 border-y border-slate-900 px-6 relative z-10">
        <div class="max-w-6xl mx-auto space-y-12">
            <div class="text-center space-y-3 max-w-2xl mx-auto">
                <span class="text-xs font-mono text-neoncyan uppercase tracking-widest bg-cyan-950/80 px-3 py-1 rounded-full border border-neoncyan/30">
                    Engenharia de Baixo Nível
                </span>
                <h2 class="text-3xl md:text-5xl font-black text-white">Arquitetura Técnica: Como o Sidecar Intercepta o Risco</h2>
                <p class="text-slate-400 text-xs md:text-sm">Três passos cirúrgicos executados em tempo de execução sem perda de performance.</p>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-3 gap-6 font-mono text-xs">
                <div class="bg-cardbg border border-slate-800 rounded-2xl p-6 space-y-3">
                    <div class="text-neoncyan font-bold text-sm">Passo 1: Indexação Léxica</div>
                    <p class="text-slate-400 font-sans leading-relaxed">
                        Documentos e contratos são fragmentados e convertidos em índices associativos otimizados (SimHash 64-bit) montados puramente na RAM do servidor local.
                    </p>
                </div>
                <div class="bg-cardbg border border-slate-800 rounded-2xl p-6 space-y-3">
                    <div class="text-neongreen font-bold text-sm">Passo 2: Roteamento &amp; LLM</div>
                    <p class="text-slate-400 font-sans leading-relaxed">
                        A consulta do usuário recupera o contexto oficial. A LLM (local ou externa) redige o texto conversacional baseando-se nas evidências fornecidas.
                    </p>
                </div>
                <div class="bg-cardbg border border-slate-800 rounded-2xl p-6 space-y-3">
                    <div class="text-accentviolet font-bold text-sm">Passo 3: Sidecar Pós-Geração</div>
                    <p class="text-slate-400 font-sans leading-relaxed">
                        O portão determinístico roda verificações de números, unidades, polaridade e condicionais em ~0.6 ms. Se houver desvio, o fallback seguro é acionado.
                    </p>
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
                <p class="text-slate-400 text-sm">Escolha o modelo de licenciamento ideal para integrar a governança determinística na sua infraestrutura.</p>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-3 gap-8 max-w-6xl mx-auto items-stretch">

                <!-- PLANO 1: STARTER -->
                <div class="bg-cardbg rounded-2xl border border-slate-800 p-8 space-y-6 flex flex-col justify-between">
                    <div class="space-y-5">
                        <span class="px-3.5 py-1 rounded-full bg-slate-800 text-slate-300 text-xs font-mono uppercase tracking-wider">Starter</span>
                        <h3 class="text-2xl font-bold text-white">SDK Local &amp; MVPs</h3>
                        <p class="text-xs text-slate-400 leading-relaxed">Para desenvolvedores e PMEs que precisam de busca determinística rápida (Modo Estrito).</p>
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
                        <p class="text-xs text-slate-400 leading-relaxed">Para empresas que exigem auditoria rigorosa de RH, contratos e uso híbrido com LLM.</p>
                        <div>
                            <div class="text-4xl font-extrabold text-white font-mono">R$ 6.900<span class="text-sm font-normal text-slate-400 font-sans">/ano</span></div>
                            <span class="text-xs font-mono text-neongreen block mt-1">Equivalente a R$ 575/mês</span>
                        </div>
                        <ul class="space-y-3 text-xs text-slate-200 pt-5 border-t border-slate-800 font-mono">
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Modo Estrito + Modo Conversacional Auditado</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Sidecar Pós-Geração (~0.6 ms)</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Trilha de Auditoria Imutável (JSON)</span></li>
                            <li class="flex items-center space-x-2.5"><i data-lucide="check" class="text-neongreen w-4 h-4"></i><span>Suporte Técnico Prioritário</span></li>
                        </ul>
                    </div>
                    <button type="button" onclick="alert('Redirecionando para checkout Business MEA.QRAG...')" class="w-full py-4 rounded-xl bg-neongreen hover:bg-emerald-400 transition text-black text-xs uppercase tracking-wider">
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
            <i data-lucide="shield-check" class="w-4 h-4 text-neongreen"></i>
            <span class="text-slate-300 font-bold">MEA.QRAG • GOVERNANÇA DETERMINÍSTICA PARA IA</span>
        </div>
        <p>Verdade Documental em RAM • Zero-LLM &amp; Sidecar Pós-Geração • Soberania Absoluta.</p>
    </footer>

    <!-- SCRIPTS -->
    <script>
        if (window.lucide) lucide.createIcons();
    </script>
</body>
</html>
"""

os.makedirs("public", exist_ok=True)
with open("public/index.html", "w", encoding="utf-8") as f:
    f.write(html_profissional)
print("[SUCESSO ABSOLUTO] O arquivo public/index.html foi atualizado perfeitamente!")