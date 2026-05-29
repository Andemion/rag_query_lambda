import logging
import os
from typing import Dict, Any
from botocore.exceptions import ClientError
from boto3 import Session

class DynamoDB:
    def __init__(self, aws_session: Session, logger: logging.Logger):
        """
        Initialise le client DynamoDB.
        :param aws_session: La session AWS qui porte l'authentification.
        :param table_name: Nom de la table DynamoDB.
        :param id_name: Nom de la colonne id de la table.'
        :param logger: Logger pour consigner les événements.
        """
        region = os.getenv('AMAZON_REGION')

        if not region :
            raise ValueError("La variable d'environnement 'AMAZON_REGION' doit être définie.")

        self.dynamo_client = aws_session.client("dynamodb", region_name=region)
        self.table_name = ""
        self.id_name = ""
        self.logger = logger

    def set_table_and_id_name(self, table_need, id_name):
        # Gérer la pagination sur les tables existantes
        existing_tables = []
        paginator = self.dynamo_client.get_paginator('list_tables')

        for page in paginator.paginate():
            existing_tables.extend(page["TableNames"])
            self.logger.info(f"Table list : {existing_tables}")

        if table_need not in existing_tables:
            self.logger.error(f"Table not in DynamoDB existing tables : {table_need}")
            return {"error": True, "message": "nom de table et nom d'id non initialisé"}

        # Configuration des noms de la table et de l'attribut ID
        self.logger.error(f"Table {table_need} find in DynamoDB")
        self.table_name = table_need
        self.id_name = id_name
        return True


    def get_item_from_dynamo(self, object_id: str):
        if self.table_name == "" or self.id_name == "":
            self.logger.error(f"nom de table et/ou nom d'id non initialisé")
            return {"error": True, "message": "nom de table et nom d'id non initialisé"}

        self.logger.info(f"Verification de l'existence d'un item dans la table DynamoDB : {object_id}")
        try:
            response = self.dynamo_client.get_item(
                TableName=self.table_name,
                Key={self.id_name: {"S": object_id}},
            )
        except ClientError as e:
            self.logger.error(f"Erreur lors de la recupération de l'item {object_id} dans la table {self.table_name} DynamoDB : {e}")
            return {"error": True, "message": e}

        # Vérification de la présence de l'élément
        if "Item" not in response:
            self.logger.info(f"Aucun élément trouvé avec ID '{object_id}'.")
            return None

        # Désérialisation de l'élément
        raw_item = response["Item"]
        return self.deserialize_dynamo_item(raw_item)


    def get_all_items_from_dynamo(self, keys = {}):
        if self.table_name == "" or self.id_name == "":
            self.logger.error(f"nom de table et/ou nom d'id non initialisé")
            return {"error": True, "message": "nom de table et nom d'id non initialisé"}

        self.logger.info(f"Verification de l'existence d'items dans la table DynamoDB")
        try:
            # Préparer les paramètres pour le scan
            scan_params = {
                "TableName": self.table_name,
            }

            # Ajouter les expressions de filtres si 'keys' contient des données
            if keys:
                filter_expression = " AND ".join(f"{k} = :{k}" for k in keys.keys())
                expression_values = {f":{k}": v for k, v in self.serialize_dynamo_item(keys).items()}

                scan_params["FilterExpression"] = filter_expression
                scan_params["ExpressionAttributeValues"] = expression_values

            # Appeler le scan avec les paramètres modifiés
            response = self.dynamo_client.scan(**scan_params)

        except ClientError as e:
            self.logger.error(f"Erreur lors de la recupération de l'item dans la table {self.table_name} DynamoDB : {e}")
            return {"error": True, "message": e}

        items = response.get("Items", [])

        # Vérification de la présence de l'élément
        if len(items) == 0:
            self.logger.info(f"Aucun élément trouvé.")
            return None

        # Désérialisation de l'élément
        return [self.deserialize_dynamo_item(item) for item in items]


    def update_item_to_dynamo(self, object_id: str, updates: Dict[str, Any],update_expression: str = "",expression_values: Dict[str, Any] = {}):
        if self.table_name == "" or self.id_name == "":
            self.logger.error(f"nom de table et/ou nom d'id non initialisé")
            return {"error": True, "message": "nom de table et nom d'id non initialisé"}

        if update_expression == "":
            update_expression = "SET " + ", ".join(f"{k} = :{k}" for k in updates.keys())
        if expression_values == {}:
            expression_values = {f":{k}": v for k, v in self.serialize_dynamo_item(updates).items()}

        self.logger.debug(f"Update d'un item dans la table DynamoDB : {updates}")
        try:
            self.dynamo_client.update_item(
                TableName=self.table_name,
                Key={self.id_name: {"S": object_id}},
                UpdateExpression=update_expression,
                ExpressionAttributeValues=expression_values,
            )
        except ClientError as e:
            self.logger.error(f"Erreur lors de l'update de l'item {object_id} dans la table {self.table_name} DynamoDB : {e}")
            return {"error": True, "message": e}
        return True


    def put_item_to_dynamo(self, item: Dict[str, Any]):
        if self.table_name == "":
            self.logger.error(f"nom de table non initialisé")
            return {"error": True, "message": "Nom de table non initialisé."}

        dynamo_item = self.serialize_dynamo_item(item)
        self.logger.info("Enregistrement d'un item dans la table DynamoDB")
        try:
            self.dynamo_client.put_item(
                TableName=self.table_name,
                Item=dynamo_item
            )
        except ClientError as e:
            self.logger.error(f"Erreur lors de l'enregistrement de l'item {item} dans la table {self.table_name} DynamoDB : {e}")
            return {"error": True, "message": e}
        return item


    def delete_item_from_dynamo(self, object_id: str):
        if self.table_name == "" or self.id_name == "":
            self.logger.error(f"nom de table et/ou nom d'id non initialisé")
            return {"error": True, "message": "nom de table et nom d'id non initialisé"}

        self.logger.info(f"Tentative de suppression de l'item {object_id} dans la table {self.table_name}.")
        try:
            self.dynamo_client.delete_item(
                TableName=self.table_name,
                Key={self.id_name: {"S": object_id}},
            )
        except ClientError as e:
            self.logger.error(f"Erreur lors de la recupération de l'item {object_id} dans la table {self.table_name} DynamoDB : {e}")
            return {"error": True, "message": e}

        return {"error": False, "message": f"item {object_id} deleted for table {self.table_name}"}


    def serialize_dynamo_item(self, item: Dict[str, Any]):
        self.logger.info("Serialize le json en objet DynamoDB")
        full_item = {}

        for key, value in item.items():
            if isinstance(value, bool):  # Transformer les booléens en format DynamoDB
                full_item[key] = {"BOOL": value}
            elif value is None:  # Cas où la valeur est "null"
                full_item[key] = {"NULL": True}
            elif isinstance(value, str):  # Type String
                full_item[key] = {"S": value}
            elif isinstance(value, int):  # Type Number (entier)
                full_item[key] = {"N": str(value)}
            elif isinstance(value, list):  # Type List
                # Vérification du type des éléments de la liste
                if all(isinstance(v, int) for v in value):  # Liste d'entiers
                    full_item[key] = {"L": [{"N": str(v)} for v in value]}
                elif all(isinstance(v, str) for v in value):  # Liste de chaînes
                    full_item[key] = {"L": [{"S": v} for v in value]}
                else:
                    raise TypeError(f"Le type de données dans la liste de l'attribut '{key}' n'est pas pris en charge.")
            else:
                raise TypeError(f"Type de données non pris en charge pour l'attribut '{key}': {type(value)}")
        return full_item


    def deserialize_dynamo_item(self, dynamo_item: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        """
        Désérialise un dictionnaire de type DynamoDB vers un dictionnaire Python natif.
        :param dynamo_item: Objet DynamoDB brut.
        :return: Dictionnaire Python natif.
        """
        self.logger.info("Deserialize le json en objet DynamoDB")
        deserialized = {}

        for key, value in dynamo_item.items():
            # Vérifier les types fournis par DynamoDB
            if "S" in value:  # Chaîne de caractères
                deserialized[key] = value["S"]
            elif "N" in value:  # Nombre
                deserialized[key] = int(value["N"]) if value["N"].isdigit() else float(value["N"])
            elif "L" in value:  # Liste
                deserialized[key] = [
                    self.deserialize_dynamo_item({"dummy": v})["dummy"] for v in value["L"]
                ]
            elif "BOOL" in value:  # Booléen
                deserialized[key] = value["BOOL"]
            elif "M" in value:  # Map (objet imbriqué)
                deserialized[key] = self.deserialize_dynamo_item(value["M"])
            elif "NULL" in value:  # Valeur null
                deserialized[key] = None
            else:
                raise ValueError(f"Type non supporté dans DynamoDB: {value}")
        return deserialized
