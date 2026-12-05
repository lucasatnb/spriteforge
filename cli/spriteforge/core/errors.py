class SpriteForgeError(Exception):
    """Erro esperado e apresentável ao usuário."""


class ProjectError(SpriteForgeError):
    pass


class RenderError(SpriteForgeError):
    pass


class ExportError(SpriteForgeError):
    pass


class SceneError(SpriteForgeError):
    pass
