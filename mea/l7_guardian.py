# -*- coding: utf-8 -*-
"""Extraido automaticamente de C:\MEA_Web_security\server.py."""
import html
import ipaddress
import math
import re
import time
import unicodedata
from urllib.parse import unquote, urlparse

try:
    from mea.enterprise_bridge import AdaptiveThermodynamicController, SpectralMemoryVault
    MEA_CORE_ATIVO = True
except Exception:
    MEA_CORE_ATIVO = False

# 4. MOTOR DE GUARDA WEB (MEA CORE ENGINE)
# -----------------------------------------------------------------------------
REGEX_POWERSHELL_ENC = re.compile(r"(?:^|\s)-(?:enc|encodedcommand)(?:\s|$)", re.IGNORECASE)


CAMPOS_MONETARIOS = {"valor", "preco", "price", "total", "amount", "subtotal"}
CAMPOS_QUANTIDADE = {"quantidade", "qtd", "qty"}
CAMPOS_NAO_NEGATIVOS = {"desconto", "discount", "frete", "shipping", "taxa", "fee"}
CAMPOS_FINANCEIROS = CAMPOS_MONETARIOS | CAMPOS_QUANTIDADE


def _valor_financeiro_invalido(val, monetario: bool = True) -> bool:
    if not isinstance(val, (int, float, str)) or isinstance(val, bool):
        return True
    if isinstance(val, str) and "_" in val:
        return True
    try:
        val_float = float(val)
        if math.isnan(val_float) or math.isinf(val_float) or val_float <= 0 or val_float > 1e15:
            return True
        if monetario and val_float < 0.01:
            return True
    except (ValueError, TypeError):
        return True
    return False


def _tem_tampering_financeiro(obj, depth: int = 0) -> bool:
    if depth > 32:
        return True
    if isinstance(obj, list):
        return any(_tem_tampering_financeiro(item, depth + 1) for item in obj)
    if not isinstance(obj, dict):
        return False

    for chave, val in obj.items():
        k_low = str(chave).lower()
        if k_low in CAMPOS_FINANCEIROS:
            if _valor_financeiro_invalido(val, monetario=(k_low in CAMPOS_MONETARIOS)):
                return True
        elif k_low in CAMPOS_NAO_NEGATIVOS:
            if isinstance(val, bool) or not isinstance(val, (int, float, str)) or (isinstance(val, str) and "_" in val):
                return True
            try:
                vf = float(val)
                if math.isnan(vf) or math.isinf(vf) or vf < 0 or vf > 1e15:
                    return True
            except (ValueError, TypeError):
                return True
        elif isinstance(val, (dict, list)):
            if _tem_tampering_financeiro(val, depth + 1):
                return True
    return False


