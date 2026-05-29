import base64
import logging
import os
import requests


class BackendClient:
    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.username = os.getenv("RD_WEMBLEE_USERNAME")
        self.password = os.getenv("RD_WEMBLEE_PASSWORD")
        self.login_url = f'{os.getenv("RD_WEMBLEE_URL")}/v1/auth/token'
        self.update_chunking_url = f'{os.getenv("RD_WEMBLEE_URL")}/v1/files/updateChunkingStatus'
        self.update_ocr_url = f'{os.getenv("RD_WEMBLEE_URL")}/v1/files/updateOCRStatus'
        self.update_extract_acte_url = f'{os.getenv("RD_WEMBLEE_URL")}/v1/objectmetiers/massupdate/fields'

        ##########
        # Authentification pour obtenir le token
        credentials = f"{self.username}:{self.password}"
        encoded_credentials = base64.b64encode(credentials.encode('ascii')).decode('ascii')
        headers = {
            'Authorization': f'Basic {encoded_credentials}',
            'Content-Type': 'application/json'
        }

        auth_response = requests.post(self.login_url, headers=headers)
        auth_response.raise_for_status()  # Vérifie si la requête a échoué

        token = auth_response.json().get('token')
        if not token:
            raise Exception("Impossible de récupérer le token d'authentification.")

        self.token = token

    def get_backend_token(self):
        return self.token

    def send_message_2_rd(self, update_payload, url):

        self.logger.info(f"Authentification auprès du backend réussie.")
        headers = {
            'Authorization': f'Bearer {self.token}',
            'Content-Type': 'application/json'
        }
        try:
            # Effectue la requête POST
            response = requests.post(url, headers=headers, json=update_payload)

            # Vérifie si la requête a échoué
            response.raise_for_status()

            # Si la requête a réussi, enregistrez des informations
            self.logger.info(f"Requête PATCH réussie sur {url}. Code statut : {response.status_code}")
            self.logger.debug(f"Réponse du serveur : {response.json()}")

        except requests.exceptions.HTTPError as http_err:
            # Gère les erreurs liées au code de statut HTTP
            self.logger.error(f"Erreur HTTP lors de l'appel à {url} : {http_err}. "
                              f"Payload : {update_payload}. Statut : {response.status_code}. "
                              f"Réponse : {response.text}")
        except requests.exceptions.RequestException as req_err:
            # Gère les erreurs réseau ou de requête générales
            self.logger.error(f"Erreur réseau ou requête lors de l'appel à {url} : {req_err}. "
                              f"Payload : {update_payload}")
        except Exception as e:
            # Gère toutes les autres exceptions
            self.logger.exception(f"Une erreur inattendue s'est produite lors de l'appel à {url} : {e}")

        return

    def send_message_2_rd_with_patch(self, update_payload, url):

        self.logger.info(f"Authentification auprès du backend réussie.")
        headers = {
            'Authorization': f'Bearer {self.token}',
            'Content-Type': 'application/json'
        }
        try:
            # Effectue la requête PATCH (on ne fait que
            response = requests.patch(url, headers=headers, json=update_payload)

            # Vérifie si la requête a échoué
            response.raise_for_status()

            # Si la requête a réussi, enregistrez des informations
            self.logger.info(f"Requête PATCH réussie sur {url}. Code statut : {response.status_code}")
            self.logger.debug(f"Réponse du serveur : {response.json()}")

        except requests.exceptions.HTTPError as http_err:
            # Gère les erreurs liées au code de statut HTTP
            self.logger.error(f"Erreur HTTP lors de l'appel à {url} : {http_err}. "
                              f"Payload : {update_payload}. Statut : {response.status_code}. "
                              f"Réponse : {response.text}")
        except requests.exceptions.RequestException as req_err:
            # Gère les erreurs réseau ou de requête générales
            self.logger.error(f"Erreur réseau ou requête lors de l'appel à {url} : {req_err}. "
                              f"Payload : {update_payload}")
        except Exception as e:
            # Gère toutes les autres exceptions
            self.logger.exception(f"Une erreur inattendue s'est produite lors de l'appel à {url} : {e}")

        return


    def update_chunking_status(self, update_payload):

        self.send_message_2_rd(update_payload, self.update_chunking_url)
        self.logger.info(f"Message consolidé d'update du statut de chunking envoyé.")
        return


    def update_extract_acte_responses(self, update_payload):

        self.send_message_2_rd_with_patch(update_payload, self.update_extract_acte_url)
        self.logger.info(f"Message consolidé d'update des fields d'un objet métier envoyé.")
        return


    def update_ocr_status(self, update_payload):

        self.send_message_2_rd(update_payload, self.update_ocr_url)
        self.logger.info("Notification d'avancement envoyée avec succès.")
        return
