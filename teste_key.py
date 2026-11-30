def obter_email(usuario):
    return usuario.get("contato", {}).get("email", None)