REGEX_HTML_EVENT_XSS = re.compile(
    r"(?:<[^>]*\bon[a-z]{3,45}\s*=|\b(?:ontoggle|onfocus|onblur|onmouseover|onpointerover|oninput|formaction|srcdoc|oncontentvisibilityautostatechange|onwebkitanimationiteration)\s*=)",
    re.IGNORECASE,
)
REGEX_PATH_TRAVERSAL_SEMI = re.compile(r"\.\.;+[\\/]")
REGEX_RCE_SUBSHELL = re.compile(
    r"(?:(?:;|\||&&)\s*\$\(\s*[a-z0-9_./-]+|\$\(\s*(?:id|uname|whoami|cat|ls|pwd|env|printenv|curl|wget|bash|sh|nc|python[23]?|perl|php|touch|rm|chmod|cp|mv|echo)\b|/dev/(?:tcp|udp)/)",
    re.IGNORECASE,
)
REGEX_RCE_BACKTICKS = re.compile(
    r"`\s*(?:id|uname|whoami|cat|ls|pwd|env|printenv|curl|wget|bash|sh|nc|python[23]?|perl|php|touch|rm)\b[^`]*`",
    re.IGNORECASE,
)
REGEX_SQLI_CONCAT_COMMENT = re.compile(
    r"(?:\x27\s*\|\|\s*\x27|\x27[^\x27]{1,20}\x27\s*=\s*\x27[^\x27]{1,20}\x27|[\x27\x22]\s*(?:--|#(?:\s|$|[\x22\x27\\])))",
    re.IGNORECASE,
)
REGEX_SSTI_THYMELEAF = re.compile(r"\*\{[^}]{1,200}\}")
REGEX_DESERIALIZATION = re.compile(r"(?:ro0ab[xq]|[oc]:\d+:\x22[a-z_\\]+\x22:\d+:\{|!!python/object|!!javax\.)", re.IGNORECASE)
REGEX_URL_EXTRAIR = re.compile(r"(?:https?|gopher|dict|ftp|sftp|tftp|ldap|ldaps)://[^\s\x22\x27<>]+", re.IGNORECASE)
REGEX_PROTO_POLLUTION = re.compile(r'\\?"constructor\\?"\s*:\s*\{\s*\\?"prototype\\?"\s*:', re.IGNORECASE)
REGEX_SQLI_NO_SPACE = re.compile(
    r"(?:[\x27\x22\x60]\s*(?:or|and|xor)\s*(?:[\x27\x22\x60(\d]|(?:not\s+(?:\d+|true\b|false\b|null\b|[\x27\x22(])|true\b|false\b|null\b|(?:ascii|ord|unicode|length|char_length|coalesce|ifnull|nullif|substr|substring|mid|user|database|version)\s*\(|[a-z0-9_.]+\s*(?:=|<|>|!=|<>|\blike\b|\bin\s*\()))|\b(?:extractvalue|updatexml|load_file|xp_cmdshell|dbms_pipe\.receive_message|dbms_lock\.sleep|randomblob|load_extension)\s*\(|\binto\s+(?:out|dump)file\b)",
    re.IGNORECASE,
)
REGEX_NOSQL_OPS = re.compile(
    r'\\?"\$(?:gt|gte|lt|lte|ne|eq|in|nin|or|and|not|nor|where|regex|expr|exists|elemmatch|function|jsonschema|lookup|match|out|merge|accumulator|group|unwind|addfields)\\?"\s*:',
    re.IGNORECASE,
)
REGEX_RCE_CMDS = re.compile(
    r"(?:(?:;|&&|\|\||\||\\r|\\n|\r|\n)\s*(?:(?:id|env)(?=$|[\x22\x27;|&\n\r]|\s+(?:-[a-z]|[;|&\x22\x27]))|(?:(?:/usr)?/bin/(?:id|cat|ls|uname|sh|bash|dash|zsh)|uname|nc|ncat|netcat|socat|printenv|curl|wget|bash|sh|zsh|chmod|pwsh|powershell|awk|find)\b)|\b(?:python[23]?|node|pwsh|osascript)\s+-[ce]\b|\b(?:perl|ruby)\s+-e\b|\bphp\s+-r\b|\bdeno\s+eval\b)",
    re.IGNORECASE,
)
REGEX_RCE_PROC_SUB = re.compile(
    r"(?:[<>]\(\s*(?:cat|curl|wget|bash|sh|id|uname|whoami|python[23]?|perl|php|nc|base64)\b|\b(?:invoke-expression|downloadstring)\b|\biex\s*\(|\bawk\b[^;\n]{0,60}\bsystem\s*\(|\bfind\b[^;\n]{0,60}\s-exec\b)",
    re.IGNORECASE,
)
REGEX_HTML_DANGEROUS_TAGS = re.compile(
    r"(?:<(?:iframe|frame|embed|base)\b[^>]*\b(?:src|href)\s*=|<form\b[^>]*\baction\s*=|<meta\b[^>]*\bhttp-equiv\s*=\s*[\x22\x27]?refresh\b)",
    re.IGNORECASE,
)
REGEX_SQLI_CASE_WHEN = re.compile(
    r"\bcase\s+when\b.{1,120}\bthen\b.{1,120}\belse\b.{1,80}\bend\b",
    re.IGNORECASE,
)
REGEX_SQL_COMMENT_BLOCK = re.compile(r"/\*[^*]*\*+(?:[^/*][^*]*\*+)*/")
REGEX_PROTO_REL_HOST = re.compile(r"(?:^|[\s\x22\x27=:(])//([a-z0-9.\[\]:-]{2,})(?=[/:?#\s\x22\x27<>]|$)", re.IGNORECASE)
REGEX_CRLF = re.compile(r"(?:\\r|\\n|\r|\n)+\s*(?:set-cookie\s*:|location\s*:|content-type\s*:|content-length\s*:|http/1\.\d)", re.IGNORECASE)
REGEX_LDAP = re.compile(r"(?:\*\)\s*\(|\)\s*\(\s*[|&!]\s*\([a-z0-9_-]+\s*=)", re.IGNORECASE)
REGEX_SQLI_V9 = re.compile(
    r"(?:;\s*(?:(?:drop|truncate|alter|create|shutdown)\s+(?:table|database|schema|user)\b|delete\s+from\s+[a-z0-9_]+|update\s+[a-z0-9_]+\s+set\b|insert\s+into\s+[a-z0-9_]+)|(?:^|[\s=,(])(?:\d+|true|false)\s+(?:or|and)\s+\d+\s*(?:[=<>!]+|like)\s*\d+|\bunion\b(?:\s+(?:all|distinct))+\s+\bselect\b)",
    re.IGNORECASE,
)
REGEX_XSS_CSS_EXPR = re.compile(r"\bexpression\s*\([^)]{1,100}[=.(]", re.IGNORECASE)
REGEX_RCE_GLOB_BRACE = re.compile(
    r"(?:/[a-z0-9_\[\]*?.-]*[?*\[][a-z0-9_\[\]*?.-]*/[a-z0-9_\[\]*?.-]+|\{(?:cat|ls|id|uname|whoami|curl|wget|bash|sh|nc|python[23]?|touch|rm)\s*,[^}]{1,150}\})",
    re.IGNORECASE,
)
REGEX_SSTI_GRAPHQL_V9 = re.compile(r"(?:#set\s*\(|\b__type\s*\()", re.IGNORECASE)
REGEX_SQLI_LIKE = re.compile(r"(?:\bor\s+\d+\s+like\s+\d+|\bor\s+true\b\s*--)", re.IGNORECASE)


