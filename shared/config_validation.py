import os


def validate_env_vars(required_vars, logger):
    """
    Valide les variables d'environnement requises et les affiche via le logger.

    Args:
        required_vars (list): Liste des variables d'environnement requises.
        logger: Instance du logger à utiliser.
    """
    for var in required_vars:
        value = os.getenv(var)
        if not value:
            raise ValueError(f"Missing required environment variable: {var}")
        else:
            # Masquer ou tronquer les valeurs sensibles
            if var in {"AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "RD_API_KEY", "OPENAI_API_KEY"}:
                logger.info("%s : %s***", var, value[:4])  # Tronquer après 4 caractères
            else:
                logger.info("%s : %s", var, value)


