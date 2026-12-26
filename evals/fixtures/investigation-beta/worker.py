def execute(source, resolved):
    if source["manifest"] != resolved["identity"]:
        raise ValueError("identity changed")
    return {"executed_identity": resolved["identity"]}