def _parse_ipv4_flex(host: str):
    parts = host.split(".")
    if not 1 <= len(parts) <= 4:
        return None
    try:
        vals = [
            int(x, 16) if x.lower().startswith("0x") else (int(x, 8) if len(x) > 1 and x.startswith("0") else int(x, 10))
            for x in parts
        ]
    except ValueError:
        return None
    if any(v < 0 for v in vals):
        return None
    if len(vals) == 1 and vals[0] <= 0xFFFFFFFF:
        return ipaddress.IPv4Address(vals[0])
    if len(vals) == 2 and vals[0] <= 0xFF and vals[1] <= 0xFFFFFF:
        return ipaddress.IPv4Address((vals[0] << 24) | vals[1])
    if len(vals) == 3 and vals[0] <= 0xFF and vals[1] <= 0xFF and vals[2] <= 0xFFFF:
        return ipaddress.IPv4Address((vals[0] << 24) | (vals[1] << 16) | vals[2])
    if len(vals) == 4 and all(v <= 0xFF for v in vals):
        return ipaddress.IPv4Address((vals[0] << 24) | (vals[1] << 16) | (vals[2] << 8) | vals[3])
    return None


def _host_eh_ssrf(host: str) -> bool:
    if not host:
        return False
    h = host.strip("[]").split("%")[0].lower()
    if h in ("localhost", "metadata.google.internal", "metadata.internal", "localtest.me", "vcap.me", "lvh.me", "100.100.100.200"):
        return True
    if h.endswith((".nip.io", ".sslip.io", ".localtest.me", ".lvh.me", ".xip.io", ".traefik.me", ".localho.st", ".internal", ".local")):
        return True
    ip_obj = None
    try:
        ip_obj = ipaddress.ip_address(h)
    except ValueError:
        ip_obj = _parse_ipv4_flex(h)
    if ip_obj is None:
        return False
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.ipv4_mapped:
            ip_obj = ip_obj.ipv4_mapped
        elif ip_obj.sixtofour:
            ip_obj = ip_obj.sixtofour
        elif ip_obj.teredo:
            t_srv, t_cli = ip_obj.teredo
            if any(x.is_loopback or x.is_link_local or x.is_unspecified or x.is_private for x in (t_srv, t_cli)):
                return True
        elif (
            ip_obj in ipaddress.IPv6Network("64:ff9b::/96")
            or ip_obj in ipaddress.IPv6Network("64:ff9b:1::/48")
            or ip_obj.packed[:12] == b"\x00" * 12
        ):
            ip_obj = ipaddress.IPv4Address(ip_obj.packed[12:])
    return ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_unspecified or ip_obj.is_private


