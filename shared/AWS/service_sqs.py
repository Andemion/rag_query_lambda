import json
import logging
import os
from typing import Optional, Dict, Any
from botocore.exceptions import ClientError
from boto3 import Session

class SQSClient:
    def __init__(self, aws_session: Session, logger: logging.Logger):
        """
        Initialise le client SQS.

        :param aws_session: La session AWS qui porte l'authentification pour accéder au flux SQS.
        :param logger: Logger pour consigner les événements.
        """
        region = os.getenv('AMAZON_REGION')

        if not region :
            raise ValueError("La variable d'environnement 'AMAZON_REGION' doit être définie.")

        self.sqs_client = aws_session.client("sqs", region_name=region)
        self.logger = logger

    def receive_message(self, queue_url: str) -> Optional[Dict[str, Any]]:
        """
        Récupère un message de la file SQS.

        :return: Le message SQS ou None si aucun message n'est disponible.
        """
        self.logger.info("Tentative de lecture d'un message dans la file SQS.")
        try:
            response = self.sqs_client.receive_message(
                QueueUrl=queue_url,
                MaxNumberOfMessages=1,  # Dépile un seul message à la fois
                WaitTimeSeconds=0  # Pas d'attente
            )
            messages = response.get("Messages", [])
            if not messages:
                self.logger.info("Aucun message disponible dans la file.")
                return None
            self.logger.info("Message reçu avec succès.")
            return messages[0]
        except ClientError as e:
            self.logger.error(f"Erreur lors de la lecture de la file SQS : {e}")
            return None

    def send_message(self, queue_url: str, message_body: Any) -> bool:
        """
        Envoie un message à la file SQS.

        :param queue_url: URL de la file SQS.
        :param message_body: Le contenu du message (une chaîne JSON ou un dictionnaire Python).
        :return: True si le message a été bien envoyé, False sinon.
        """
        self.logger.debug(f"Tentative d'envoi d'un message à la file SQS : {message_body}")
        try:
            # Si message_body est un dictionnaire, le sérialiser en JSON une fois
            if isinstance(message_body, dict):
                serialized_body = json.dumps(message_body)
            elif isinstance(message_body, str):
                # Normaliser pour éviter une double sérialisation en aval
                try:
                    serialized_body = json.dumps(json.loads(message_body))  # Convertit en chaîne JSON normalisée
                except json.JSONDecodeError:
                    raise ValueError("message_body est une chaîne non valide en JSON")
            else:
                raise TypeError("message_body doit être un dictionnaire ou une chaîne JSON valide")

            response = self.sqs_client.send_message(
                QueueUrl=queue_url,
                MessageBody=serialized_body
            )
            self.logger.info(f"Message envoyé avec succès. ID : {response.get('MessageId')}")
            return True
        except (ValueError, TypeError) as e:
            self.logger.error(f"Erreur dans le format de message_body : {e}")
            return False
        except ClientError as e:
            self.logger.error(f"Erreur lors de l'envoi du message SQS : {e}")
            return False

    def delete_message(self, queue_url: str, message: Dict[str, Any]) -> bool:
        """
        Supprime un message de la file SQS.

        :param message: Le message à supprimer.
        :return: True si la suppression a réussi, False sinon.
        """
        try:
            self.sqs_client.delete_message(
                QueueUrl=queue_url,
                ReceiptHandle=message['ReceiptHandle']
            )
            self.logger.info("Message supprimé avec succès de la file.")
            return True
        except ClientError as e:
            self.logger.error(f"Erreur lors de la suppression du message SQS : {e}")
            return False

    def get_queue_attributes(self, queue_url: str, attribute_names: Optional[list] = None) -> Optional[Dict[str, Any]]:
        """
            Récupère les attributs d'une file SQS.

            :param queue_url: URL de la file SQS.
            :param attribute_names: Liste des attributs à récupérer. Par défaut, tous les attributs.
                                    Exemple : ['All', 'ApproximateNumberOfMessages', 'VisibilityTimeout']
                                    'All' pour récupérer tous les attributs.
            :return: Un dictionnaire contenant les attributs de la file ou None en cas d'erreur.
            """
        self.logger.info(f"Récupération des attributs de la file SQS : {queue_url}")
        try:
            response = self.sqs_client.get_queue_attributes(
                QueueUrl=queue_url,
                AttributeNames=attribute_names if attribute_names else ['All']
            )
            self.logger.debug(f"Attributs récupérés : {response.get('Attributes')}")
            return response.get("Attributes", {})
        except ClientError as e:
            self.logger.error(f"Erreur lors de la récupération des attributs de la file SQS : {e}")
            return None
