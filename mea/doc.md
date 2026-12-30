1. Diagramas de Arquitetura & Fluxo (Mermaid)
1.1 Arquitetura Geral do Sistema (Frontend 
↔
↔
 Backend 
↔
↔
 Kernel MEA)
Diagrama
Diagrama de sereia
1.2 Pipeline de Ingestão, Filtro & Indexação (sync_cofre)
Diagrama
Diagrama de sereia
1.3 Pipeline de Consulta (recall) e Auditoria Dupla (POST /api/ask)
Diagrama
Diagrama de sereia
1.4 Diagrama de Classes & Modelo de Dados (classDiagram)
Diagrama
Diagrama de sereia
1.5 Diagrama de Interação do Frontend (sequenceDiagram)
Diagrama
Diagrama de sereia
2. Kernel de Busca, Matemática & Fórmulas Exatas
2.1 Carregamento Sob Demanda — mea/__init__.py
Padrão PEP 562: Define _LAZY_REGISTRY mapeando 31 símbolos públicos (ex: "QuantumFractalMemory": ".qrag", "QuantumFractalMemory1M": ".qrag_1m", "FractalQuantumCompressor": ".fractal", "QuantumBrain": ".quantum_brain", "UnifiedMemoryManager": ".memory").
__getattr__(name: str): importa o submódulo sob demanda via importlib.import_module(modulo_relativo, __name__), obtém a classe, salva em globals()[name] como cache e retorna. Evita o cold-start de módulos pesados não utilizados.
__dir__(): lista chaves globais + chaves do _LAZY_REGISTRY.
2.2 Motor Fractal — mea/fractal.py (FractalQuantumCompressor)
Método	Operação / Fórmula
__init__(n_qubits, max_iter, escape_radius)	Define total_states = 1 << n_qubits e pré-computa _norm_factor.
_state_to_complex(state_int)	Dobra state_int em 64 bits via XOR (^) se 
N
>
64
N>64
. Divide em low_32 (Real) e high_32 (Imaginário) com Pirâmide Wavelet Multiescala de 4 octetos:
real_c
=
(
1.80
b
3
+
0.54
b
2
+
0.23
b
1
+
0.13
b
0
)
−
2.0
∈
[
−
2.0
,
0.7
]
real_c=(1.80b 
3
​
 +0.54b 
2
​
 +0.23b 
1
​
 +0.13b 
0
​
 )−2.0∈[−2.0,0.7]

imag_c
=
(
1.60
b
3
+
0.48
b
2
+
0.20
b
1
+
0.12
b
0
)
−
1.2
∈
[
−
1.2
,
1.2
]
imag_c=(1.60b 
3
​
 +0.48b 
2
​
 +0.20b 
1
​
 +0.12b 
0
​
 )−1.2∈[−1.2,1.2]
_raw_amplitude(state_int)	Itera 
z
k
+
1
=
z
k
2
+
c
z 
k+1
​
 =z 
k
2
​
 +c
 por até max_iter passos enquanto 
∣
z
∣
≤
2.0
∣z∣≤2.0
.
Se divergir no passo 
k
k
: 
mod
=
e
−
k
/
max_iter
mod=e 
−k/max_iter
 
; caso contrário: 
mod
=
1
1
+
∣
z
∣
mod= 
1+∣z∣
1
​
 
. Fase: 
ϕ
=
arg
⁡
(
z
+
c
)
ϕ=arg(z+c)
.
_calcular_fator_normalizacao()	Soma 
∣
ψ
(
s
)
∣
2
∣ψ(s)∣ 
2
 
 nos primeiros 
min
⁡
(
2
N
,
2048
)
min(2 
N
 ,2048)
 estados e extrapola pela razão do espaço total para normalização de Born. (Nota: em 
N
=
64
N=64
, gera divisor 
∼
10
8
∼10 
8
 
, tornando abs(amp) próximo de 
10
−
8
10 
−8
 
; no qrag_1m.py usa-se o módulo local não escalado pelo 
2
64
2 
64
 
).
get_amplitude / get_probability	$\langle x
sample_mcmc(num_samples, burn_in)	Amostrador Metropolis-Hastings com 50% bit-flip (state ^ (1 << bit)) e 50% salto uniforme; razão de aceitação 
α
=
min
⁡
(
1
,
P
(
x
′
)
/
P
(
x
)
)
α=min(1,P(x 
′
 )/P(x))
