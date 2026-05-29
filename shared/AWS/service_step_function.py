import logging
import os
import json

from boto3 import Session

s3_region_name = os.getenv('AMAZON_REGION')
state_machine_arn = os.getenv('STATE_MACHINE_ARN')


class StepFunctionsClient:
    def __init__(self, aws_session: Session, logger: logging.Logger):
        """
         Initialise le client S3 avec le nom du bucket et les creds

        :param aws_session: la session AWS qui porte l'authentification pour accéder au flux Kinesis
        :param logger: client pour logger
        """
        self.step_functions_client = aws_session.client("stepfunctions", region_name=s3_region_name)
        self.logger = logger

    def send_to_step_function(self, event_payload: dict):

        try:
            response = self.step_functions_client.start_execution(
                stateMachineArn=state_machine_arn,  # ARN de votre machine Step Functions
                input=json.dumps(event_payload)  # Données d'entrée, encodées au format JSON
            )
            print(f"Exécution démarrée avec succès : {response['executionArn']}")
            return response
        except Exception as e:
            print(f"Erreur lors de l'envoi du message à Step Functions : {str(e)}")
            return {"error":True,"message": f"Erreur lors de l'envoi du message à Step Functions : {str(e)}"}