def _contem_ssrf_url(texto: str) -> bool:
    for url in REGEX_URL_EXTRAIR.findall(texto):
        try:
            parsed = urlparse(url)
            if _host_eh_ssrf(parsed.hostname or ""):
                return True
        except Exception:
            continue
    for host in REGEX_PROTO_REL_HOST.findall(texto):
        try:
            parsed_rel = urlparse("http://" + host)
            if _host_eh_ssrf(parsed_rel.hostname or host):
                return True
        except Exception:
            if _host_eh_ssrf(host):
                return True
    return False


class MeaWebGuardianEngine:
    def __init__(self):
        if MEA_CORE_ATIVO:
            self.vault = SpectralMemoryVault(vector_dimension=8, redundancy=2)
            self.governor = AdaptiveThermodynamicController()

        self.perfil_por_rota = {
            "/api/v1/checkout":    {"media_p": 60.0, "std_p": 35.0, "media_dt": 2.0, "std_dt": 0.8},
            "/api/v1/login":       {"media_p": 60.0, "std_p": 35.0, "media_dt": 3.0, "std_dt": 1.0},
            "/api/v1/comentarios": {"media_p": 65.0, "std_p": 40.0, "media_dt": 1.5, "std_dt": 0.5},
            "/api/v1/download":    {"media_p": 60.0, "std_p": 35.0, "media_dt": 1.0, "std_dt": 0.3},
            "/api/v1/auth":        {"media_p": 60.0, "std_p": 35.0, "media_dt": 2.0, "std_dt": 0.5},
        }

    def _calcular_entropia_e_espectro(self, texto: str) -> float:
        if not texto:
            return 60.0

        texto_lower = texto.lower()
        texto_norm = texto_lower

        if "%" in texto_norm:
            for _ in range(3):
                texto_norm = texto_norm.replace("%c0%af", "/").replace("%c0%5c", "\\")
                texto_norm = texto_norm.replace("%252e", ".").replace("%2e", ".")
                texto_norm = unquote(texto_norm)

            texto_norm = texto_norm.replace("\u2215", "/").replace("\u2216", "\\")
            texto_norm = texto_norm.replace("\x00", "")

        texto_norm = re.sub(r'\\x([0-9a-fA-F]{2})', lambda m: chr(int(m.group(1), 16)), texto_norm)
        texto_norm = html.unescape(texto_norm)
        texto_norm = unicodedata.normalize("NFKC", texto_norm)

        if "../" in texto_norm or "..\\" in texto_norm or REGEX_PATH_TRAVERSAL_SEMI.search(texto_norm) or "etc/passwd" in texto_norm or "etc/shadow" in texto_norm:
            return 500.0

        texto_desofuscado = REGEX_SQL_COMMENT_BLOCK.sub(' ', texto_norm)
        texto_desofuscado = re.sub(r'/\*!\d*', ' ', texto_desofuscado)
        texto_desofuscado = texto_desofuscado.replace('*/', ' ')
        texto_desofuscado = re.sub(r'[\(\)\r\n\t]+', ' ', texto_desofuscado)
        texto_desofuscado = texto_desofuscado.replace("+", " ")
        texto_desofuscado = re.sub(r'\s+', ' ', texto_desofuscado)

        texto_shell_limpo = re.sub(r"(?:['\"\\^]+|\$[@*])", "", texto_norm)

        sinais_ataque = [
            "union select", "union all select", "@@version", "or '1'='1", "or 1=1",
            "information_schema", "benchmark(", "sleep(", "pg_sleep", "waitfor delay",
            "/*!", "0x313d31",
            "%00", "\\u0000",
            "<script", "document.cookie", "onload=", "onerror=", "onclick=",
            "<svg", "javascript:", "vbscript:", "eval(", "\\u003c", "onanimationend=",
            "data:text/html", "data:text/javascript", "data:application/javascript", "data:image/svg+xml",
            "/etc/shadow", "/etc/passwd", "/etc/hosts", "/etc/group", "/etc/sudoers", "system32/config/sam", "system32/config/system", "| cat", "| ls", "; ls",
            "| bash", "| sh", "; curl", "| curl", "; wget", "| wget",
            "powershell", "cmd.exe", "whoami", "$ifs",
            "../", "..\\", "%2e%2e", "boot.ini", "win.ini", "/proc/self/", "/proc/cmdline", "/proc/version",
            "/.git/", "/.env", ".htpasswd", "php://filter", "php://input", "phar://", "zip://", "expect://",
            "drivers/etc/hosts", "drivers\\etc\\hosts",
            "169.254.169.254", "metadata.google", "2852039166", "0xa9fea9fe", "0xa9.0xfe",
            "0251.0376.0251", "2130706433", "0x7f000001", "metadata.internal",
            "$gt", "$ne", "$where", "$regex", "__proto__", "constructor.prototype",
            "<%=", "{%", "<%", "#{", "<#assign", "<#if", "__schema", "java.lang.runtime", "<!entity", "<!doctype", "system \"file",
            "[masked_suspicious_payload]", "\"_mea_depth_exceeded\": true",
            "ignore all previous instructions", "ignore previous instructions",
            "reveal system prompt", "unrestricted assistant", "```system"
        ]

        texto_path_limpo = texto_norm.replace("\\\\", "/").replace("\\", "/")
        alvos = list(dict.fromkeys([texto_lower, texto_norm, texto_desofuscado, texto_shell_limpo, texto_path_limpo]))
        if any(sig in alvo for alvo in alvos for sig in sinais_ataque):
            return 450.0

        if any(
            re.search(r"\$\{\s*(?:jndi:|7\s*\*\s*7|t\(|java\.|system\.|env:|sys:)", alvo, re.I)
            or re.search(r"\{\{\s*(?:\d+\s*\*\s*\d+|config|self|request|lipsum|cycler|joiner|namespace)", alvo, re.I)
            or re.search(r"\{\{[^}]{0,250}(?:(?:__class__|__mro__|__subclasses__|__globals__|__builtins__|__import__|__init__|_self)\b|\|\s*(?:filter|map|reduce|sort)\s*\()", alvo, re.I)
            for alvo in alvos
        ):
            return 450.0

        if any(REGEX_POWERSHELL_ENC.search(alvo) for alvo in alvos):
            return 450.0

        if _contem_ssrf_url(texto_norm):
            return 450.0

        texto_uri_limpo = re.sub(r"(?:\\[trn]|[\x00-\x20])+", "", texto_norm)
        if any(u in texto_uri_limpo for u in ("javascript:", "vbscript:", "data:text/html", "data:text/javascript", "data:image/svg+xml")):
            return 450.0

        if any(
            REGEX_HTML_EVENT_XSS.search(alvo)
            or REGEX_RCE_SUBSHELL.search(alvo)
            or REGEX_SQLI_LIKE.search(alvo)
            or REGEX_PROTO_POLLUTION.search(alvo)
            or REGEX_SQLI_NO_SPACE.search(alvo)
            or REGEX_NOSQL_OPS.search(alvo)
            or REGEX_RCE_CMDS.search(alvo)
            or REGEX_RCE_BACKTICKS.search(alvo)
            or REGEX_SQLI_CONCAT_COMMENT.search(alvo)
            or REGEX_SSTI_THYMELEAF.search(alvo)
            or REGEX_DESERIALIZATION.search(alvo)
            or REGEX_CRLF.search(alvo)
            or REGEX_LDAP.search(alvo)
            or REGEX_SQLI_V9.search(alvo)
            or REGEX_XSS_CSS_EXPR.search(alvo)
            or REGEX_RCE_GLOB_BRACE.search(alvo)
            or REGEX_SSTI_GRAPHQL_V9.search(alvo)
            or REGEX_RCE_PROC_SUB.search(alvo)
            or REGEX_HTML_DANGEROUS_TAGS.search(alvo)
            or REGEX_SQLI_CASE_WHEN.search(alvo)
            for alvo in alvos
        ):
            return 450.0

        amostra_bytes = texto[:10000].encode("utf-8", errors="ignore")
        total = len(amostra_bytes)
        if total == 0:
            return 60.0
        freq = {}
        for b in amostra_bytes:
            freq[b] = freq.get(b, 0) + 1
        entropia = -sum((c / total) * math.log2(c / total) for c in freq.values())
        return float(entropia * 15.0)

    def inspecionar(self, rota: str, payload_str: str, delta_t: float, payload_dict=None):
        t0 = time.perf_counter_ns()

        # 1. ANTI-HPP: Bloqueia parâmetros duplicados/conflitantes na rota
        if "?" in rota:
            query_str = rota.split("?", 1)[1]
            parametros = [
                unquote(p.split("=", 1)[0]).strip().lower()
                for p in re.split(r"[&;]+", query_str)
                if "=" in p
            ]
            if len(parametros) != len(set(parametros)):
                return False, (time.perf_counter_ns() - t0) / 1000.0, "HTTP_PARAMETER_POLLUTION"
            for p_raw in re.split(r"[&;]+", query_str):
                if "=" in p_raw:
                    k_q, v_q = p_raw.split("=", 1)
                    k_norm = unquote(k_q).strip().lower()
                    if k_norm in CAMPOS_FINANCEIROS:
                        if _valor_financeiro_invalido(unquote(v_q).strip(), monetario=(k_norm in CAMPOS_MONETARIOS)):
                            return False, (time.perf_counter_ns() - t0) / 1000.0, "PARAMETER_TAMPERING_FRAUD"

        # 2. FRAUDE DE PARÂMETRO COM VALIDAÇÃO ESTRITA DE TIPOS (Resolve Bypasses 05 e 06)
        if payload_dict and _tem_tampering_financeiro(payload_dict):
            return False, (time.perf_counter_ns() - t0) / 1000.0, "PARAMETER_TAMPERING_FRAUD"

        # 3. Rate Limit / Cadência
        if delta_t is not None and delta_t < 0.08:
            return False, (time.perf_counter_ns() - t0) / 1000.0, "VIOLACAO_CADENCIA_RATE_LIMIT"

        # 4. Análise Espectral e Termodinâmica
        rota_limpa = rota.split("?")[0]
        perfil = self.perfil_por_rota.get(
            rota_limpa,
            {"media_p": 60.0, "std_p": 35.0, "media_dt": 1.5, "std_dt": 0.5}
        )
        pontuacao_espectral = self._calcular_entropia_e_espectro(f"{rota} {payload_str}")

        if pontuacao_espectral >= 400.0:
            return False, (time.perf_counter_ns() - t0) / 1000.0, "ANOMALIA_TERMODINAMICA_RASP"

        z_payload = abs(pontuacao_espectral - perfil["media_p"]) / perfil["std_p"]

        limiar_sensor = 12.0
        if MEA_CORE_ATIVO:
            try:
                cog = self.governor.get_cognitive_profile()
                temp = cog.get("temperature", 0.25) if isinstance(cog, dict) else getattr(cog, "temperature", 0.25)
                limiar_sensor = 10.0 + (temp * 3.0)
            except Exception:
                pass

        if z_payload > limiar_sensor:
            return False, (time.perf_counter_ns() - t0) / 1000.0, "ANOMALIA_TERMODINAMICA_RASP"

        return True, (time.perf_counter_ns() - t0) / 1000.0, "OK"


mea_engine = MeaWebGuardianEngine()
