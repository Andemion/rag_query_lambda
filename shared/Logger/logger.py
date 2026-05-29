import logging
import sys


class CustomLoggerAdapter(logging.LoggerAdapter):
    """
    Adapter personnalisé pour ajouter un contexte spécifique (message_id)
    aux logs.
    """

    def process(self, msg, kwargs):
        # Ajoute le message_id au message log si présent dans extra
        message_id = self.extra.get('message_id', 'N/A')
        return f"[MessageID: {message_id}] {msg}", kwargs


def get_logger(name=__name__, message_id=None):
    """
    Retourne un Logger configuré pour être utilisé avec un contexte spécifique.
    Le paramètre `name` permet d'afficher le nom du module appelant dans les logs.
    Le paramètre `message_id` permet de centraliser l'ID du message dans les logs.
    """

    # Supprime la log automatique d'AWS pour éviter la double log
    logging.getLogger().handlers.clear()

    logger = logging.getLogger(name)

    # Supprime tous les handlers existants
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)

    handler = logging.StreamHandler(stream=sys.stdout)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    # Ajoute un adapter pour inclure le `message_id` dans les logs
    adapter = CustomLoggerAdapter(logger, {'message_id': message_id})
    return adapter
