import logging
import os
from boto3 import Session


class ECSClient:
    """
    Classe pour interagir avec le service ECS d'AWS.

    :param aws_session: Objet de session AWS pour authentifier les appels ECS.
    :param logger: Logger pour capturer les informations de journalisation.
    """

    def __init__(self, aws_session: Session, logger: logging.Logger) -> None:
        # Initialisation du client ECS avec les informations de région
        self.ecs_client = aws_session.client("ecs", region_name=os.getenv('AMAZON_REGION'))
        self.logger = logger

    def list_clusters(self) -> list:
        """
        Retourne une liste de clusters ECS disponibles.

        :return: Liste des ARN de clusters ECS.
        """
        self.logger.info("Fetching list of ECS clusters.")
        response = self.ecs_client.list_clusters()
        clusters = response.get('clusterArns', [])
        self.logger.info(f"Found {len(clusters)} clusters.")
        return clusters

    def run_task(self, cluster_name: str, task_definition: str, overrides: dict = None, count: int = 1) -> dict:
        """
        Exécute une ou plusieurs tâches ECS sur un cluster donné.

        :param cluster_name: Nom du cluster sur lequel exécuter la tâche.
        :param task_definition: Nom/ARN de la définition de tâche à exécuter.
        :param overrides: Paramètres supplémentaires pour personnaliser la tâche (variables d'environnement, etc.).
        :param count: Nombre de tâches à exécuter. Par défaut 1.
        :return: Réponse brute de l'API.
        """
        self.logger.info(f"Running task '{task_definition}' on cluster '{cluster_name}' with count {count}.")
        response = self.ecs_client.run_task(
            cluster=cluster_name,
            taskDefinition=task_definition,
            overrides=overrides or {},
            count=count
        )
        self.logger.debug(f"Run task response: {response}")
        return response

    def describe_tasks(self, cluster_name: str, tasks: list) -> dict:
        """
        Obtient des informations sur une ou plusieurs tâches ECS.

        :param cluster_name: Nom du cluster.
        :param tasks: Liste des ARN ou IDs de tâches à décrire.
        :return: Réponse contenant les détails des tâches.
        """
        self.logger.info(f"Describing tasks {tasks} on cluster '{cluster_name}'.")
        response = self.ecs_client.describe_tasks(cluster=cluster_name, tasks=tasks)
        self.logger.debug(f"Describe tasks response: {response}")
        return response

    def stop_task(self, cluster_name: str, task_id: str, reason: str = "Task stopped via ECSClient.") -> dict:
        """
        Arrête une tâche ECS en cours d'exécution.

        :param cluster_name: Nom du cluster.
        :param task_id: ID ou ARN de la tâche à arrêter.
        :param reason: Raison de l'arrêt de la tâche.
        :return: Réponse brute de l'API.
        """
        self.logger.info(f"Stopping task '{task_id}' on cluster '{cluster_name}' with reason: {reason}.")
        response = self.ecs_client.stop_task(
            cluster=cluster_name,
            task=task_id,
            reason=reason
        )
        self.logger.debug(f"Stop task response: {response}")
        return response

    def update_service(self, cluster_name: str, service_name: str, task_definition: str = None,
                       desired_count: int = None,
                       force_new_deployment: bool = False, deployment_configuration: dict = None) -> dict:
        """
            Met à jour un service ECS sur un cluster donné.

            :param cluster_name: Nom du cluster où se trouve le service.
            :param service_name: Nom ou ARN du service ECS à mettre à jour.
            :param task_definition: (Optionnel) Nouvelle définition de tâche à associer au service.
            :param desired_count: (Optionnel) Nombre souhaité de tâches simultanées.
            :param force_new_deployment: (Optionnel) Forcer ou non un nouveau déploiement même si rien n'a changé.
            :param deployment_configuration: (Optionnel) Configuration de déploiement personnalisée.
            :return: Réponse brute de l'API ECS.
            """
        self.logger.info(f"Mise à jour du service '{service_name}' sur le cluster '{cluster_name}'.")

        try:
            # Construire les arguments d'appel
            update_args = {
                "cluster": cluster_name,
                "service": service_name,
                "forceNewDeployment": force_new_deployment,
            }
            if task_definition:
                update_args["taskDefinition"] = task_definition
            if desired_count is not None:
                update_args["desiredCount"] = desired_count
            if deployment_configuration:
                update_args["deploymentConfiguration"] = deployment_configuration

            # Appel vers ECS pour mettre à jour le service
            self.logger.debug(f"Arguments de mise à jour : {update_args}")
            response = self.ecs_client.update_service(**update_args)
            self.logger.debug(f"Réponse de l'update_service : {response}")
            return response
        except Exception as e:
            self.logger.error(f"Erreur lors de la mise à jour du service '{service_name}': {e}")
            raise