.
simular_estabilidade(n_qubits)	Calcula entropia de von Neumann/Shannon sobre até 256 estados: 
H
=
−
∑
p
i
log
⁡
2
(
p
i
+
10
−
15
)
H=−∑p 
i
​
 log 
2
​
 (p 
i
​
 +10 
−15
 )
.
compress / teleport / apply_quantum_operation / simular_teletransporte_3_qubits	Normalização 
L
2
L 
2
​
 
, poda por limiar 
0.01
/
n
0.01/ 
n
​
 
, rotação unitária por fase pura 
e
i
ϕ
e 
iϕ
 
 e simulação do protocolo de Bennett (1993).
2.3 Pré-Processamento Lexical, Stemming & Ontologia — mea/qrag.py e mea/qrag_1m.py
Remoção de Acentos (_remover_acentos):
qrag.py: unicodedata.normalize("NFD") filtrando categoria "Mn".
qrag_1m.py (otimizado): fast-path isascii() + tabela C str.maketrans (_ACENTOS_TRANS) antes de recorrer ao unicodedata.
Normalização de Frases (_normalizar_frases):
Converte expressões compostas antes da quebra de palavras:
trabalhar de casa / trabalho em casa / home office 
→
→
 home_office
auxilio-refeicao / vale-refeicao / vale-alimentacao 
→
→
 vale_refeicao
pessoas de fora 
→
→
 visitante
area das caldeiras 
→
→
 setor caldeiraria
aviso previo 
→
→
 aviso
No qrag_1m.py, dispara _FRASES_REGEX somente se houver substring gatilho (casa, office, vale, auxilio, fora, caldeira, previo).
Tokenização & Filtro (_extrair_palavras / _extrair_tokens):
Extrai códigos hifenizados (\b[a-z]+-\d+\b, ex: f-35, rx-9).
qrag_1m.py: remove pontuação via tabela C _PUNCT_TRANS (preservando _) + .split().
Descarta _STOPWORDS_PT e tokens com len <= 2, exceto _SIGLAS_CURTAS_VALIDAS (ti, rh, pj, vr, va, vt, clt).
Consulta _TOKEN_CACHE (<= 100.000 entradas) no qrag_1m.py.
Stemming Leve em Português (_stem_pt):
Não altera palavras com len <= 4 ou contendo _.
Ordem estrita de sufixos: ("arios", "arias", "ario", "aria", "acoes", "acao", "antes", "ante", "mento", "mente", "ores", "or", "ando", "endo", "indo", "ados", "idas", "ado", "ido", "ais", "eis", "ois", "es", "ar", "er", "ir", "as", "os", "a", "o", "s").
Regra de radical mínimo: min_len = 3 para ("es", "s", "or"), min_len = 4 para os demais. Garante convergência exata entre colaborador 
↔
↔
 colaboradores (colaborad) e funcionario 
↔
↔
 funcionarios (funcion).
Ontologia Dinâmica (registrar_sinonimos):
Para cada par (k, v), normaliza acentos/caixa e registra tanto a chave inteira k quanto o radical _stem_pt(k) apontando para v, limpando _TOKEN_CACHE.
2.4 Cálculos de Assinatura, Busca e Pontuação (recall)
Passo A — Assinatura SimHash 64-bit + Fase Fractal
Cada token 
t
t
 gera um hash de 64 bits via primeiros 16 dígitos hex do MD5: 
h
(
t
)
∈
[
0
,
2
64
−
1
]
h(t)∈[0,2 
64
 −1]
