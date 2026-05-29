import logging
import os
from boto3 import Session


class SNSClient:
    """
    Classe pour interagir avec le service SNS d'AWS.

    :param aws_session: Objet de session AWS pour authentifier les appels SNS.
    :param logger: Logger pour capturer les informations de journalisation.
    """

    def __init__(self, aws_session: Session, logger: logging.Logger) -> None:
        # Initialisation du client SNS avec les informations de région
        self.sns_client = aws_session.client("sns", region_name=os.getenv('AMAZON_REGION'))
        self.logger = logger

    def publish_to_topic(self, topic_arn: str, message: str, subject: str = None) -> dict:
        """
        Publie un message sur un topic SNS.

        :param topic_arn: ARN du topic SNS où publier le message.
        :param message: Message à envoyer.
        :param subject: (Optionnel) Sujet du message.
        :return: Réponse brute de l'API SNS.
        """
        self.logger.info(f"Publishing message to SNS topic: {topic_arn}")
        try:
            response = self.sns_client.publish(
                TopicArn=topic_arn,
                Message=message,
                Subject=subject
            )
            self.logger.debug(f"Publish response: {response}")
            return response
        except Exception as e:
            self.logger.error(f"Error publishing to topic {topic_arn}: {e}")
            raise

    def send_sms(self, phone_number: str, message: str) -> dict:
        """
        Envoi d'un SMS à un numéro de téléphone via SNS.

        :param phone_number: Numéro de téléphone au format E.164 (par exemple, +14155552671).
        :param message: Contenu du message SMS.
        :return: Réponse brute de l'API SNS.
        """
        self.logger.info(f"Sending SMS to phone number: {phone_number}")
        try:
            response = self.sns_client.publish(
                PhoneNumber=phone_number,
                Message=message
            )
            self.logger.debug(f"Send SMS response: {response}")
            return response
        except Exception as e:
            self.logger.error(f"Error sending SMS to {phone_number}: {e}")
            raise

    def list_topics(self) -> list:
        """
        Liste tous les topics SNS dans la région configurée.

        :return: Liste des ARN des topics SNS.
        """
        self.logger.info("Listing SNS topics.")
        try:
            response = self.sns_client.list_topics()
            topics = response.get('Topics', [])
            self.logger.info(f"Found {len(topics)} topics.")
            return [topic['TopicArn'] for topic in topics]
        except Exception as e:
            self.logger.error(f"Error listing SNS topics: {e}")
            raise

    def subscribe_to_topic(self, topic_arn: str, protocol: str, endpoint: str) -> dict:
        """
        Souscrit à un topic SNS via un protocole donné.

        :param topic_arn: ARN du topic SNS à souscrire.
        :param protocol: Protocole de souscription ('email', 'sms', 'lambda', 'https', etc.).
        :param endpoint: Endpoint pour la souscription (adresse e-mail, numéro de téléphone, ARN lambda, URL, etc.).
        :return: Réponse brute de l'API SNS.
        """
        self.logger.info(f"Subscribing to topic {topic_arn} with protocol {protocol} and endpoint {endpoint}.")
        try:
            response = self.sns_client.subscribe(
                TopicArn=topic_arn,
                Protocol=protocol,
                Endpoint=endpoint
            )
            self.logger.debug(f"Subscribe response: {response}")
            return response
        except Exception as e:
            self.logger.error(f"Error subscribing to topic {topic_arn}: {e}")
            raise