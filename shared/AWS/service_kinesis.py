import json
import logging
import os
import random
import time

from boto3 import Session

s3_region_name = os.getenv('AMAZON_REGION')


class KinesisClient:
    def __init__(self, aws_session: Session, logger: logging.Logger):
        """
         Initialise le client S3 avec le nom du bucket et les creds

        :param aws_session: la session AWS qui porte l'authentification pour accéder au flux Kinesis
        :param logger: client pour logger
        """
        self.kinesis_client = aws_session.client("kinesis", region_name=s3_region_name)
        self.kinesis_stream_name = os.getenv('OCR_KINESIS_STREAM_NAME')
        self.logger = logger

    def publish_kinesis_event(self, stream_partition_key: str, event_payload: dict) -> None:
        """
        Transpose le payload fournit en JSON, log l'opération et publie le JSON dans le flux kinesis du client.
        La clef de partition sert à grouper les shards de kinesis côté AWS, elle doit avoir un intérêt computationnel.

        :param stream_partition_key: destination directory (WARNING : no directory existence check)
        :param event_payload: liste des messages d'invocations de lambda'
        """
        parsed_payload = json.dumps(event_payload)
        self.logger.debug(f"Publishing on Kinesis stream : {parsed_payload}")
        push_response = self.kinesis_client.put_record(
            StreamName=self.kinesis_stream_name,
            Data=parsed_payload,
            PartitionKey=stream_partition_key
        )
        self.logger.debug(f"Stream response: {push_response}")
        return push_response


    def publish_kinesis_event_with_backoff(self, payload, max_attempts=5):
        """
        Publie un événement Kinesis avec un système de backoff exponentiel.
        """
        attempt = 0
        success = False
        parsed_payload = json.dumps(payload)
        while attempt < max_attempts:  # Limite le nombre de tentatives
            try:
                # Génération d'un partition_key aléatoire
                partition_key = str(random.randint(1, 1000000))  # Par exemple, un numéro de 1 à 1000
                self.logger.info(f"Attempt {attempt + 1}: Sending event to Kinesis with partition key {partition_key}")

                # Envoi du message à Kinesis
                self.kinesis_client.put_record(
                    StreamName=self.kinesis_stream_name,  # Remplacez par le nom de votre stream Kinesis
                    Data=parsed_payload,  # Sérialisation des données à envoyer
                    PartitionKey=partition_key  # Clé pour répartir la charge entre shards
                )

                self.logger.info("Event successfully sent to Kinesis.")
                success = True
                break  # Sortir de la boucle en cas de succès

            except self.kinesis_client.exceptions.ProvisionedThroughputExceededException as e:
                # Logue l'erreur liée au dépassement de capacité
                self.logger.warning(f"Kinesis rate exceeded: {e}. Retrying with backoff...")

            except Exception as e:
                # Logue toute autre exception
                self.logger.error(f"Error sending event to Kinesis: {e}")
                break  # Sortir de la boucle pour d'autres erreurs

            # Backoff exponentiel (augmenter le délai entre les essais)
            attempt += 1
            backoff_time = 2 ** attempt  # Backoff exponentiel (1, 2, 4, 8 secondes, etc.)
            self.logger.info(f"Waiting for {backoff_time} seconds before retrying...")
            time.sleep(backoff_time)

        if not success:
            self.logger.error("Failed to send event to Kinesis after maximum retry attempts.")