.
Para cada bit 
b
∈
{
0
,
…
,
63
}
b∈{0,…,63}
:
a
b
=
∑
t
∈
T
{
+
1
se 
(
h
(
t
)
≫
b
)
&
1
=
1
−
1
caso contr
a
ˊ
rio
a 
b
​
 = 
t∈T
∑
​
 { 
+1
−1
​
  
se (h(t)≫b)&1=1
caso contr 
a
ˊ
 rio
​
 
O inteiro de estado de 64 qubits é:
S
=
∑
b
=
0
63
I
(
a
b
>
0
)
⋅
2
b
S= 
b=0
∑
63
​
 I(a 
b
​
 >0)⋅2 
b
 
No qrag_1m.py, _simhash_fractal_csr_numba computa 
S
S
, 
ϕ
ϕ
 e 
mod
mod
 em lote paralelo (prange, cache=True), enquanto _simhash_fractal_single_numba computa para a query com nogil=True.
Passo B — Acumulação Vetorizada IDF & Poda Top-64 / Top-16
Para cada token 
t
∈
Q
t∈Q
:
df
(
t
)
=
max
⁡
(
1
,
∣
posting
(
t
)
∣
)
,
idf
(
t
)
=
ln
⁡
(
1
+
N
−
df
(
t
)
+
0.5
df
(
t
)
+
0.5
)
+
0.5
df(t)=max(1,∣posting(t)∣),idf(t)=ln(1+ 
df(t)+0.5
N−df(t)+0.5
​
 )+0.5
Soma total de IDF da pergunta: 
W
Q
=
∑
t
∈
Q
idf
(
t
)
W 
Q
​
 =∑ 
t∈Q
​
 idf(t)
.
_accum_idf_numba(buf, idx_arr, idf) (com nogil=True sobre np.frombuffer(array('I'), dtype=np.uint32)) acumula 
buf
[
d
]
+
=
idf
(
t
)
buf[d]+=idf(t)
 em buffer float32 isolado por thread (threading.local()).
_top64_numba(buf, _active, N, 0.24 \cdot W_Q) seleciona em uma única varredura os até 64 documentos ativos com 
buf
[
d
]
≥
0.24
⋅
W
Q
buf[d]≥0.24⋅W 
Q
​
 
.
qrag_1m.py ordena os candidatos por buf decrescente e avalia os Top-16 (max(16, top_k * 4)).
Passo C — Fórmula Final de Ressonância Quântica (quantum_resonance)
Para cada candidato 
d
d
:
Cobertura Ponderada IDF:
cov_doc
=
∑
t
∈
Q
∩
T
doc
idf
(
t
)
W
Q
,
cov_all
=
∑
t
∈
Q
∩
(
T
doc
∪
T
key
)
idf
(
t
)
W
Q
cov_doc= 
W 
Q
​
 
∑ 
t∈Q∩T 
doc
​
 
​
 idf(t)
​
 ,cov_all= 
W 
Q
​
 
∑ 
t∈Q∩(T 
doc
​
 ∪T 
key
​
 )
​
 idf(t)
​
 

(Trava estrita: se 
cov_doc
<
0.24
cov_doc<0.24
, o candidato é descartado).
Bônus de Chave (bonus_key):
bonus_key
=
{
0.08
⋅
∣
Q
∩
T
key
∣
∣
T
key
∣
se 
T
key
≠
∅
 e cov_doc
≥
0.40
0
caso contr
a
ˊ
rio
bonus_key={ 
0.08⋅ 
∣T 
key
​
 ∣
∣Q∩T 
key
​
 ∣
​
 
0
​
  
se T 
key
​
 

=∅ e cov_doc≥0.40
caso contr 
a
ˊ
 rio
​
 
Penalidade por Entidade Ausente (pen_ent):
_extrair_entidades_consulta(query) captura códigos [A-Za-z]+-\d+, siglas em caixa alta (len >= 2) e nomes próprios após o índice 0. Se 
E
faltantes
⊆
E
query
E 
faltantes
​
 ⊆E 
query
​
 
 não aparecer no texto bruto, nos tokens nem via sinônimo:
pen_ent
=
max
⁡
(
0.35
,
1.0
−
0.55
⋅
∣
E
faltantes
∣
∣
E
query
∣
)
pen_ent=max(0.35,1.0−0.55⋅ 
∣E 
query
​
 ∣
∣E 
faltantes
​
 ∣
​
 )
Fidelidade Hamming 64 Qubits & Ressonância de Fase:
fid
64
=
1.0
−
bit_count
(
S
Q
⊕
S
d
)
64.0
,
res_fase
=
cos
⁡
(
∣
ϕ
Q
−
ϕ
d
∣
)
+
1.0
2.0
,
fase_mod
=
min
⁡
(
1.0
,
res_fase
⋅
mod
d
)
fid 
64
​
 =1.0− 
64.0
bit_count(S 
Q
​
 ⊕S 
d
​
 )
​
 ,res_fase= 
2.0
cos(∣ϕ 
Q
​
 −ϕ 
d
​
 ∣)+1.0
​
 ,fase_mod=min(1.0,res_fase⋅mod 
d
​
 )
Score Final (Modo Soberano vs. Fusão Neural no qrag.py):
Sem vetor neural:
res
=
min
⁡
(
1.0
,
(
0.80
⋅
cov_all
+
0.15
⋅
fid
64
+
0.05
⋅
fase_mod
+
bonus_key
)
⋅
pen_ent
)
res=min(1.0,(0.80⋅cov_all+0.15⋅fid 
64
​
 +0.05⋅fase_mod+bonus_key)⋅pen_ent)
Com vetor neural denso (sim_neural > 0 via _similaridade_cosseno no qrag.py):
res
=
min
⁡
(
1.0
,
(
0.75
⋅
sim_neural
+
0.20
⋅
cov_all
+
0.05
⋅
fid
64
+
0.5
⋅
bonus_key
)
⋅
pen_ent
)
res=min(1.0,(0.75⋅sim_neural+0.20⋅cov_all+0.05⋅fid 
64
​
 +0.5⋅bonus_key)⋅pen_ent)
Retorno exibido em porcentagem: round(res * 100, 2).
2.5 Persistência & Escalabilidade (qrag_1m.py)
Método	Comportamento Técnico
_garantir_capacidade(needed)	Dobra a capacidade dos arrays _states, _phases, _mods, _active (new_cap *= 2) evitando realocações 
O
(
N
2
)
O(N 
2
 )
.
_get_thread_buf(n_docs)	Retorna buffer float32 isolado em self._tls.score_buf por thread, zerado com .fill(0.0).
warmup()	Executa chamada mínima nos 4 kernels Numba para compilar/carregar cache LLVM no __pycache__.
deactivate_prefix(prefix)	Faz soft-delete 
O
(
N
)
O(N)
 setando self._active[i] = False para chaves que iniciam com prefix, evitando reconstrução imediata do índice invertido.
save_snapshot(cache_dir, mtimes)	Escrita atômica (.tmp + os.replace) de arrays.npz (4 arrays NumPy fatiados em _n_docs) e vault_index.pkl (pickle.HIGHEST_PROTOCOL com _keys, _contents, _cats, _inverted_index, mtimes).
load_snapshot(cache_dir)	Restaura arrays.npz e vault_index.pkl para RAM e devolve mapa mtimes.
3. Camada de Inteligência de Código & Auditoria
3.1 mea/code_intel.py
Função / Constante	Responsabilidade
DEFAULT_CONFIG	Define ignore_dirs (venv, .venv, .git, __pycache__, node_modules, .mea_cache, dist, build), ignore_patterns (*.bak*, *.tmp, *.pyc, *.db, *.npz, *.pkl), include_exts (14 extensões de docs e código) e flags dos 4 pilares.
load_vault_config / save_vault_config	Lê e grava .mea_cache/vault_config.json mesclando com DEFAULT_CONFIG.
listar_arquivos_filtrados(base, cfg)	Poda diretórios in-place em os.walk, aplica fnmatch nos padrões ignorados e filtra extensões válidas; retorna (arquivos, bruto, stats).
analisar_projeto(base, arquivos, cfg, fatiar_doc_fn)	Para .py com AST: extrai Import/ImportFrom, ClassDef/FunctionDef/AsyncFunctionDef inteiros (sem quebrar por linha em branco), decoradores FastAPI (@app.get/post/put/delete), chamadas (ast.Call) e __main__. Para .js/.ts/.html/.css: captura nomes de funções JS e fatia em blocos de 45 linhas. Para docs: chama fatiar_doc_fn. Se enable_architecture_map, gera __ARQUITETURA_MEA__.md :: Mapa Geral.
auditar_codigo_resposta(texto_gerado, simbolos_reais, arquivos_reais)	Extrai citações de arquivos (\.(py|js|ts|html|css|md)), rotas (/api/...) e chamadas nome() (filtrando STD_SAFE); retorna VETO_ARQUIVO_INEXISTENTE, VETO_ROTA_INEXISTENTE, VETO_SIMBOLO_INEXISTENTE ou SUCESSO_SIMBOLOS_VERIFICADOS.
calcular_impacto_arquivo(base, rel_path, arquivos)	Calcula Blast Radius: retorna até 12 arquivos .py/.js/.ts/.html que referenciam o stem do arquivo aberto.
3.2 Auditoria Factual Determinística (qrag.py herdada por qrag_1m.py)
_extrair_numeros_e_unidades(texto): Normaliza floats BR (1.500,50 
→
→
 1500.5) e US (1,500.50 
→
→
 1500.5), prefixos (R$) e sufixos (%, mg, g, kg, km, m/metro/metros, hz, ghz, gb, mb, tb, usd, brl/real/reais/r$).
auditar_resposta(...) executa 4 barreiras determinísticas em sequência:
Barreira Numérica + Unidade: Todo número gerado (exceto anos 2022–2026) deve existir em valores_oficiais e ter unidade compatível 
→
→
 senão VETO_NUMERICO_ALUCINACAO.
Barreira de Polaridade & Antônimos: Compara bool(palavras & TERMOS_NEGACAO) e 16 pares em PARES_ANTONIMOS (aprovado/reprovado, autorizado/proibido, permitido/proibido, maior/menor, etc.) 
→
→
 senão VETO_INVERSAO_POLARIDADE.
Barreira de Entidades (extrair_entidades): Siglas [A-Z]{2,} e nomes próprios compostos que não existam no documento oficial 
→
→
 VETO_ENTIDADE_ALUCINADA.
Barreira de Extrapolação Condicional: Se o documento tem termo absoluto (improrrogável, vedado, proibido, exclusivamente, irrevogável, prazo limite), bloqueia condicionais na resposta (\bse\b, \bcaso\b, \bsalvo\b, \bexceto\b, \bmediante\b, \bdesde que\b, pode ser estendido/alterado) 
→
→
 VETO_EXTRAPOLACAO_CONDICIONAL.
auditar_claims_detalhado(...): Segmenta a resposta por pontuação [.!?]\s+, executa auditar_resposta em cada sentença e só aprova (SUCESSO_AUDITADO_TOTAL) se 100% das sentenças passarem; caso contrário retorna VETO_CLAIM_GROUNDING com resposta_segura = conteudo_oficial.
4. Backend Web, Multi-Formato & Autenticação
4.1 Serviço de Usuários — users/auth_service.py
Banco SQLite (users/users.db):
Tabela users: id (PK), username (UNIQUE), full_name, password_hash, salt, default_vault, created_at.
Tabela sessions: token (PK), user_id (FK), created_at.
Criptografia de Senha (_hash_pass): hashlib.pbkdf2_hmac("sha256", pwd, salt, 100_000) com salt aleatório de 16 bytes (secrets.token_hex(16)).
Funções: init_auth_db(), register_user(username, password, full_name, default_vault) (valida len(username)>=3, len(password)>=6), authenticate_user(username, password) (emite token secrets.token_hex(24)), get_user_from_token(token).
4.2 Servidor FastAPI — mea_vault_app.py (Porta 8002)
Ingestão Multi-Formato:
extrair_texto_docx(caminho): lê word/document.xml via zipfile + xml.etree.ElementTree (zero dependência externa).
extrair_texto_pdf(caminho): usa pypdf.PdfReader com fallback binário regex rb"\((.*?)\)T[jJ]".
ler_arquivo_generico(caminho): roteia TEXT_EXTS (13 extensões), DOCX_EXTS, PDF_EXTS.
fatiar_doc(caminho, rel): em .md, remove YAML frontmatter ---, fatia por cabeçalhos # / ## e injeta breadcrumb Documento: {rel_nome} | Secao: {sec}; nos demais formatos, fatia por \n\s*\n (blocos 
≥
15
≥15
 chars).
Orquestração & Estado: INTEL_STATE, garantir_demo_vault(), sync_cofre(forcar_reindex), chamar_ollama(pergunta, evidencia).
Catálogo Completo de Rotas REST:
Método & Rota	Entrada / Payload	Operação & Retorno
GET /	—	Serve templates/index.html (Splash Screen Obsidian).
GET /vault	—	Serve templates/vault.html (Workspace completo).
GET /login	—	Serve templates/login.html.
GET /register	—	Serve templates/register.html.
POST /api/auth/register	{username, password, full_name}	Cria usuário em users.db ou HTTP 400.
POST /api/auth/login	{username, password}	Autentica e retorna {token, id, username, full_name, default_vault}.
GET /api/auth/me	Header Authorization: Bearer <token>	Valida sessão e retorna dados do usuário.
GET /api/config	—	Retorna config atual + stats de filtro + total de símbolos AST.
POST /api/config	ConfigPayload	Salva vault_config.json e executa sync_cofre(forcar_reindex=True).
GET /api/vault_status	—	Retorna {active, path, name, default_demo}.
POST /api/set_vault	{path, create_if_missing}	Alterna VAULT_DIR, reinicia QuantumFractalMemory1M, sincroniza.
GET /api/notes	—	Lista arquivos filtrados (+ __ARQUITETURA_MEA__.md no topo).
GET /api/note?path=...	Query param path	Valida path traversal, devolve {path, content, is_editable, related, blast_radius}.
POST /api/note	{path, content}	Grava arquivo em disco e chama sync_cofre().
POST /api/sync	—	Força sync_cofre(forcar_reindex=True).
GET /api/graph	—	Monta até 80 nós e arestas semânticas com ressonância 
≥
25.0
%
≥25.0%
.
POST /api/ask	{query, use_ollama}	recall(top_k=3) 
→
→
 corte < 50.0% 
→
→
 Multi-Hop (>= 28.0%) 
→
→
 Ollama + auditar_codigo_resposta + auditar_claims_detalhado (fallback automático para APROVADO_DIRETO_MEA).
5. Frontend Modular (templates/ & static/)
5.1 Arquivos HTML & CSS
templates/index.html: Tela inicial idêntica ao Obsidian (cristal SVG, openModal, closeModal, loadDemoVault, confirmVault, links para /login e /register).
templates/login.html & templates/register.html + static/css/auth.css: Formulários dark-mode centralizados ligados ao static/js/auth.js.
templates/vault.html + static/css/obsidian-theme.css:
#topWindowBar (botões Mac 🔴/🟡/🟢, setas ←/→, #tabsBar, +).
#ribbon (faixa vertical: 📁 Arquivos, 🕸️ Grafo, 💬 Chat, ⚙️ Config, 💎 Cofres).
#explorerSide (árvore hierárquica #treeList, botões 📝/🔄/⚙️).
#editorCenter (#inlineTitle, #editor, #graphContainer, #rel com conexões + Blast Radius).
#chatSide (#msgs, checkbox #useOl, #qform).
#settingsModal (explicação didática por seção, chips para venv/.git/__pycache__/node_modules, padrões *.bak*, extensões e switches dos 4 pilares).
5.2 Módulos JavaScript
Arquivo	Funções & Mecânica
static/js/auth.js	handleLogin(ev) (envia credenciais, salva mea_token e mea_user no localStorage, redireciona /vault); handleRegister(ev) (cria conta e redireciona /login).
static/js/vault.js	• Ciclo & Atalhos: initVaultApp() (carrega cofre + listener Ctrl+S / Cmd+S), loadNotes(), resync().
• Árvore & Abas: renderTree(notes), fileItemHtml(p), toggleFolder(el), openNote(p), renderTabs(), selectTab(i), closeTab(i, ev), navHistory(dir) (pilha noteHistory).
• Editor & Relacionamentos: fetchAndShowNote(p) (exibe conteúdo, conexões e 💥 Raio de Explosão clicáveis), createNewNotePrompt(), saveCurrent().
• Layout: switchView('files'|'graph'), toggleChat(), toggleExplorer(), toggleZenMode() (🟡), toggleFullScreen() (🟢).
• Chat & Configurações: ask(ev) (exibe badge de status/score/ms + link clicável Fonte: ... ↗), openSettingsModal(), closeSettingsModal(), saveSettingsAndSync().
static/js/graph.js	• drawGraph(): busca /api/graph, distribui nós e inicia loop requestAnimationFrame(animate).
• animate(): física em 60 FPS — Amortecimento (
v
⋅
0.88
v⋅0.88
), Repulsão de Coulomb (
F
=
750
/
d
2
F=750/d 
2
 
), Atração de Mola Hooke (
F
=
0.035
(
d
−
70
)
F=0.035(d−70)
) e colisão elástica amortecida nas bordas ([30, W-30], [30, H-30], fator -0.7), colorindo nó ativo (#38bdf8), PDF (#ef4444), DOCX (#3b82f6) e demais (#a855f7).
6. Módulos Complementares do Ecossistema & Métricas Validadas
qrag_server.py (Porta 8001): Servidor REST original de governança/auditoria com endpoint POST /api/v1/ai/audit usando QuantumFractalMemory(memory_file=None).
mea/memory.py: Contém WorkingMemory (ring buffer LIFO), JSONGibberlink, LocalMLGibberlink, HybridSREGibberlink, RedisGibberlink, Mem0Gibberlink, UnifiedMemoryManager, HolographicQuantumMemory (FFT com conservação de Parseval para 1 vetor), MEAEnterpriseSpectralBus (OFDMA 32 canais em 1024 complexos) e PhaseOnlyHolographicMemory.
mea/quantum_brain.py: VectorizedCliffordEngine (simulador de estabilizadores Gottesman-Knill 
O
(
N
2
)
O(N 
2
 )
 para portas H, S, CNOT e medição de Born) e QuantumBrain (controle cognitivo por 
θ
θ
 e proporção áurea 
Φ
Φ
).
mea/resonance.py: verificar_integridade_pi (
e
−
∣
∣
ϕ
∣
−
alvo
∣
e 
−∣∣ϕ∣−alvo∣
 
) e verificar_ressonancia_aurea.
6.1 Métricas Empíricas Reais Validadas na Máquina Local
Escala de 1.000.000 de Documentos (QuantumFractalMemory1M, 1 Thread):
Indexação: 30,91 s (~32.350 docs/s) | RAM Total: 765,2 MB
Latência: p50 = 1,66 ms | p95 = 4,17 ms | p99 = 5,71 ms | 538,8 QPS (1 thread) / 787,6 QPS (16 threads Python 3.11)
Suítes de Qualidade & Anti-Alucinação:
test_benchmark_calibrado.py: 100% (8/8 In-Domain), 100% (8/8 OOD), 0,0% Alucinação
test_zero_alucinacao_militar.py (Ollama real): 11/11 aprovados
testar_tudo_agora.py (Multi-formato + Red Team + Grafo + Snapshot + Ollama): 21/21 aprovados
Validação dos 4 Pilares em C:\MEA_Web_Qrag: 470 arquivos brutos 
→
→
 55 válidos (363 blocos AST, 488 símbolos) indexados em 303,75 ms.
6.2 Pontos de Atenção Arquiteturais Atuais (Estado Real do Código)
Isolamento Multi-Tenant: /api/auth/register e /api/auth/login já gravam usuários e tokens em users/users.db, mas as rotas /api/notes, /api/note, /api/ask e /api/graph ainda operam sobre a variável global única VAULT_DIR (próximo passo natural: mapear token -> user_id -> pasta_do_usuario).
Persistência incremental no sync_cofre() atual: Na versão com AST + VaultConfig integrada ao mea_vault_app.py, sync_cofre() recria o índice QuantumFractalMemory1M em ~300 ms para manter simbolos_reais, imports_grafo e __ARQUITETURA_MEA__.md 100% consistentes; para cofres acima de 50.000 arquivos, vale persistir também o catálogo AST no snapshot .pkl.
Símbolos JavaScript no Auditor AST: Para .py, analisar_projeto usa AST completa (ast.parse); para .js/.ts, extrai declarações function nome() via regex (métodos const x = () => ou classes ES6 ainda não entram no catálogo de símbolos JS).

X. O Comando de Síntese Soberana — mea <pedido> (Zero-LLM)
X.1 Arquitetura & Fluxo de Decisão do Comando mea
O comando mea <pedido>, acessível através do Quantum Shell (static/js/vault.js batendo em POST /api/mea), implementa uma rota de processamento neuro-simbólico de dupla via (Dual-Path Routing):
Via de Síntese de Código e Pipelines (Assembler & AST): Se o prompt contiver intenção imperativa de código (gatilhos léxicos como exemplo, codigo, script, como usar, crie, gere, pipeline, monte), o sistema desvia o fluxo para o MEACodeArchitect (mea/ast_coder.py), operando 100% em CPU sem invocar modelos estocásticos.
Via de Síntese Conceitual e Guematria (Quantum Synth): Caso contrário, o comando direciona o fluxo para o motor original measynth.responder, realizando inferência semântica baseada no Arco da Oração e Guematria.
Code
[ POST /api/mea (query) ]
         │
         ▼
  { Contém Gatilhos de Código? }
         ├──► SIM ──► [ MEACodeArchitect / Motor v5 ] ──► (Cache O(1) ou Q-RAG + AST + Sandbox) ──► Retorno Instantâneo
         │
         └──► NÃO ──► [ MEASynthesizer / Guematria ] ──► Síntese Conceitual Tradicional
X.2 Mecânica Interna da Via de Código (MEACodeArchitect)
Quando a via de código é acionada, o motor executa um pipeline de 4 estágios determinísticos:
Atalho Sináptico de Memória Episódica 
O
(
1
)
O(1)
:
O prompt de entrada é normalizado (_normalizar_prompt) e transformado em chave hash SHA-256 (engrama_<hash>.json).
Se o engrama já foi validado em sessões anteriores (persistido permanentemente na pasta scripts_gerados/solucoes_episodicas/), o sistema recupera o bloco e responde em < 0.1 ms (latência sub-milissegundo), retornando o metadado momentum: "O(1)" e a flag status: "MEA_AST_O1 ⚡".
Assembler Multi-Módulo (Chaining Estrutural):
Caso o prompt solicite dois ou mais módulos simultâneos da biblioteca padrão (ex: sqlite3, json, hashlib, base64, zlib, datetime, statistics, pathlib, csv, math), o AST Assembler conecta programaticamente os dados em um fluxo unificado (executar_pipeline()), encadeando o payload sem perdas.
Busca Q-RAG por Ressonância Fractal & Ancoragem Semântica AST:
Se o pedido for um snippet pontual, a consulta utiliza o recall do Q-RAG de 1M blocos.
Parser de Tabelas ASCII: Se o bloco recuperado da documentação contiver estruturas tabulares (como os exemplos de itertools ou math), o método _extrair_tabela_ascii converte as linhas e setas --> em códigos Python executáveis com anotações de comentários de retorno (# ->).
Trava de Ancoragem AST: Antes de aprovar qualquer candidato, um filtro semântico baseado em AST valida se os termos técnicos exigidos no prompt realmente existem nos nós do código, podando desvios e alucinações (modo OOD Shield com 0.0% de alucinação).
Sonda Ativa de Execução & Test-Driven Sandbox:
O código sintetizado passa obrigatoriamente por um ambiente isolado de execução (_testar_sandbox).
Uma Sonda AST Dinâmica inspeciona se há funções orfãs e injeta chamadas de teste em tempo de execução para garantir que o script não seja apenas sintaticamente válido, mas funcionalmente executável.
Se aprovado, o engrama é imediatamente consolidado na memória episódica de longo prazo (LTP - Long-Term Potentiation).
X.3 Contrato de Resposta JSON da API (POST /api/mea)
O endpoint retorna um payload estruturado compatível com a renderização dinâmica de cards do Quantum Shell (static/js/vault.js):
JSON
{
  "status": "MEA_AST_O1 ⚡",
  "ms": 0.04,
  "recall_ms": 0.04,
  "score": 100.0,
  "gematria": "AST",
  "momentum": "O(1)",
  "root": "Sandbox",
  "answer": "# -*- coding: utf-8 -*-\nimport ...\nif __name__ == '__main__': ...",
  "vocab_size": 14,
  "qrag_anchor": "Memória Sináptica O(1) (...)",
  "source": "",
  "model": "Zero-LLM"
}
X.4 Métricas de Performance Registradas em Produção
Latência Média (Busca + AST + Sandbox): ~10 ms a 18 ms no primeiro engrama inédito.
Latência Média (Atalho Sináptico Cacheado): 0.02 ms a 0.05 ms (20 a 50 microssegundos).
Taxa de Assertividade em Sandbox: 100% de execução válida (com re-tentativa e indução automática de dependências órfãs via introspecção de sys.stdlib_module_names).